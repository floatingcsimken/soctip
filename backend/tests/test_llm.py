import json
import threading
import time
from collections.abc import Callable, Iterator

import httpx

from app import llm
from app.llm import OllamaChatClient


class _Response:
    def __init__(self, content: str) -> None:
        self._content = content

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return {"message": {"content": self._content}}


def ollama_chunks(content: str, **final) -> list[str]:
    """The lines of a streamed Ollama chat answer: the text in pieces, then the closing chunk."""
    middle = len(content) // 2
    pieces = [content[:middle], content[middle:]]
    return [json.dumps({"message": {"content": p}, "done": False}) for p in pieces] + [
        json.dumps({"message": {"content": ""}, "done": True, **final})
    ]


class FakeStream:
    """Stands in for httpx.stream(...): a context manager with the answer's lines."""

    def __init__(self, lines: list[str], on_line: Callable[[int], None] = lambda i: None) -> None:
        self.lines, self.on_line, self.closed = lines, on_line, False

    def __enter__(self) -> "FakeStream":
        return self

    def __exit__(self, *exc) -> None:
        self.closed = True  # leaving the block closes the connection: Ollama stops

    def raise_for_status(self) -> None:
        pass

    def iter_lines(self) -> Iterator[str]:
        for index, line in enumerate(self.lines):
            self.on_line(index)
            yield line


def test_chat_requests_are_reproducible_and_serialized(monkeypatch):
    payloads: list[dict] = []
    active, overlaps = [0], [0]

    class _Counting(FakeStream):
        def __enter__(self):
            active[0] += 1
            overlaps[0] = max(overlaps[0], active[0])
            time.sleep(0.05)
            return self

        def __exit__(self, *exc):
            active[0] -= 1

    def fake_stream(method, url, json, timeout):
        payloads.append(json)
        return _Counting(ollama_chunks('{"ok": true}'))

    monkeypatch.setattr(httpx, "stream", fake_stream)
    client = OllamaChatClient(model="qwen2.5:7b", num_ctx=8192)
    threads = [threading.Thread(target=client.complete_json, args=("s", "u", {})) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert overlaps[0] == 1  # never two requests at the same time
    assert all(p["options"] == {"temperature": 0, "seed": llm.SEED, "num_ctx": 8192} for p in payloads)
    assert all("think" not in p for p in payloads)  # qwen2.5 has no thinking mode
    assert all(p["stream"] is True for p in payloads)  # so a cancelled request can stop


def test_unload_other_models_keeps_only_the_requested_ones(monkeypatch):
    class _Ps:
        def json(self):
            return {"models": [{"name": "qwen3:8b"}, {"name": "qwen2.5:7b"}, {"name": "nomic-embed-text:latest"}]}

    unloaded: list[str] = []
    monkeypatch.setattr(httpx, "get", lambda url, timeout: _Ps())
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: unloaded.append(json["model"]) or _Response(""))
    assert llm.unload_other_models({"qwen2.5:7b", "nomic-embed-text"}) == ["qwen3:8b"]
    assert unloaded == ["qwen3:8b"]


def test_streamed_answer_is_joined_from_its_pieces(monkeypatch):
    monkeypatch.setattr(httpx, "stream", lambda method, url, json, timeout: FakeStream(ollama_chunks('{"ids": ["T1"]}')))
    assert OllamaChatClient(model="m").complete_json("s", "u", {}) == {"ids": ["T1"]}


def test_an_answer_that_keeps_going_is_stopped_at_the_deadline(monkeypatch):
    clock = iter(range(0, 1000, 100))  # every reading of the clock is 100 s later
    monkeypatch.setattr(llm.time, "perf_counter", lambda: next(clock))
    endless = [json.dumps({"message": {"content": "a"}, "done": False})] * 50
    monkeypatch.setattr(httpx, "stream", lambda method, url, json, timeout: FakeStream(endless))
    try:
        OllamaChatClient(model="m", timeout=300).complete_json("s", "u", {})
    except llm.LLMError as error:
        assert "within 300 s" in str(error)
    else:
        raise AssertionError("an endless answer must time out")


def test_an_error_line_from_ollama_is_reported(monkeypatch):
    lines = [json.dumps({"error": "model runner has unexpectedly stopped"})]
    monkeypatch.setattr(httpx, "stream", lambda method, url, json, timeout: FakeStream(lines))
    try:
        OllamaChatClient(model="m").complete_json("s", "u", {})
    except llm.LLMError as error:
        assert "unexpectedly stopped" in str(error)
    else:
        raise AssertionError("the error must be raised")


def test_thinking_is_switched_off_for_thinking_models(monkeypatch):
    payloads: list[dict] = []
    monkeypatch.setattr(
        httpx, "stream", lambda method, url, json, timeout: payloads.append(json) or FakeStream(ollama_chunks("{}"))
    )
    OllamaChatClient(model="qwen3:8b").complete_json("s", "u", {})
    OllamaChatClient(model="hf.co/someone/Foundation-Sec-8B-Instruct-GGUF:Q4_K_M").complete_json("s", "u", {})
    assert payloads[0]["think"] is False
    assert "think" not in payloads[1]
