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
    client = OllamaChatClient()
    threads = [threading.Thread(target=client.complete_json, args=("s", "u", {})) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert overlaps[0] == 1  # never two requests at the same time
    assert all(p["options"] == {"temperature": 0, "seed": llm.SEED} for p in payloads)
