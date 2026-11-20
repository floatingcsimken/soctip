"""Baseline for experiment F12: ask the language model for the techniques directly.

No decomposition and no search: one call, "which ATT&CK techniques does this text show?",
with the IDs written from memory. The JSON schema only fixes the shape of an ID (T1234 or
T1234.567), not its value, so the model can name techniques that do not exist. The
answer is checked against the loaded ATT&CK release; IDs it does not contain are
dropped and counted, separately for retired ones (revoked or deprecated in the release)
and for ones that never existed.

Evaluation only: the application keeps "retrieve, then select" (ADR 0005). Unlike the
pipeline, nothing can be excluded here: a model may have read ATT&CK's procedure
examples or the Attack Flow corpus in training, which favours this baseline.
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.extraction.extractor import ExtractedTechnique, ExtractionResult
from app.extraction.language import detect_language
from app.llm import ChatClient, LLMError

log = logging.getLogger(__name__)

MAX_TECHNIQUES = 5
DIRECT_PROMPT = (
    "You map incident descriptions to MITRE ATT&CK Enterprise techniques. Read the incident "
    "report or log excerpt (English or Hungarian) and name only the techniques the text gives "
    "direct evidence for, by ATT&CK ID (use the sub-technique ID where the text is specific "
    "enough). For each, give a confidence between 0 and 1 and a reason of at most 12 words. "
    f"At most {MAX_TECHNIQUES} techniques. If none applies, return an empty list."
)
DIRECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "techniques": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    # Shape only: the value comes from the model's memory
                    "id": {"type": "string", "pattern": r"^T\d{4}(\.\d{3})?$"},
                    "confidence": {"type": "number"},
                    "reason": {"type": "string"},
                },
                "required": ["id", "confidence", "reason"],
            },
        }
    },
    "required": ["techniques"],
}


@dataclass
class DirectCounts:
    """Over a whole run: what the model named that the release does not offer."""

    named: int = 0  # IDs in the answers, before any check
    retired: int = 0  # in the release, but revoked or deprecated
    nonexistent: int = 0  # never an ATT&CK technique ID in this release
    cut: int = 0  # valid techniques beyond MAX_TECHNIQUES
    failed: int = 0  # no usable answer at all


class DirectExtractor:
    def __init__(
        self,
        chat: ChatClient,
        names: Mapping[str, str],
        retired: Collection[str],
        max_chars: int,
    ) -> None:
        """names: the active techniques (ID -> name); retired: IDs of revoked or
        deprecated techniques of the same release."""
        self.chat, self.names, self.retired, self.max_chars = chat, names, set(retired), max_chars
        self.counts = DirectCounts()

    def extract(self, text: str) -> ExtractionResult:
        text = text.strip()[: self.max_chars]
        language = detect_language(text)
        try:
            answer = self.chat.complete_json(DIRECT_PROMPT, text, DIRECT_SCHEMA)
            items = list(answer["techniques"])
        except (LLMError, KeyError, TypeError, ValueError) as error:
            log.warning("Direct extraction failed: %s: %s", type(error).__name__, error)
            self.counts.failed += 1
            return ExtractionResult(llm_used=False, language=language)

        best: dict[str, ExtractedTechnique] = {}
        for item in items:
            try:
                technique = str(item["id"]).strip().upper()
                confidence = min(1.0, max(0.05, float(item["confidence"])))
                reason = str(item.get("reason", ""))[:200]
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            self.counts.named += 1
            if technique not in self.names:
                if technique in self.retired:
                    self.counts.retired += 1
                else:
                    self.counts.nonexistent += 1
                continue
            if technique not in best or confidence > best[technique].confidence:
                best[technique] = ExtractedTechnique(technique, self.names[technique], confidence, reason, "llm")
        chosen = sorted(best.values(), key=lambda e: (-e.confidence, e.technique_id))
        self.counts.cut += max(0, len(chosen) - MAX_TECHNIQUES)
        return ExtractionResult(chosen[:MAX_TECHNIQUES], llm_used=True, language=language)


def retired_technique_ids(bundle: Mapping[str, Any]) -> set[str]:
    """ATT&CK IDs of the revoked or deprecated techniques in a STIX bundle."""
    retired = set()
    for obj in bundle.get("objects", []):
        if obj.get("type") != "attack-pattern":
            continue
        if obj.get("revoked") or obj.get("x_mitre_deprecated"):
            for ref in obj.get("external_references", []):
                if ref.get("source_name") == "mitre-attack" and ref.get("external_id"):
                    retired.add(ref["external_id"].upper())
    return retired
