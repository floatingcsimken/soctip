"""Technique extraction from free text: retrieve, then let the LLM select (ADR 0005).

1. Decompose: the LLM lists each action in the (possibly imprecise) text as a
   plain-language English sentence. One embedding of a text with several actions
   resembles none of them. Hungarian text is translated first: even with a
   multilingual embedding model it does better through the English sentences
   (docs/experiments.md, F5); English text is not, the model would only copy it
   (app.extraction.language, ADR 0006, F11). The model is told *not* to name techniques:
   small models guess wrong ATT&CK terms ("SPN query" -> "exfiltration"), while
   matching plain descriptions to techniques is what the search is good at.
2. Retrieve: one semantic search per action, plus the original text and (Hungarian
   text) the translation; the candidate list takes the best hits of every search in
   turn, so no action is crowded out by another with higher similarity scores. With an
   environment, techniques of other platforms are no candidates (app.environment).
3. Select: the LLM picks only candidates the text gives evidence for, with a
   confidence and a short English reason; the JSON schema only allows candidate IDs.
   ATT&CK tactics the alert is tagged with (app.extraction.tags) and the environment's
   products are passed as hints.

Every result keeps its search evidence (the search that matched it best), so the
analyst can see why it was found (app.explain).

If the LLM is unavailable or answers badly, the best search hits are returned
instead and marked as such, so the analyst always gets a starting point.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app import cancellation
from app.config import settings
from app.extraction.index import TechniqueIndex
from app.extraction.language import Language, detect_language
from app.llm import ChatClient, LLMError

log = logging.getLogger(__name__)

MAX_BEHAVIORS = 5
CANDIDATE_COUNT = 15
# With an environment filter each search looks this many times deeper, to refill the list
FILTERED_SEARCH_DEPTH = 3
FALLBACK_COUNT = 3
SUGGESTION_COUNT = 8
CANDIDATE_DESCRIPTION_CHARS = 110

_ACTIONS = (
    "list each distinct action the attacker or account performed as a separate short "
    "English sentence in plain words: what was done, with which tool or protocol, on what target. "
    "Keep technical terms such as SPN, RDP, PowerShell or Kerberos unchanged. Do not name attack "
    f"techniques and do not add anything the text does not say. At most {MAX_BEHAVIORS} sentences."
)
# Hungarian text: translate first (the search works better on English, F5)
DECOMPOSE_PROMPT = (
    "You are a SOC analyst. First translate the incident report or log excerpt faithfully into "
    f"English. Then {_ACTIONS}"
)
# English text: nothing to translate; copying it would double the answer (ADR 0006)
ENGLISH_DECOMPOSE_PROMPT = f"You are a SOC analyst. Read the incident report or log excerpt, then {_ACTIONS}"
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
ENGLISH_BEHAVIOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"behaviors": {"type": "array", "items": {"type": "string"}}},
    "required": ["behaviors"],
}

# "llm": chosen by the model; "search": closest description only; "tag": alert tag
Source = Literal["llm", "search", "tag"]
# Which search found a technique best: an action sentence, the translation or the text
MatchKind = Literal["action", "translation", "text", "tag"]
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
    match_kind: MatchKind = "text"
    matched: str = ""  # the search query (action sentence, ...) or the tag that found it
    similarity: float = 0.0  # of the best search hit


@dataclass(frozen=True)
class ExtractionResult:
    techniques: list[ExtractedTechnique] = field(default_factory=list)
    suggestions: list[ExtractedTechnique] = field(default_factory=list)  # close, not chosen
    llm_used: bool | None = False  # None: no text to read, only tags
    behaviors: list[str] = field(default_factory=list)  # English sentences used for the search
    translation: str = ""  # Hungarian text only
    truncated: bool = False  # longer than max_chars: only the start of the text was read
    tactic_tags: list[str] = field(default_factory=list)
    unknown_tags: list[str] = field(default_factory=list)
    language: Language | None = None  # of the text; decides the path; None: no text


@dataclass(frozen=True)
class _Hit:
    score: float  # in the merged candidate list (from the search that found it first)
    best: float  # best score over all searches
    query: str  # the search with the best score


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
        max_chars: int = settings.extraction_max_chars,
    ) -> None:
        """decompose=False skips step 1 (one LLM call instead of two): the search then
        runs on the original text only, which needs a multilingual embedding model."""
        self.index, self.chat = index, chat
        self.names, self.descriptions = names, descriptions
        self.decompose, self.max_chars = decompose, max_chars

    def with_chat(self, chat: ChatClient) -> TechniqueExtractor:
        """The same extractor (and search index) with another language model."""
        return TechniqueExtractor(
            self.index, chat, self.names, self.descriptions, self.decompose, self.max_chars
        )

    def extract(
        self,
        text: str,
        exclude_sources: Collection[str] = (),
        progress: Progress = no_progress,
        tactic_hints: Sequence[str] = (),
        allowed: Callable[[str], bool] | None = None,
        environment_hints: Sequence[str] = (),
    ) -> ExtractionResult:
        """exclude_sources: procedure-example sources to ignore (evaluation only);
        tactic_hints: names of the tactics the alert is tagged with;
        allowed: which techniques may be candidates (the analyst's environment);
        environment_hints: the environment's products, for the selection step."""
        text = text.strip()
        truncated = len(text) > self.max_chars
        if truncated:
            log.info("Text cut from %d to %d characters", len(text), self.max_chars)
        text = text[: self.max_chars]
        if not text:
            return ExtractionResult()

        # Checked between the steps; the model clients also check it while they wait
        token = cancellation.current.get()
        token.raise_if_cancelled()
        language = detect_language(text)
        log.info("Language: %s (%s path)", language, "translate" if language == "hu" else "no translation")
        if self.decompose:
            progress("decompose")
            log.info("Step 1/3 decompose: started")
        started = time.perf_counter()
        translation, behaviors, llm_available = self._decompose(text, language)
        token.raise_if_cancelled()
        if self.decompose:
            log.info(
                "Step 1/3 decompose: %s in %.1f s, %d action sentences, translation %d characters",
                "done" if llm_available else "FAILED",
                time.perf_counter() - started,
                len(behaviors),
                len(translation),
            )
            for sentence in behaviors:  # derived from the incident text: DEBUG only
                log.debug("  action: %s", sentence)

        progress("search")
        started = time.perf_counter()
        hits = self._merge(text, [*behaviors, translation], exclude_sources, allowed)
        log.info(
            "Step 2/3 search: %d candidates in %.1f s: %s",
            len(hits),
            time.perf_counter() - started,
            ", ".join(f"{t} ({hit.best:.2f})" for t, hit in hits.items()),
        )

        token.raise_if_cancelled()
        selected: list[ExtractedTechnique] = []
        if llm_available:
            progress("select")
            log.info("Step 3/3 select: started")
            started = time.perf_counter()
            try:
                selected = self._select(text, behaviors, hits, tactic_hints, environment_hints)
            except (LLMError, KeyError, TypeError, ValueError) as error:
                log.warning("Step 3/3 select: FAILED after %.1f s: %s", time.perf_counter() - started, error)
                llm_available = False
            else:
                log.info(
                    "Step 3/3 select: done in %.1f s, chosen: %s",
                    time.perf_counter() - started,
                    ", ".join(f"{s.technique_id} ({s.confidence:.2f})" for s in selected) or "none",
                )
        if not llm_available:
            fallback = list(hits.items())[:FALLBACK_COUNT]
            selected = [self._from_search(t, hit, text, behaviors) for t, hit in fallback]
            log.warning(
                "No usable answer from the language model: falling back to the best search hits %s",
                ", ".join(t for t, _ in fallback),
            )

        chosen = {s.technique_id for s in selected}
        suggestions = [self._from_search(t, h, text, behaviors) for t, h in hits.items() if t not in chosen]
        return ExtractionResult(
            selected,
            suggestions[:SUGGESTION_COUNT],
            llm_available,
            behaviors,
            translation,
            truncated,
            language=language,
        )

    def candidates(
        self, text: str, exclude_sources: Collection[str] = ()
    ) -> tuple[list[str], list[tuple[str, float]]]:
        """Behaviours and search candidates only, without the selection step (evaluation)."""
        text = text.strip()[: self.max_chars]
        translation, behaviors, _ = self._decompose(text, detect_language(text))
        return behaviors, self._search(text, [*behaviors, translation], exclude_sources)

    def _decompose(self, text: str, language: Language) -> tuple[str, list[str], bool]:
        """(English translation, action sentences, whether the LLM answered). English
        text is not translated: the translation is then empty and the original is searched."""
        if not self.decompose:
            return "", [], True  # availability is then decided by the selection step
        prompt, schema = (
            (DECOMPOSE_PROMPT, BEHAVIOR_SCHEMA) if language == "hu" else (ENGLISH_DECOMPOSE_PROMPT, ENGLISH_BEHAVIOR_SCHEMA)
        )
        try:
            answer = self.chat.complete_json(prompt, text, schema)
            sentences = [str(b).strip() for b in answer["behaviors"]]
            translation = str(answer.get("translation") or "").strip() if language == "hu" else ""
        except (LLMError, KeyError, TypeError, AttributeError) as error:
            log.warning("Decomposition failed: %s: %s", type(error).__name__, error)
            return "", [], False
        return translation, [s for s in sentences if s][:MAX_BEHAVIORS], True

    def _search(
        self, text: str, queries: list[str], exclude_sources: Collection[str] = ()
    ) -> list[tuple[str, float]]:
        return [(t, hit.score) for t, hit in self._merge(text, queries, exclude_sources).items()]

    def _merge(
        self,
        text: str,
        queries: list[str],
        exclude_sources: Collection[str] = (),
        allowed: Callable[[str], bool] | None = None,
    ) -> dict[str, _Hit]:
        """Round-robin over one search per query (actions, translation) and the original text.

        allowed: the environment's filter; techniques it rejects are no candidates. Each
        search then looks further down, so the list is still filled where it can be."""
        unique = list(dict.fromkeys(q for q in [*queries, text] if q))
        depth = CANDIDATE_COUNT if allowed is None else CANDIDATE_COUNT * FILTERED_SEARCH_DEPTH
        result_lists = [
            [hit for hit in self.index.search(query, depth, exclude_sources) if allowed is None or allowed(hit[0])]
            for query in unique
        ]
        best: dict[str, tuple[float, str]] = {}
        for query, hits in zip(unique, result_lists):
            for technique, score in hits:
                if technique not in best or score > best[technique][0]:
                    best[technique] = (score, query)
        merged: dict[str, _Hit] = {}
        for rank in range(CANDIDATE_COUNT):
            for hits in result_lists:
                if rank < len(hits) and hits[rank][0] not in merged:
                    technique, score = hits[rank]
                    merged[technique] = _Hit(score, *best[technique])
                if len(merged) == CANDIDATE_COUNT:
                    return merged
        return merged

    def _select(
        self,
        text: str,
        behaviors: list[str],
        hits: Mapping[str, _Hit],
        tactic_hints: Sequence[str] = (),
        environment_hints: Sequence[str] = (),
    ) -> list[ExtractedTechnique]:
        candidates = list(hits)
        lines = "\n".join(
            f"{t} | {self.names[t]} | {self.descriptions.get(t, '')[:CANDIDATE_DESCRIPTION_CHARS]}"
            for t in candidates
        )
        listed = "\n".join(f"- {b}" for b in behaviors)
        prompt = f"Incident text:\n{text}\n\nActions:\n{listed}\n\n"
        if tactic_hints:
            prompt += f"The alert is tagged with these ATT&CK tactics: {', '.join(tactic_hints)}\n\n"
        if environment_hints:
            # Products tell apart variants a platform cannot, e.g. cloud vs. domain accounts
            prompt += f"The affected environment: {', '.join(environment_hints)}\n\n"
        prompt += f"Candidates:\n{lines}"
        answer = self.chat.complete_json(SELECT_PROMPT, prompt, _selection_schema(candidates))

        allowed = set(candidates)
        best: dict[str, ExtractedTechnique] = {}
        for item in answer["techniques"]:
            technique = str(item["id"]).strip().upper()
            if technique not in allowed:
                continue  # the schema should prevent this; never trust it
            confidence = min(1.0, max(0.05, float(item["confidence"])))
            if technique not in best or confidence > best[technique].confidence:
                hit = hits[technique]
                best[technique] = ExtractedTechnique(
                    technique,
                    self.names[technique],
                    confidence,
                    str(item["reason"])[:200],
                    "llm",
                    _kind(hit.query, text, behaviors),
                    hit.query,
                    hit.best,
                )
        return sorted(best.values(), key=lambda e: (-e.confidence, e.technique_id))

    def _from_search(self, technique: str, hit: _Hit, text: str, behaviors: list[str]) -> ExtractedTechnique:
        return ExtractedTechnique(
            technique,
            self.names[technique],
            round(min(1.0, max(0.05, hit.score)), 2),
            "closest technique description",
            "search",
            _kind(hit.query, text, behaviors),
            hit.query,
            hit.best,
        )


def _kind(query: str, text: str, behaviors: list[str]) -> MatchKind:
    """Which search a query was; an action sentence wins if it equals the text."""
    if query in behaviors:
        return "action"
    return "text" if query == text else "translation"
