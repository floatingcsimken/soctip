"""Replaceable LLM and embedding clients (ADR 0003).

Everything else depends on the ChatClient / EmbeddingClient protocols only, so a
cloud model can be added later without touching the extraction logic.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Collection
from typing import Any, Protocol

import httpx

from app.config import settings

# Ollama batches concurrent requests together, which changes the floating-point
# results slightly, and a language model's answer can diverge from such a small
# difference. One request at a time (plus a fixed seed) keeps answers reproducible;
# on CPU parallel requests would not be faster anyway.
_OLLAMA_LOCK = threading.Lock()
SEED = 0

# Models with a "thinking" mode: on CPU it would take minutes per answer, and our
# answers are short, schema-constrained choices. Others reject the parameter.
THINKING_MODELS = frozenset({"qwen3"})


def _family(model: str) -> str:
    return model.split(":")[0].split("/")[-1]


def _with_tag(model: str) -> str:
    return model if ":" in model.split("/")[-1] else f"{model}:latest"


def unload_other_models(keep: Collection[str], base_url: str = settings.ollama_url) -> list[str]:
    """Unload every model Ollama holds in memory except the ones in keep.

    Models stay loaded for keep_alive (30 min) to keep the UI fast; when an evaluation
    switches between ~5 GB models, they pile up, the machine swaps and every request
    times out. Best effort: returns the unloaded names, ignores Ollama errors.
    """
    wanted = {_with_tag(m) for m in keep}
    try:
        loaded = [m["name"] for m in httpx.get(f"{base_url}/api/ps", timeout=10).json()["models"]]
        unloaded = [m for m in loaded if _with_tag(m) not in wanted]
        for model in unloaded:
            httpx.post(f"{base_url}/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
    except (httpx.HTTPError, KeyError, ValueError):
        return []
    return unloaded


class LLMError(RuntimeError):
    """The model could not be reached or returned an unusable answer."""


class ChatClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]: ...


class EmbeddingClient(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaChatClient:
    def __init__(
        self,
        base_url: str = settings.ollama_url,
        model: str = settings.chat_model,
        timeout: float = settings.llm_timeout_seconds,
        keep_alive: str = settings.ollama_keep_alive,
    ) -> None:
        self.base_url, self.model, self.timeout, self.keep_alive = base_url, model, timeout, keep_alive

    def _chat(self, system: str, user: str, response_format: dict[str, Any] | None = None) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0, "seed": SEED},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if response_format is not None:
            payload["format"] = response_format  # Ollama structured output (JSON schema)
        if _family(self.model) in THINKING_MODELS:
            payload["think"] = False
        try:
            with _OLLAMA_LOCK:
                response = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            response.raise_for_status()
            return response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise LLMError(f"chat request to {self.model} failed: {error}") from error

    def complete(self, system: str, user: str) -> str:
        return self._chat(system, user)

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        content = self._chat(system, user, schema)
        try:
            return json.loads(content)
        except json.JSONDecodeError as error:
            raise LLMError(f"{self.model} returned invalid JSON") from error


class OllamaEmbeddingClient:
    BATCH_SIZE = 64

    def __init__(
        self,
        base_url: str = settings.ollama_url,
        model: str = settings.embedding_model,
        timeout: float = settings.llm_timeout_seconds,
        keep_alive: str = settings.ollama_keep_alive,
    ) -> None:
        self.base_url, self.model, self.timeout, self.keep_alive = base_url, model, timeout, keep_alive

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH_SIZE):
            payload = {
                "model": self.model,
                "input": texts[start : start + self.BATCH_SIZE],
                "keep_alive": self.keep_alive,
            }
            try:
                with _OLLAMA_LOCK:
                    response = httpx.post(f"{self.base_url}/api/embed", json=payload, timeout=self.timeout)
                response.raise_for_status()
                vectors.extend(response.json()["embeddings"])
            except (httpx.HTTPError, KeyError, ValueError) as error:
                raise LLMError(f"embedding request to {self.model} failed: {error}") from error
        return vectors
