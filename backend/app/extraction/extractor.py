"""Technique extraction from free text: retrieve, then let the LLM select (ADR 0005).

1. Decompose: the LLM lists each behaviour in the (possibly Hungarian, possibly
   imprecise) text as a short English phrase in ATT&CK terms. One embedding of a
   text with several behaviours resembles none of them, and the embedding model
   is English-centric.
2. Retrieve: one semantic search per behaviour plus one for the original text;
   the candidate list takes the best hits of every search in turn, so no
   behaviour is crowded out by another with higher similarity scores.
3. Select: the LLM picks only candidates the text gives evidence for, with a
   confidence and a reason; the JSON schema only allows candidate IDs.

If the LLM is unavailable or answers badly, the best search hits are returned
instead and marked as such, so the analyst always gets a starting point.
"""

from __future__ import annotations

from collections.abc import Mapping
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
    "You are a SOC analyst. List each distinct attacker or account behaviour in the incident "
    "report or log excerpt as a separate short English phrase using MITRE ATT&CK terminology, "
    "for example 'PowerShell execution with an encoded command' or 'Remote Desktop login to "
    f"servers'. At most {MAX_BEHAVIORS} phrases. Do not add behaviour the text does not mention."
)
SELECT_PROMPT = (
    "You map incident descriptions to MITRE ATT&CK techniques. From the candidate list, choose "
    "only techniques the text gives direct evidence for. For each, give a confidence between 0 "
    "and 1 and a reason of at most 12 words. If no candidate applies, return an empty list."
)
BEHAVIOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"behaviors": {"type": "array", "items": {"type": "string"}}},
    "required": ["behaviors"],
}

Source = Literal["llm", "search"]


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
    behaviors: list[str] = field(default_factory=list)  # English phrases used for the search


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
    ) -> None:
        self.index, self.chat = index, chat
        self.names, self.descriptions = names, descriptions

    def extract(self, text: str) -> ExtractionResult:
        text = text.strip()[:MAX_TEXT_CHARS]
        if not text:
            return ExtractionResult()

        behaviors, llm_available = self._decompose(text)
        hits = self._search(text, behaviors)
        selected: list[ExtractedTechnique] = []
        if llm_available:
            try:
                selected = self._select(text, behaviors, [t for t, _ in hits])
            except (LLMError, KeyError, TypeError, ValueError):
                llm_available = False
        if not llm_available:
            selected = [self._from_search(t, score) for t, score in hits[:FALLBACK_COUNT]]

        chosen = {s.technique_id for s in selected}
        suggestions = [self._from_search(t, s) for t, s in hits if t not in chosen][:SUGGESTION_COUNT]
        return ExtractionResult(selected, suggestions, llm_available, behaviors)

    def candidates(self, text: str) -> tuple[list[str], list[tuple[str, float]]]:
        """Behaviours and search candidates only, without the selection step (evaluation)."""
        text = text.strip()[:MAX_TEXT_CHARS]
        behaviors, _ = self._decompose(text)
        return behaviors, self._search(text, behaviors)

    def _decompose(self, text: str) -> tuple[list[str], bool]:
        try:
            answer = self.chat.complete_json(DECOMPOSE_PROMPT, text, BEHAVIOR_SCHEMA)
            phrases = [str(b).strip() for b in answer["behaviors"]]
        except (LLMError, KeyError, TypeError):
            return [], False
        return [p for p in phrases if p][:MAX_BEHAVIORS], True

    def _search(self, text: str, behaviors: list[str]) -> list[tuple[str, float]]:
        """Round-robin over one search per behaviour and one for the original text."""
        result_lists = [self.index.search(query, CANDIDATE_COUNT) for query in [*behaviors, text]]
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
        prompt = f"Incident text:\n{text}\n\nBehaviours:\n{listed}\n\nCandidates:\n{lines}"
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
