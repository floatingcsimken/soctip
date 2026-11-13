import threading

import httpx
import pytest

from app import cancellation, llm
from app.cancellation import Cancelled, CancelToken
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.llm import OllamaChatClient
from tests.test_extraction import NAMES, TEXTS, FakeChat, FakeEmbedding
from tests.test_llm import FakeStream, ollama_chunks


@pytest.fixture
def token():
    """A fresh token as the current one, for the duration of the test."""
    token = CancelToken()
    reset = cancellation.current.set(token)
    yield token
    cancellation.current.reset(reset)


def test_a_waiting_request_gives_up_when_cancelled(token):
    lock = threading.Lock()
    lock.acquire()  # another request is running
    threading.Timer(0.1, token.cancel).start()
    with pytest.raises(Cancelled):
        cancellation.acquire(lock, poll_seconds=0.02)
    lock.release()


def test_a_queued_model_call_never_starts(token, monkeypatch):
    started: list[str] = []
    monkeypatch.setattr(httpx, "stream", lambda *args, **kwargs: started.append("called"))
    token.cancel()
    with pytest.raises(Cancelled):
        OllamaChatClient(model="m").complete_json("s", "u", {})
    assert started == []
    assert not llm._OLLAMA_LOCK.locked()  # released for the next request


def test_a_running_answer_stops_and_closes_the_connection(token, monkeypatch):
    lines = ollama_chunks('{"ids": ["T1"]}')
    stream = FakeStream(lines, on_line=lambda index: index == 1 and token.cancel())
    monkeypatch.setattr(httpx, "stream", lambda method, url, json, timeout: stream)
    with pytest.raises(Cancelled):
        OllamaChatClient(model="m").complete_json("s", "u", {})
    assert stream.closed  # Ollama stops generating when the connection closes
    assert not llm._OLLAMA_LOCK.locked()


class _CancellingChat(FakeChat):
    """The analyst presses Stop while the model decomposes the text."""

    def __init__(self, token: CancelToken) -> None:
        super().__init__(behaviors=["service tickets"], selection={"techniques": []})
        self.token = token

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        answer = super().complete_json(system, user, schema)
        self.token.cancel()
        return answer


def test_a_cancelled_extraction_stops_without_falling_back(token):
    chat = _CancellingChat(token)
    extractor = TechniqueExtractor(TechniqueIndex.build(TEXTS, FakeEmbedding()), chat, NAMES, TEXTS)
    stages: list[str] = []
    with pytest.raises(Cancelled):  # not an empty result: nothing may look like an answer
        extractor.extract("service tickets", progress=stages.append)
    assert stages == ["decompose"]  # neither the search nor the selection ran
    assert len(chat.schemas) == 1


def test_cancelling_is_not_a_model_error():
    # The extraction falls back to the search hits on model errors; a cancel must not
    assert not issubclass(Cancelled, llm.LLMError)
