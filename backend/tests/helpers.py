import json
from typing import Any

from fastapi.testclient import TestClient


def extract(client: TestClient, body: dict[str, Any]) -> tuple[int, dict[str, Any] | None]:
    """POST /api/extract/stream: the status code, and the result of its last line (None
    when the request was refused, or the stream ended with an error)."""
    response = client.post("/api/extract/stream", json=body)
    if response.status_code != 200:
        return response.status_code, None
    return 200, json.loads(response.text.splitlines()[-1]).get("result")
