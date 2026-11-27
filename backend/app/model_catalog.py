"""The chat models an extraction can use (ADR 0006): the local one and the configured
cloud ones, whether each can be used now, and the extractor bound to the chosen one."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.config import CloudModel, settings
from app.extraction.extractor import TechniqueExtractor
from app.llm import ChatClient, Provider, chat_client

LOCAL_MODEL = "local"  # the model ID of the default, local chat model


class ExtractionUnavailableError(RuntimeError):
    """Technique extraction needs the embedding model, which is not reachable."""


class UnknownModelError(ValueError):
    """The request names a chat model that is not offered."""


@dataclass(frozen=True)
class ModelOption:
    """A chat model the analyst can choose for the extraction."""

    id: str  # "local", or "<provider>:<model>"
    label: str
    provider: Provider
    model: str
    cloud: bool  # the incident text leaves the machine
    available: bool
    reason: str = ""  # why it is not available


def has_key(provider: Provider) -> bool:
    key = {"anthropic": settings.anthropic_api_key, "openrouter": settings.openrouter_api_key}.get(provider)
    return key is not None and bool(key.get_secret_value().strip())


class ModelCatalog:
    def __init__(
        self,
        extractor: TechniqueExtractor | None = None,
        cloud_models: Sequence[CloudModel] = (),
        has_key: Callable[[Provider], bool] = has_key,
        chat_factory: Callable[[Provider, str], ChatClient] = chat_client,
    ) -> None:
        # The extractor with the local model; None when its search index could not be built
        self.extractor = extractor
        self._cloud_models = list(cloud_models)
        self._has_key, self._chat_factory = has_key, chat_factory
        self._chats: dict[str, ChatClient] = {}  # cloud clients, reused across requests

    def options(self) -> list[ModelOption]:
        """The local model first, then the cloud models; unusable ones say why."""
        no_index = "technique extraction is not available (is Ollama running?)"
        options = [
            ModelOption(
                LOCAL_MODEL,
                f"Local ({settings.chat_model})",
                "ollama",
                settings.chat_model,
                cloud=False,
                available=self.extractor is not None,
                reason="" if self.extractor is not None else no_index,
            )
        ]
        for m in self._cloud_models:
            if self.extractor is None:
                reason = no_index
            elif not self._has_key(m.provider):
                reason = f"no API key ({m.provider.upper()}_API_KEY in .env)"
            else:
                reason = ""
            options.append(
                ModelOption(f"{m.provider}:{m.model}", m.label, m.provider, m.model, True, not reason, reason)
            )
        return options

    def option(self, model_id: str) -> ModelOption:
        """The offered model with this ID; raises if it is unknown or unusable."""
        option = next((o for o in self.options() if o.id == model_id), None)
        if option is None:
            raise UnknownModelError(f"unknown model: {model_id}")
        if not option.available:
            raise ExtractionUnavailableError(f"{option.label}: {option.reason}")
        return option

    def extractor_for(self, model_id: str) -> TechniqueExtractor:
        """The extractor that uses this model: the search index is shared, only the
        language model differs."""
        if self.extractor is None:
            raise ExtractionUnavailableError("the embedding model was not reachable at startup")
        option = self.option(model_id)
        if option.id == LOCAL_MODEL:
            return self.extractor
        if option.id not in self._chats:
            self._chats[option.id] = self._chat_factory(option.provider, option.model)
        return self.extractor.with_chat(self._chats[option.id])
