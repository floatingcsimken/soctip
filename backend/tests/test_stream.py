"""The streamed extraction end to end, on a real server: a closed connection must stop
the work in the backend (TestClient cannot disconnect, so uvicorn runs in a thread)."""

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from app import cancellation
from app.api.main import create_app
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.model_catalog import ModelCatalog
from app.service import AnalysisService
from tests.test_extraction import FakeChat, FakeEmbedding


class _SlowChat(FakeChat):
    """Answers the decomposition, then 'thinks' until the request is cancelled."""

    def __init__(self) -> None:
        super().__init__(behaviors=["three"], selection={"techniques": []})
        self.cancelled = threading.Event()

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        if "behaviors" in schema["properties"]:
            return super().complete_json(system, user, schema)
        token = cancellation.current.get()
        for _ in range(200):  # at most 10 s
            if token.cancelled:
                self.cancelled.set()
                token.raise_if_cancelled()
            time.sleep(0.05)
        raise AssertionError("the selection was never cancelled")


class _BrokenChat(FakeChat):
    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        raise RuntimeError("bug in a model client")


def _service(store, chat) -> AnalysisService:
    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = TechniqueExtractor(
        TechniqueIndex.build(texts, FakeEmbedding()), chat, {t: i.name for t, i in store.techniques.items()}, texts
    )
    return AnalysisService(store, [], [], [], models=ModelCatalog(extractor))


@pytest.fixture
def serve():
    """Run an app on a free local port; yields its base URL."""
    servers = []

    def start(service: AnalysisService) -> str:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        config = uvicorn.Config(create_app(lambda: service), host="127.0.0.1", port=port, log_level="warning")
        server = uvicorn.Server(config)
        threading.Thread(target=server.run, daemon=True).start()
        servers.append(server)
        for _ in range(100):
            if server.started:
                return f"http://127.0.0.1:{port}"
            time.sleep(0.05)
        raise AssertionError("server did not start")

    yield start
    for server in servers:
        server.should_exit = True


def test_closing_the_connection_cancels_the_running_extraction(store, serve):
    chat = _SlowChat()
    base = serve(_service(store, chat))
    with httpx.stream("POST", f"{base}/api/extract/stream", json={"text": "three"}, timeout=10) as response:
        for line in response.iter_lines():
            if json.loads(line).get("stage") == "select":
                break  # the Stop button: the client goes away mid-selection
    assert chat.cancelled.wait(5), "the backend kept working after the client left"


def test_an_unexpected_error_ends_the_stream_with_an_error_event(store, serve):
    base = serve(_service(store, _BrokenChat()))
    with httpx.stream("POST", f"{base}/api/extract/stream", json={"text": "three"}, timeout=10) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    # A bug is no model outage: it is not hidden behind the search fallback, the client is
    # told (instead of waiting forever for a thread that died)
    assert events[-1] == {"error": "Technique extraction failed, see the backend log"}
