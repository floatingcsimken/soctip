import json
from pathlib import Path

import pytest

from app.extraction.extractor import (
    DECOMPOSE_PROMPT,
    ENGLISH_DECOMPOSE_PROMPT,
    TechniqueExtractor,
)
from app.extraction.index import TechniqueIndex
from app.extraction.language import detect_language
from tests.test_extraction import NAMES, TEXTS, FakeChat, FakeEmbedding

# Shared with frontend/src/language.test.ts: the two rules must agree on every case
CASES_FILE = Path(__file__).parent / "data" / "language_cases.json"
CASES = [(c["text"], c["language"]) for c in json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]]


@pytest.mark.parametrize(("text", "language"), CASES)
def test_language_detection(text, language):
    assert detect_language(text) == language


def _extractor(chat) -> TechniqueExtractor:
    return TechniqueExtractor(TechniqueIndex.build(TEXTS, FakeEmbedding()), chat, NAMES, TEXTS)


class _RecordingChat(FakeChat):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.systems: list[str] = []

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        self.systems.append(system)
        return super().complete_json(system, user, schema)


def test_english_text_is_not_translated():
    # The model would only copy English text: about half of the step's output for nothing
    chat = _RecordingChat(behaviors=["service tickets requested"], translation="should be ignored")
    result = _extractor(chat).extract("The account requested service tickets for many accounts.")
    assert chat.systems[0] == ENGLISH_DECOMPOSE_PROMPT
    assert "translation" not in chat.schemas[0]["properties"]
    assert result.language == "en"
    assert result.translation == ""


def test_hungarian_text_is_translated_as_before():
    chat = _RecordingChat(behaviors=["service tickets requested"], translation="Service tickets were requested.")
    result = _extractor(chat).extract("A fiók szolgáltatásjegyeket kért sok fiókhoz.")
    assert chat.systems[0] == DECOMPOSE_PROMPT
    assert chat.schemas[0]["required"] == ["translation", "behaviors"]
    assert result.language == "hu"
    assert result.translation == "Service tickets were requested."
