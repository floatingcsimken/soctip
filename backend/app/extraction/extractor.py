"""Technique extraction from free text: retrieve, then let the LLM select (ADR 0005).

1. Decompose: the LLM translates the (possibly Hungarian, possibly imprecise) text
   into English and lists each action in it as a plain-language sentence. One
   embedding of a text with several actions resembles none of them, and even with
   a multilingual embedding model Hungarian input does better through the English
   sentences (docs/experiments.md, F5). The model is told *not* to name techniques:
   small models guess wrong ATT&CK terms ("SPN query" -> "exfiltration"), while
   matching plain descriptions to techniques is what the search is good at.
2. Retrieve: one semantic search per action, plus the translation and the
   original text; the candidate list takes the best hits of every search in turn,
   so no action is crowded out by another with higher similarity scores.
3. Select: the LLM picks only candidates the text gives evidence for, with a
   confidence and a short English reason; the JSON schema only allows candidate IDs.

If the LLM is unavailable or answers badly, the best search hits are returned
instead and marked as such, so the analyst always gets a starting point.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from app.extraction.index import TechniqueIndex
from app.llm import ChatClient, LLMError

MAX_TEXT_CHARS = 4000
MAX_BEHAVIORS = 5
CANDIDATE_COUNT = 15
FALLBACK_COUNT = 3
SUGGESTION_COUNT = 8
CANDIDATE_DESCRIPTION_CHARS = 110

DECOMPOSE_PROMPT = (
    "You are a SOC analyst. First translate the incident report or log excerpt faithfully into "
    "English. Then list each distinct action the attacker or account performed as a separate short "
    "English sentence in plain words: what was done, with which tool or protocol, on what target. "
    "Keep technical terms such as SPN, RDP, PowerShell or Kerberos unchanged. Do not name attack "
    f"techniques and do not add anything the text does not say. At most {MAX_BEHAVIORS} sentences."
)
SELECT_PROMPT = (
    "You map incident descriptions to MITRE ATT&CK techniques. From the candidate list, choose "
    "only techniques the text gives direct evidence for. For each, give a confidence between 0 "
    "and 1 and a reason of at most 12 words. If no candidate applies, return an empty list."
)
BEHAVIOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "translation": {"type": "string"},  # first: the model reads the text before listing
        "behaviors": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["translation", "behaviors"],
}

Source = Literal["llm", "search"]
# Called when a step starts, so a slow (CPU) extraction can show where it is
Stage = Literal["decompose", "search", "select"]
Progress = Callable[[Stage], None]


def no_progress(stage: Stage) -> None:
    pass


@dataclass(frozen=True)
class ExtractedTechnique:
    technique_id: str
    name: str
    confidence: float
    reason: str
    source: Source


@dataclass(frozen=True)
class ExtractionResult:
    techniques: list[ExtractedTechnique] = field(default_factory=list)
    suggestions: list[ExtractedTechnique] = field(default_factory=list)  # close, not chosen
    llm_used: bool = False
    behaviors: list[str] = field(default_factory=list)  # English sentences used for the search
    translation: str = ""


def _selection_schema(candidate_ids: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "techniques": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": candidate_ids},
                        "confidence": {"type": "number"},
                        "reason": {"type": "string"},
                    },
                    "required": ["id", "confidence", "reason"],
                },
            }
        },
        "required": ["techniques"],
    }


class TechniqueExtractor:
    def __init__(
        self,
        index: TechniqueIndex,
        chat: ChatClient,
        names: Mapping[str, str],
        descriptions: Mapping[str, str],
        decompose: bool = True,
    ) -> None:
        """decompose=False skips step 1 (one LLM call instead of two): the search then
        runs on the original text only, which needs a multilingual embedding model."""
        self.index, self.chat = index, chat
        self.names, self.descriptions = names, descriptions
        self.decompose = decompose

    def extract(
        self, text: str, exclude_sources: Collection[str] = (), progress: Progress = no_progress
    ) -> ExtractionResult:
        """exclude_sources: procedure-example sources to ignore (evaluation only)."""
        text = text.strip()[:MAX_TEXT_CHARS]
        if not text:
            return ExtractionResult()

        if self.decompose:
            progress("decompose")
        translation, behaviors, llm_available = self._decompose(text)
        progress("search")
        hits = self._search(text, [*behaviors, translation], exclude_sources)
        selected: list[ExtractedTechnique] = []
        if llm_available:
            progress("select")
            try:
                selected = self._select(text, behaviors, [t for t, _ in hits])
            except (LLMError, KeyError, TypeError, ValueError):
                llm_available = False
        if not llm_available:
            selected = [self._from_search(t, score) for t, score in hits[:FALLBACK_COUNT]]

        chosen = {s.technique_id for s in selected}
        suggestions = [self._from_search(t, s) for t, s in hits if t not in chosen][:SUGGESTION_COUNT]
        return ExtractionResult(selected, suggestions, llm_available, behaviors, translation)

    def candidates(
        self, text: str, exclude_sources: Collection[str] = ()
    ) -> tuple[list[str], list[tuple[str, float]]]:
        """Behaviours and search candidates only, without the selection step (evaluation)."""
        text = text.strip()[:MAX_TEXT_CHARS]
        translation, behaviors, _ = self._decompose(text)
        return behaviors, self._search(text, [*behaviors, translation], exclude_sources)

    def _decompose(self, text: str) -> tuple[str, list[str], bool]:
        """(English translation, action sentences, whether the LLM answered)."""
        if not self.decompose:
            return "", [], True  # availability is then decided by the selection step
        try:
            answer = self.chat.complete_json(DECOMPOSE_PROMPT, text, BEHAVIOR_SCHEMA)
            sentences = [str(b).strip() for b in answer["behaviors"]]
            translation = str(answer.get("translation") or "").strip()
        except (LLMError, KeyError, TypeError, AttributeError):
            return "", [], False
        return translation, [s for s in sentences if s][:MAX_BEHAVIORS], True

    def _search(
        self, text: str, queries: list[str], exclude_sources: Collection[str] = ()
    ) -> list[tuple[str, float]]:
        """Round-robin over one search per query (actions, translation) and the original text."""
        unique = list(dict.fromkeys(q for q in [*queries, text] if q))
        result_lists = [self.index.search(query, CANDIDATE_COUNT, exclude_sources) for query in unique]
        merged: dict[str, float] = {}
        for rank in range(CANDIDATE_COUNT):
            for hits in result_lists:
                if rank < len(hits) and hits[rank][0] not in merged:
                    merged[hits[rank][0]] = hits[rank][1]
                if len(merged) == CANDIDATE_COUNT:
                    return list(merged.items())
        return list(merged.items())

    def _select(self, text: str, behaviors: list[str], candidates: list[str]) -> list[ExtractedTechnique]:
        lines = "\n".join(
            f"{t} | {self.names[t]} | {self.descriptions.get(t, '')[:CANDIDATE_DESCRIPTION_CHARS]}"
            for t in candidates
        )
        listed = "\n".join(f"- {b}" for b in behaviors)
        prompt = f"Incident text:\n{text}\n\nActions:\n{listed}\n\nCandidates:\n{lines}"
        answer = self.chat.complete_json(SELECT_PROMPT, prompt, _selection_schema(candidates))

        allowed = set(candidates)
        best: dict[str, ExtractedTechnique] = {}
        for item in answer["techniques"]:
            technique = str(item["id"]).strip().upper()
            if technique not in allowed:
                continue  # the schema should prevent this; never trust it
            confidence = min(1.0, max(0.05, float(item["confidence"])))
            if technique not in best or confidence > best[technique].confidence:
                best[technique] = ExtractedTechnique(
                    technique, self.names[technique], confidence, str(item["reason"])[:200], "llm"
                )
        return sorted(best.values(), key=lambda e: (-e.confidence, e.technique_id))

    def _from_search(self, technique: str, score: float) -> ExtractedTechnique:
        return ExtractedTechnique(
            technique,
            self.names[technique],
            round(min(1.0, max(0.05, score)), 2),
            "closest technique description",
            "search",
        )
