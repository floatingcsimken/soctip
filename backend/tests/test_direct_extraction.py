from typing import Any

from app.llm import LLMError
from evaluation.direct_extraction import (
    MAX_TECHNIQUES,
    DirectExtractor,
    retired_technique_ids,
)

NAMES = {f"T100{i}": f"Technique {i}" for i in range(8)} | {"T1059.001": "PowerShell"}


class FakeChat:
    def __init__(self, answer: Any) -> None:
        self.answer, self.calls = answer, []

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(user)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _item(technique: str, confidence: float = 0.8) -> dict[str, Any]:
    return {"id": technique, "confidence": confidence, "reason": "seen in the text"}


def test_valid_ids_are_kept_and_invented_ones_dropped_and_counted():
    chat = FakeChat({"techniques": [_item("t1059.001", 0.9), _item("T9999"), _item("T1001.900"), _item("T1003")]})
    direct = DirectExtractor(chat, NAMES, retired={"T1001.900"}, max_chars=8000)
    result = direct.extract("Powershell was run with an encoded command.")
    assert [t.technique_id for t in result.techniques] == ["T1059.001", "T1003"]  # by confidence
    assert result.techniques[0].source == "llm" and result.llm_used is True
    assert result.suggestions == []  # no search, nothing close to offer
    assert (direct.counts.named, direct.counts.retired, direct.counts.nonexistent) == (4, 1, 1)


def test_duplicates_keep_the_highest_confidence_and_the_answer_is_capped():
    items = [_item("T1000", 0.3), _item("T1000", 0.7)] + [_item(f"T100{i}", 0.5) for i in range(1, 7)]
    direct = DirectExtractor(FakeChat({"techniques": items}), NAMES, retired=(), max_chars=8000)
    result = direct.extract("A long incident.")
    assert len(result.techniques) == MAX_TECHNIQUES
    assert result.techniques[0].technique_id == "T1000" and result.techniques[0].confidence == 0.7
    assert direct.counts.cut == 2  # 7 distinct valid techniques, 5 kept


def test_a_failed_answer_selects_nothing_and_is_counted():
    direct = DirectExtractor(FakeChat(LLMError("timeout")), NAMES, retired=(), max_chars=8000)
    result = direct.extract("Text.")
    assert result.techniques == [] and result.llm_used is False
    assert direct.counts.failed == 1


def test_text_is_cut_like_in_the_pipeline_and_the_language_reported():
    text = "  A felhasználó jelszavát módosították a tartományvezérlőn, és új fiókot hoztak létre.  "
    chat = FakeChat({"techniques": []})
    DirectExtractor(chat, NAMES, retired=(), max_chars=10).extract(text)
    assert chat.calls == ["A felhaszn"]
    # As in the pipeline, the language of the (cut) text is reported
    assert DirectExtractor(FakeChat({"techniques": []}), NAMES, (), 8000).extract(text).language == "hu"


def test_retired_ids_come_from_revoked_or_deprecated_techniques():
    bundle = {
        "objects": [
            {"type": "attack-pattern", "revoked": True, "external_references": [
                {"source_name": "mitre-attack", "external_id": "T1086"}]},
            {"type": "attack-pattern", "x_mitre_deprecated": True, "external_references": [
                {"source_name": "mitre-attack", "external_id": "t1064"}]},
            {"type": "attack-pattern", "external_references": [
                {"source_name": "mitre-attack", "external_id": "T1059"}]},
            {"type": "course-of-action", "revoked": True, "external_references": [
                {"source_name": "mitre-attack", "external_id": "M1000"}]},
        ]
    }
    assert retired_technique_ids(bundle) == {"T1086", "T1064"}
