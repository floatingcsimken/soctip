"""The incident text never reaches the log file - through the whole API, on DEBUG level
too, on the success path, the model-outage fallback and an unexpected error."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.llm import LLMError
from app.logging_config import LOG_FILE, LOGGER
from app.service import AnalysisService
from tests.test_extraction import FakeChat, FakeEmbedding

LOCAL = "http://127.0.0.1"
SECRET = "kovacs.anna PENZUGY-WS042 Jelszo123"  # names, hosts, passwords in an incident


class _DownChat(FakeChat):
    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        raise LLMError("chat request to qwen3:4b failed: ReadTimeout")


class _BrokenChat(FakeChat):
    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        raise RuntimeError("bug in a model client")


@pytest.mark.parametrize(
    "chat",
    [
        FakeChat(behaviors=["three"], selection={"techniques": [{"id": "T3", "confidence": 0.8, "reason": "r"}]}),
        _DownChat(),
        _BrokenChat(),
    ],
    ids=["success", "model-down", "unexpected-error"],
)
def test_the_incident_text_is_never_logged(store, tmp_path, chat):
    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = TechniqueExtractor(
        TechniqueIndex.build(texts, FakeEmbedding()), chat, {t: i.name for t, i in store.techniques.items()}, texts
    )
    service = AnalysisService(store, [], [], [], extractor=extractor)
    app = create_app(lambda: service, log_dir=tmp_path, log_level="DEBUG")
    # A bug answers 500 like a real server would, instead of raising in the test
    with TestClient(app, base_url=LOCAL, raise_server_exceptions=False) as client:
        client.post("/api/extract/stream", json={"text": f"three: {SECRET}", "tags": "T1"})
        client.post("/api/extract", json={"text": f"three: {SECRET}"})
        client.post("/api/analyze", json={"observed": [{"technique_id": "T1"}]})
    for handler in logging.getLogger(LOGGER).handlers:
        handler.flush()

    log = (tmp_path / LOG_FILE).read_text(encoding="utf-8")
    assert "Extraction requested" in log  # the requests were logged...
    for part in SECRET.split():
        assert part not in log  # ...but no part of the text
