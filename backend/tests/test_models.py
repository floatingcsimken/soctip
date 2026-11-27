import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import CloudModel
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.model_catalog import LOCAL_MODEL, ExtractionUnavailableError, ModelCatalog, UnknownModelError
from app.service import AnalysisService
from tests.helpers import extract
from tests.test_extraction import FakeChat, FakeEmbedding

LOCAL = "http://127.0.0.1"
CLOUD = [
    CloudModel(provider="openrouter", model="google/gemini-3.8-flash", label="Gemini 3.8 Flash"),
    CloudModel(provider="anthropic", model="claude-opus-5-5", label="Claude Opus 5.5"),
]
SELECTION = {"techniques": [{"id": "T3", "confidence": 0.8, "reason": "r"}]}


def _service(store, keys=("openrouter",), with_extractor=True) -> tuple[AnalysisService, dict]:
    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = (
        TechniqueExtractor(
            TechniqueIndex.build(texts, FakeEmbedding()),
            FakeChat(behaviors=["three"], selection=SELECTION),
            {t: info.name for t, info in store.techniques.items()},
            texts,
        )
        if with_extractor
        else None
    )
    made: dict[str, FakeChat] = {}

    def factory(provider, model):
        made[f"{provider}:{model}"] = FakeChat(behaviors=["three"], selection=SELECTION)
        return made[f"{provider}:{model}"]

    models = ModelCatalog(extractor, CLOUD, has_key=lambda p: p in keys, chat_factory=factory)
    service = AnalysisService(store, [], [], [], models=models)
    return service, made


def test_local_first_then_cloud_models_with_their_availability(store):
    service, _ = _service(store, keys=("openrouter",))
    options = service.models.options()
    assert [o.id for o in options] == [LOCAL_MODEL, "openrouter:google/gemini-3.8-flash", "anthropic:claude-opus-5-5"]
    assert [o.cloud for o in options] == [False, True, True]
    assert [o.available for o in options] == [True, True, False]
    assert "ANTHROPIC_API_KEY" in options[2].reason


def test_there_is_no_global_switch_to_a_cloud_model(monkeypatch):
    # The "local" option must be local: an old CHAT_PROVIDER in .env cannot reroute it
    import inspect

    from app.config import Settings
    from app.service import build_extractor

    monkeypatch.setenv("CHAT_PROVIDER", "openrouter")
    assert not hasattr(Settings(), "chat_provider")
    assert inspect.signature(build_extractor).parameters["chat_provider"].default == "ollama"


def test_nothing_is_available_without_the_search_index(store):
    service, _ = _service(store, with_extractor=False)
    assert not any(o.available for o in service.models.options())


def test_a_cloud_model_replaces_only_the_language_model(store):
    service, made = _service(store)
    service.extract("three", model="openrouter:google/gemini-3.8-flash")
    service.extract("three", model="openrouter:google/gemini-3.8-flash")
    chat = made["openrouter:google/gemini-3.8-flash"]
    assert len(made) == 1  # one client, reused
    assert len(chat.schemas) == 4  # both requests went to the cloud model (2 steps each)
    assert service.models.extractor.chat.schemas == []  # the local model was not asked


def test_the_local_model_is_the_default(store):
    service, made = _service(store)
    service.extract("three")
    assert made == {}
    assert len(service.models.extractor.chat.schemas) == 2


def test_unknown_and_unusable_models_are_rejected(store):
    service, _ = _service(store, keys=())
    with pytest.raises(UnknownModelError):
        service.extract("three", model="openrouter:no-such-model")
    with pytest.raises(ExtractionUnavailableError):
        service.extract("three", model="openrouter:google/gemini-3.8-flash")


def test_api_lists_models_and_checks_the_choice_before_any_work(store):
    service, _ = _service(store, keys=("openrouter",))
    with TestClient(create_app(lambda: service), base_url=LOCAL) as client:
        models = client.get("/api/models").json()
        assert models[0] == {
            "id": "local",
            "label": models[0]["label"],
            "cloud": False,
            "available": True,
            "reason": "",
        }
        assert client.post("/api/extract/stream", json={"text": "three", "model": "nope"}).status_code == 422
        no_key = client.post("/api/extract/stream", json={"text": "three", "model": "anthropic:claude-opus-5-5"})
        assert no_key.status_code == 503
        # Tags alone need no model, whatever is chosen
        assert extract(client, {"tags": "T1", "model": "nope"})[0] == 200
        status, result = extract(client, {"text": "three", "model": "openrouter:google/gemini-3.8-flash"})
        assert status == 200
        assert result["language"] == "en"


def test_the_cloud_model_list_can_be_replaced_in_env(monkeypatch):
    import json

    from pydantic import ValidationError

    from app.config import Settings

    models = [{"provider": "anthropic", "model": "claude-haiku-5-5", "label": "Claude Haiku 5.5"}]
    monkeypatch.setenv("CLOUD_MODELS", json.dumps(models))
    assert [m.model for m in Settings().cloud_models] == ["claude-haiku-5-5"]
    # A typo fails at startup, not silently with the default list
    monkeypatch.setenv("CLOUD_MODELS", json.dumps([{"provider": "openai", "model": "x", "label": "x"}]))
    with pytest.raises(ValidationError):
        Settings()
