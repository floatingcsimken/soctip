import pytest

from app.extraction.extractor import (
    DECOMPOSE_PROMPT,
    ENGLISH_DECOMPOSE_PROMPT,
    TechniqueExtractor,
)
from app.extraction.index import TechniqueIndex
from app.extraction.language import detect_language
from tests.test_extraction import NAMES, TEXTS, FakeChat, FakeEmbedding

# The same cases are in frontend/src/language.test.ts: keep the two rules in line
CASES = [
    ("A támadó PowerShell-lel letöltött egy fájlt egy külső szerverről.", "hu"),
    ("Egy nem adminisztrátori fiók SPN információkat kérdezett le az Active Directoryból.", "hu"),
    # Hungarian without accents: only the frequent words show it
    ("A felhasznalo gepen egy script futott, majd a tamado jelszavat kert es utana kilepett.", "hu"),
    # Hungarian notes around an English log line: the Hungarian path handles both
    (
        "Riasztás jött a tartományvezérlőről, utána ez a sor: EventID 4769 TicketEncryptionType 0x17 "
        "ServiceName svc_sql ClientAddress 10.0.4.12, majd több hasonló kérés.",
        "hu",
    ),
    ("An attacker used PowerShell to download an executable from an external server.", "en"),
    # An English log with a Hungarian user name stays English
    (
        "User PELDA\\kovács.ádám logged on from 10.0.4.12; powershell.exe -nop -w hidden -enc JABz "
        "spawned by OUTLOOK.EXE, then 37 TGS requests with RC4 encryption for service accounts.",
        "en",
    ),
    ("4769 0x17 svc_sql 10.0.4.12", "en"),
    ("", "en"),
]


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
