import threading
import time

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


def test_chat_requests_are_reproducible_and_serialized(monkeypatch):
    payloads: list[dict] = []
    active, overlaps = [0], [0]

    def fake_post(url, json, timeout):
        active[0] += 1
        overlaps[0] = max(overlaps[0], active[0])
        time.sleep(0.05)
        payloads.append(json)
        active[0] -= 1
        return _Response('{"ok": true}')

    monkeypatch.setattr(httpx, "post", fake_post)
    client = OllamaChatClient(model="qwen2.5:7b", num_ctx=8192)
    threads = [threading.Thread(target=client.complete_json, args=("s", "u", {})) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert overlaps[0] == 1  # never two requests at the same time
    assert all(p["options"] == {"temperature": 0, "seed": llm.SEED, "num_ctx": 8192} for p in payloads)
    assert all("think" not in p for p in payloads)  # qwen2.5 has no thinking mode


def test_unload_other_models_keeps_only_the_requested_ones(monkeypatch):
    class _Ps:
        def json(self):
            return {"models": [{"name": "qwen3:8b"}, {"name": "qwen2.5:7b"}, {"name": "nomic-embed-text:latest"}]}

    unloaded: list[str] = []
    monkeypatch.setattr(httpx, "get", lambda url, timeout: _Ps())
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: unloaded.append(json["model"]) or _Response(""))
    assert llm.unload_other_models({"qwen2.5:7b", "nomic-embed-text"}) == ["qwen3:8b"]
    assert unloaded == ["qwen3:8b"]


def test_thinking_is_switched_off_for_thinking_models(monkeypatch):
    payloads: list[dict] = []
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: payloads.append(json) or _Response("{}"))
    OllamaChatClient(model="qwen3:8b").complete_json("s", "u", {})
    OllamaChatClient(model="hf.co/someone/Foundation-Sec-8B-Instruct-GGUF:Q4_K_M").complete_json("s", "u", {})
    assert payloads[0]["think"] is False
    assert "think" not in payloads[1]
