"""Replaceable LLM and embedding clients (ADR 0003).

Everything else depends on the ChatClient / EmbeddingClient protocols only, so the
local model and the cloud models (Anthropic, OpenRouter; requirement B3) are
interchangeable without touching the extraction logic.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from app import cancellation
from app.cancellation import Cancelled
from app.config import settings

log = logging.getLogger(__name__)

# A wait for the Ollama lock longer than this is logged: another request is running
SLOW_LOCK_WAIT_SECONDS = 1.0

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


def _log_wait(seconds: float, model: str) -> None:
    """A long wait means another request held Ollama: requests run one at a time."""
    if seconds >= SLOW_LOCK_WAIT_SECONDS:
        log.info("Waited %.1f s for Ollama (another request was running) before %s", seconds, model)


class LLMError(RuntimeError):
    """The model could not be reached or returned an unusable answer."""


class ChatClient(Protocol):
    """Structured output only: the model never writes free text for the user (F8)."""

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
        num_ctx: int = settings.ollama_num_ctx,
    ) -> None:
        self.base_url, self.model, self.timeout, self.keep_alive = base_url, model, timeout, keep_alive
        self.num_ctx = num_ctx

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            # Streamed, so a cancelled extraction can stop mid-answer (app.cancellation)
            "stream": True,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0, "seed": SEED, "num_ctx": self.num_ctx},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "format": schema,  # Ollama structured output (JSON schema)
        }
        if _family(self.model) in THINKING_MODELS:
            payload["think"] = False
        queued = time.perf_counter()
        try:
            cancellation.acquire(_OLLAMA_LOCK)
            try:
                started = time.perf_counter()
                _log_wait(started - queued, self.model)
                try:
                    content, body = self._stream(payload, started)
                finally:
                    elapsed = time.perf_counter() - started
            finally:
                _OLLAMA_LOCK.release()
        except Cancelled:
            log.info("Ollama chat %s cancelled after %.1f s", self.model, time.perf_counter() - queued)
            raise
        except (httpx.HTTPError, LLMError, KeyError, ValueError) as error:
            log.warning(
                "Ollama chat %s failed after %.1f s (timeout %.0f s): %s: %s",
                self.model,
                time.perf_counter() - queued,
                self.timeout,
                type(error).__name__,
                error,
            )
            raise LLMError(f"chat request to {self.model} failed: {error}") from error
        # done_reason "length": the answer hit the output limit and the JSON is cut
        log.info(
            "Ollama chat %s: %.1f s, %s input + %s output tokens, stopped: %s",
            self.model,
            elapsed,
            body.get("prompt_eval_count", "?"),
            body.get("eval_count", "?"),
            body.get("done_reason", "?"),
        )
        try:
            return json.loads(content)
        except json.JSONDecodeError as error:
            log.warning("Ollama chat %s returned invalid JSON (%d characters)", self.model, len(content))
            raise LLMError(f"{self.model} returned invalid JSON") from error

    def _stream(self, payload: dict[str, Any], started: float) -> tuple[str, dict[str, Any]]:
        """The answer's text and Ollama's closing chunk (token counts, done_reason).

        httpx's timeout limits the wait for each chunk, not the whole answer, so a model
        that keeps writing would never time out: the deadline below covers the whole
        call. Leaving the with block closes the connection, and Ollama stops generating.
        """
        token = cancellation.current.get()
        parts: list[str] = []
        with httpx.stream("POST", f"{self.base_url}/api/chat", json=payload, timeout=self.timeout) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                token.raise_if_cancelled()
                if time.perf_counter() - started > self.timeout:
                    raise LLMError(f"no complete answer within {self.timeout:.0f} s")
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if "error" in chunk:
                    raise LLMError(str(chunk["error"]))
                parts.append(chunk.get("message", {}).get("content", ""))
                if chunk.get("done"):
                    return "".join(parts), chunk
        raise LLMError("the answer ended before Ollama finished it")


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
            queued = time.perf_counter()
            try:
                cancellation.acquire(_OLLAMA_LOCK)  # a queued search gives up when cancelled
                try:
                    started = time.perf_counter()
                    _log_wait(started - queued, self.model)
                    response = httpx.post(f"{self.base_url}/api/embed", json=payload, timeout=self.timeout)
                finally:
                    _OLLAMA_LOCK.release()
                response.raise_for_status()
                vectors.extend(response.json()["embeddings"])
            except (httpx.HTTPError, KeyError, ValueError) as error:
                log.warning("Ollama embedding %s failed: %s: %s", self.model, type(error).__name__, error)
                raise LLMError(f"embedding request to {self.model} failed: {error}") from error
            # Every search embeds its query: DEBUG, or the log fills with these
            log.debug(
                "Ollama embedding %s: %d texts in %.2f s",
                self.model,
                len(payload["input"]),
                time.perf_counter() - started,
            )
        return vectors


# --- Cloud models (requirement B3: local vs. cloud comparison) -------------------

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
CLOUD_TIMEOUT_SECONDS = 120.0
MAX_OUTPUT_TOKENS = 4096  # the decomposition repeats Hungarian text as a translation
RETRIES = 4  # rate limits (429) and overloaded servers (5xx, 529) are temporary
RETRY_STATUSES = frozenset({408, 409, 429, 500, 502, 503, 504, 529})
Provider = Literal["ollama", "anthropic", "openrouter"]


@dataclass
class Usage:
    """Tokens billed so far: the cost side of the comparison."""

    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0  # including reasoning
    reasoning_tokens: int = 0


def _post_with_retries(
    url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float
) -> dict[str, Any]:
    model = payload.get("model", "?")
    # A request already sent cannot be taken back; a cancelled extraction sends no new one
    token = cancellation.current.get()
    for attempt in range(RETRIES + 1):
        token.raise_if_cancelled()
        started = time.perf_counter()
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=timeout)
        except httpx.TransportError as error:
            log.warning("Cloud model %s: attempt %d failed: %s: %s", model, attempt + 1, type(error).__name__, error)
            if attempt == RETRIES:
                raise LLMError(f"request to {url} failed: {error}") from error
        else:
            if response.status_code not in RETRY_STATUSES or attempt == RETRIES:
                if response.is_error:
                    # The status says enough (401 key, 402 credit, 404 model, 400 request);
                    # the body could quote the request, i.e. the incident text, so it is
                    # logged only on DEBUG and never passed on (logging_config)
                    log.warning("Cloud model %s answered %d", model, response.status_code)
                    log.debug("Cloud model %s error body: %s", model, response.text[:300])
                    raise LLMError(f"{model} answered {response.status_code}")
                log.info("Cloud model %s: answered in %.1f s", model, time.perf_counter() - started)
                try:
                    return response.json()
                except ValueError as error:
                    raise LLMError(f"{url} returned invalid JSON") from error
            log.warning(
                "Cloud model %s: attempt %d answered %d, retrying in %d s",
                model,
                attempt + 1,
                response.status_code,
                2**attempt,
            )
        time.sleep(2**attempt)  # the next attempt checks the token first
    raise AssertionError("unreachable")


def _key(secret: Any, name: str) -> str:
    if secret is None:
        raise LLMError(f"{name} is not set (put it into .env)")
    return secret.get_secret_value() if hasattr(secret, "get_secret_value") else str(secret)


class AnthropicChatClient:
    """Claude via the Messages API; the JSON schema becomes a tool the model must call,
    which is how the API guarantees structured output."""

    def __init__(self, model: str, api_key: Any = None, timeout: float = CLOUD_TIMEOUT_SECONDS) -> None:
        self.model, self.timeout = model, timeout
        self._api_key = api_key if api_key is not None else settings.anthropic_api_key
        self.usage = Usage()

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "temperature": 0,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "tools": [{"name": "answer", "description": "Give the answer.", "input_schema": schema}],
            "tool_choice": {"type": "tool", "name": "answer"},
        }
        headers = {"x-api-key": _key(self._api_key, "ANTHROPIC_API_KEY"), "anthropic-version": ANTHROPIC_VERSION}
        body = _post_with_retries(ANTHROPIC_URL, headers, payload, self.timeout)
        self.usage.requests += 1
        self.usage.input_tokens += body.get("usage", {}).get("input_tokens", 0)
        self.usage.output_tokens += body.get("usage", {}).get("output_tokens", 0)
        for block in body.get("content", []):
            if block.get("type") == "tool_use" and isinstance(block.get("input"), dict):
                return block["input"]
        raise LLMError(f"{self.model} gave no structured answer")


def openrouter_parameters(model: str) -> frozenset[str]:
    """The request parameters OpenRouter accepts for a model (public model list)."""
    try:
        models = httpx.get(OPENROUTER_MODELS_URL, timeout=30).json()["data"]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise LLMError(f"OpenRouter model list unavailable: {error}") from error
    for entry in models:
        if entry.get("id") == model:
            return frozenset(entry.get("supported_parameters") or ())
    raise LLMError(f"OpenRouter has no model {model}")


class OpenRouterChatClient:
    """Any model behind OpenRouter's OpenAI-compatible API, with a JSON-schema answer.

    Only providers that support every requested parameter are used, so a model cannot
    silently drop the schema and answer in free text. Hence the settings for
    reproducibility (temperature 0, seed) are sent only where the model accepts them:
    newer Claude models take neither. Reasoning models get the lowest reasoning
    effort, the closest to the local model's think=False; some cannot switch it off.
    """

    def __init__(
        self,
        model: str,
        api_key: Any = None,
        timeout: float = CLOUD_TIMEOUT_SECONDS,
        parameters: Collection[str] | None = None,  # None: looked up on first use
    ) -> None:
        self.model, self.timeout = model, timeout
        self._api_key = api_key if api_key is not None else settings.openrouter_api_key
        self._parameters = frozenset(parameters) if parameters is not None else None
        self.usage = Usage()

    @property
    def parameters(self) -> frozenset[str]:
        if self._parameters is None:
            self._parameters = openrouter_parameters(self.model)
        return self._parameters

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
            # require_parameters: no provider that would drop the schema; data_collection:
            # no provider that stores or trains on the request (the incident text)
            "provider": {"require_parameters": True, "data_collection": "deny"},
        }
        if "temperature" in self.parameters:
            payload["temperature"] = 0
        if "seed" in self.parameters:
            payload["seed"] = SEED
        if "reasoning" in self.parameters:
            payload["reasoning"] = {"effort": "minimal"}
        headers = {"Authorization": f"Bearer {_key(self._api_key, 'OPENROUTER_API_KEY')}"}
        body = _post_with_retries(OPENROUTER_URL, headers, payload, self.timeout)
        self.usage.requests += 1
        usage = body.get("usage", {})
        self.usage.input_tokens += usage.get("prompt_tokens", 0)
        self.usage.output_tokens += usage.get("completion_tokens", 0)
        self.usage.reasoning_tokens += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        try:
            content = body["choices"][0]["message"]["content"]
            return json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
            raise LLMError(f"{self.model} gave no structured answer") from error


def chat_client(provider: Provider, model: str) -> ChatClient:
    if provider == "anthropic":
        return AnthropicChatClient(model)
    if provider == "openrouter":
        return OpenRouterChatClient(model)
    return OllamaChatClient(model=model)
