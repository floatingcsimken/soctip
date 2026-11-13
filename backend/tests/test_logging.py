import logging
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.llm import LLMError, OllamaChatClient
from app.logging_config import LOG_FILE, LOGGER, request_id, setup_logging
from app.service import AnalysisService
from tests.test_extraction import NAMES, TEXTS, FakeChat, FakeEmbedding

LOCAL = "http://127.0.0.1"
SECRET = "Kovacs Anna jelszava kiszivargott"  # an incident text that must not reach the log


@pytest.fixture(autouse=True)
def restore_logger():
    """setup_logging changes the package logger; leave it as the other tests expect."""
    logger = logging.getLogger(LOGGER)
    level = logger.level
    yield
    for handler in [h for h in logger.handlers if getattr(h, "_soctip", False)]:
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(level)


def _soctip_handlers() -> list[logging.Handler]:
    return [h for h in logging.getLogger(LOGGER).handlers if getattr(h, "_soctip", False)]


def test_setup_writes_the_request_id_to_the_file_and_can_be_called_again(tmp_path):
    setup_logging("INFO", tmp_path)
    setup_logging("INFO", tmp_path)  # e.g. a second app in the same process
    assert len(_soctip_handlers()) == 2  # console + file, not doubled

    token = request_id.set("abc12345")
    try:
        logging.getLogger("app.test").info("hello")
    finally:
        request_id.reset(token)
    for handler in _soctip_handlers():
        handler.flush()
    line = (tmp_path / LOG_FILE).read_text(encoding="utf-8").strip()
    assert re.search(r"INFO +\[abc12345\] app\.test: hello$", line)


def test_without_a_directory_only_the_console_is_used(tmp_path):
    setup_logging("WARNING", None)
    assert [type(h) for h in _soctip_handlers()] == [logging.StreamHandler]
    assert logging.getLogger(LOGGER).level == logging.WARNING


def _extractor(chat) -> TechniqueExtractor:
    return TechniqueExtractor(TechniqueIndex.build(TEXTS, FakeEmbedding()), chat, NAMES, TEXTS)


def test_extraction_logs_every_step_but_not_the_text(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    chat = FakeChat(
        behaviors=["requested service tickets"],
        selection={"techniques": [{"id": "T1558.003", "confidence": 0.9, "reason": "tickets"}]},
    )
    _extractor(chat).extract(f"{SECRET}: service tickets requested")

    messages = [r.getMessage() for r in caplog.records]
    assert any(m.startswith("Step 1/3 decompose: done") for m in messages)
    assert any(m.startswith("Step 2/3 search:") and "T1558.003" in m for m in messages)
    assert any(m.startswith("Step 3/3 select: done") and "T1558.003 (0.90)" in m for m in messages)
    assert not any("Kovacs" in m for m in messages)
    assert not any("requested service tickets" in m for m in messages)  # DEBUG only


def test_action_sentences_are_logged_on_debug_level(caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    _extractor(FakeChat(behaviors=["requested service tickets"])).extract("tickets")
    assert any(r.levelno == logging.DEBUG and "requested service tickets" in r.getMessage() for r in caplog.records)


def test_a_failing_model_is_logged_with_the_fallback(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    _extractor(FakeChat(fail=True)).extract("service tickets")
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(m.startswith("Decomposition failed: LLMError: down") for m in warnings)
    assert any(m.startswith("No usable answer from the language model") for m in warnings)


class _ChatResponse:
    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return {
            "message": {"content": '{"ok": true}'},
            "prompt_eval_count": 812,
            "eval_count": 57,
            "done_reason": "stop",
        }


def test_ollama_chat_logs_duration_tokens_and_stop_reason(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: _ChatResponse())
    OllamaChatClient(model="qwen3:4b").complete_json("s", "u", {})
    assert any(
        re.fullmatch(r"Ollama chat qwen3:4b: [\d.]+ s, 812 input \+ 57 output tokens, stopped: stop", r.getMessage())
        for r in caplog.records
    )


def test_ollama_timeout_is_logged(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)

    def timeout(url, json, timeout):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "post", timeout)
    with pytest.raises(LLMError):
        OllamaChatClient(model="qwen3:4b", timeout=300).complete_json("s", "u", {})
    assert any(
        r.levelno == logging.WARNING and "(timeout 300 s): ReadTimeout" in r.getMessage() for r in caplog.records
    )


def test_a_streamed_extraction_logs_under_the_id_of_its_request(store, tmp_path):
    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = TechniqueExtractor(
        TechniqueIndex.build(texts, FakeEmbedding()),
        FakeChat(behaviors=["three"], selection={"techniques": [{"id": "T3", "confidence": 0.8, "reason": "r"}]}),
        {t: info.name for t, info in store.techniques.items()},
        texts,
    )
    service = AnalysisService(store, [], [], [], extractor=extractor)
    with TestClient(create_app(lambda: service, log_dir=tmp_path), base_url=LOCAL) as client:
        client.post("/api/extract/stream", json={"text": "three"})
    for handler in _soctip_handlers():
        handler.flush()

    lines = (tmp_path / LOG_FILE).read_text(encoding="utf-8").splitlines()
    request = next(line for line in lines if "POST /api/extract/stream -> 200" in line)
    step = next(line for line in lines if "Step 3/3 select: done" in line)
    request_ids = [re.search(r"\[(\w+)\]", line).group(1) for line in (request, step)]
    assert request_ids[0] == request_ids[1] != "-"
    assert any("Ready in" in line for line in lines)
