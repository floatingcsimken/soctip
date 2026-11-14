import logging

import httpx
import pytest

from app import llm
from app.llm import AnthropicChatClient, LLMError, OllamaChatClient, OpenRouterChatClient, chat_client

SCHEMA = {"type": "object", "properties": {"ids": {"type": "array"}}, "required": ["ids"]}


class _Response:
    def __init__(self, status: int, body: dict | None = None, text: str = "") -> None:
        self.status_code, self._body, self.text = status, body, text

    @property
    def is_error(self) -> bool:
        return self.status_code >= 400

    def json(self) -> dict:
        if self._body is None:
            raise ValueError("no JSON")
        return self._body


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)


def _capture(monkeypatch, responses: list[_Response]) -> list[dict]:
    calls: list[dict] = []

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "headers": headers, "json": json})
        return responses[min(len(calls), len(responses)) - 1]

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def test_anthropic_forces_the_schema_as_a_tool_and_counts_tokens(monkeypatch):
    body = {
        "content": [{"type": "text", "text": "ignored"}, {"type": "tool_use", "input": {"ids": ["T1"]}}],
        "usage": {"input_tokens": 120, "output_tokens": 15},
    }
    calls = _capture(monkeypatch, [_Response(200, body)])
    client = AnthropicChatClient("claude-haiku-5-5", api_key="secret")

    assert client.complete_json("system", "user", SCHEMA) == {"ids": ["T1"]}
    sent = calls[0]
    assert sent["url"] == llm.ANTHROPIC_URL and sent["headers"]["x-api-key"] == "secret"
    assert sent["json"]["tools"][0]["input_schema"] == SCHEMA
    assert sent["json"]["tool_choice"] == {"type": "tool", "name": "answer"}
    assert sent["json"]["system"] == "system" and sent["json"]["temperature"] == 0
    assert (client.usage.requests, client.usage.input_tokens, client.usage.output_tokens) == (1, 120, 15)


def test_openrouter_asks_for_a_json_schema_answer(monkeypatch):
    body = {
        "choices": [{"message": {"content": '{"ids": ["T2"]}'}}],
        "usage": {"prompt_tokens": 90, "completion_tokens": 7},
    }
    calls = _capture(monkeypatch, [_Response(200, body)])
    client = OpenRouterChatClient("qwen/some-model", api_key="secret", parameters={"temperature", "seed"})

    assert client.complete_json("system", "user", SCHEMA) == {"ids": ["T2"]}
    sent = calls[0]["json"]
    assert calls[0]["headers"]["Authorization"] == "Bearer secret"
    assert sent["response_format"]["json_schema"]["schema"] == SCHEMA
    # No silent free-text fallback, and no provider that keeps or trains on the incident text
    assert sent["provider"] == {"require_parameters": True, "data_collection": "deny"}
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]
    assert (client.usage.input_tokens, client.usage.output_tokens) == (90, 7)
    assert sent["temperature"] == 0 and sent["seed"] == llm.SEED and "reasoning" not in sent


def test_openrouter_sends_only_parameters_the_model_accepts(monkeypatch):
    body = {
        "choices": [{"message": {"content": "{}"}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 70, "completion_tokens_details": {"reasoning_tokens": 60}},
    }
    calls = _capture(monkeypatch, [_Response(200, body)])
    client = OpenRouterChatClient("anthropic/claude", api_key="k", parameters={"reasoning", "response_format"})
    client.complete_json("s", "u", SCHEMA)
    sent = calls[0]["json"]
    assert "temperature" not in sent and "seed" not in sent  # would leave no provider
    assert sent["reasoning"] == {"effort": "minimal"}
    assert client.usage.reasoning_tokens == 60


def test_temporary_errors_are_retried(monkeypatch):
    ok = {"choices": [{"message": {"content": "{}"}}]}
    calls = _capture(monkeypatch, [_Response(429, text="slow down"), _Response(529), _Response(200, ok)])
    assert OpenRouterChatClient("m", api_key="k", parameters=()).complete_json("s", "u", SCHEMA) == {}
    assert len(calls) == 3


def test_permanent_errors_and_bad_answers_raise_llm_error(monkeypatch):
    _capture(monkeypatch, [_Response(400, text="unknown model")])
    with pytest.raises(LLMError, match="nope answered 400"):
        AnthropicChatClient("nope", api_key="k").complete_json("s", "u", SCHEMA)

    _capture(monkeypatch, [_Response(200, {"content": [{"type": "text", "text": "free text"}]})])
    with pytest.raises(LLMError, match="no structured answer"):
        AnthropicChatClient("m", api_key="k").complete_json("s", "u", SCHEMA)

    _capture(monkeypatch, [_Response(200, {"choices": [{"message": {"content": "not json"}}]})])
    with pytest.raises(LLMError, match="no structured answer"):
        OpenRouterChatClient("m", api_key="k", parameters=()).complete_json("s", "u", SCHEMA)


def test_an_error_body_quoting_the_request_reaches_neither_the_log_nor_the_error(monkeypatch, caplog):
    secret = "Kovacs Anna jelszava"  # incident text the provider echoes in its error
    caplog.set_level(logging.INFO, logger="app")
    _capture(monkeypatch, [_Response(400, text=f'{{"error": "invalid request: {secret}"}}')])
    with pytest.raises(LLMError) as raised:
        OpenRouterChatClient("m", api_key="k", parameters=()).complete_json("s", secret, SCHEMA)
    assert secret not in str(raised.value)
    assert not any(secret in r.getMessage() for r in caplog.records)
    assert any(r.getMessage() == "Cloud model m answered 400" for r in caplog.records)


def test_missing_key_is_reported_without_a_request(monkeypatch):
    calls = _capture(monkeypatch, [])
    monkeypatch.setattr(llm.settings, "anthropic_api_key", None)
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY is not set"):
        AnthropicChatClient("m").complete_json("s", "u", SCHEMA)
    assert calls == []


def test_provider_selects_the_client():
    assert isinstance(chat_client("anthropic", "m"), AnthropicChatClient)
    assert isinstance(chat_client("openrouter", "m"), OpenRouterChatClient)
    assert isinstance(chat_client("ollama", "m"), OllamaChatClient)
