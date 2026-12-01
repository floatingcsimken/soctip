from pathlib import Path

from typing import Literal

from pydantic import BaseModel, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class CloudModel(BaseModel):
    """A cloud chat model the analyst can choose for the extraction (ADR 0006)."""

    provider: Literal["anthropic", "openrouter"]
    model: str  # the provider's model ID
    label: str  # shown in the UI


class Settings(BaseSettings):
    # .env is looked up both in backend/ and in the repository root
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # 127.0.0.1, not localhost: on Windows localhost tries IPv6 first (~2 s per connection)
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "socpassword"

    # MITRE ATT&CK Enterprise, pinned to one release so results are reproducible
    attack_version: str = "20.0"
    # MITRE CTID Attack Flow corpus, pinned to a commit for reproducible results
    attack_flow_contents_api: str = (
        "https://api.github.com/repos/center-for-threat-informed-defense/attack-flow/contents/corpus"
    )
    attack_flow_ref: str = "5c8bf4ca9ff64ef9b55c38a2505db318750cbcda"
    data_dir: Path = Path("data/raw")

    # Host headers the API answers to. Blocks DNS rebinding: a web page whose domain is
    # re-pointed to 127.0.0.1 could otherwise call the local API from the browser.
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]

    # Local LLM via Ollama (ADR 0003); 127.0.0.1 avoids the IPv6 localhost delay on Windows
    ollama_url: str = "http://127.0.0.1:11434"
    # Only used for technique extraction (structured output); docs/experiments.md, F6, F7, F9
    chat_model: str = "qwen3:4b-instruct-2507-q4_K_M"
    # Multilingual; best retrieval in English and Hungarian (docs/experiments.md, F4-F5)
    embedding_model: str = "qwen3-embedding:0.6b"
    llm_timeout_seconds: float = 300.0
    # Context window of the chat model in tokens. Ollama's default (4096) cut long logs;
    # the model supports 262k, but on CPU with 16 GB RAM the KV cache (~150 KB per token
    # for qwen3:4b) and the prompt processing time grow with it (docs/megfontolasok.md)
    ollama_num_ctx: int = 8192
    # Longer input is cut: for Hungarian text the decomposition repeats it as a translation, so input
    # and answer together must fit into ollama_num_ctx (~3 characters per token in Hungarian)
    extraction_max_chars: int = 8000
    ollama_keep_alive: str = "30m"  # keep the model loaded between requests
    embedding_cache_dir: Path = Path("data/cache")  # one file per embedding model
    # Precomputed index shipped in the repository: seeds a missing cache, so the first start
    # does not have to embed every document (about an hour on a CPU)
    embedding_bundle_dir: Path = Path("data/bundled")
    # ATT&CK procedure examples added to the search index per technique (0 = off);
    # docs/experiments.md, F3: needed by the plain-language decomposition
    procedure_examples_per_technique: int = 5
    # Cloud chat models (requirement B3, ADR 0006). The default is always the local model:
    # a cloud provider receives the incident text, so it is used only when the analyst
    # picks it for an extraction - there is deliberately no global switch.
    # The keys belong in .env only (git-ignored): ANTHROPIC_API_KEY, OPENROUTER_API_KEY
    anthropic_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    # Offered in the UI next to the local model; usable only with the provider's key.
    # Overridable in .env as JSON (CLOUD_MODELS=[{"provider": ..., "model": ..., "label": ...}])
    cloud_models: list[CloudModel] = [
        CloudModel(provider="openrouter", model="google/gemini-3.8-flash", label="Gemini 3.8 Flash"),
        CloudModel(provider="openrouter", model="anthropic/claude-sonnet-5.5", label="Claude Sonnet 5.5"),
        CloudModel(provider="openrouter", model="anthropic/claude-opus-5.5", label="Claude Opus 5.5"),
    ]
    # Step 1 of the extraction (translate + split into actions); off = one LLM call less,
    # but then Hungarian input does worse than English (docs/experiments.md, F5)
    extraction_decompose: bool = True

    # Backend log (app.logging_config): DEBUG also logs the action sentences derived
    # from the incident text; the text itself is never logged
    log_level: str = "INFO"
    log_dir: Path = Path("logs")

    @property
    def attack_stix_url(self) -> str:
        return (
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/"
            f"enterprise-attack/enterprise-attack-{self.attack_version}.json"
        )

    @property
    def attack_bundle_path(self) -> Path:
        return self.data_dir / f"enterprise-attack-{self.attack_version}.json"

    @property
    def attack_flow_dir(self) -> Path:
        return self.data_dir / "attack-flow"


settings = Settings()
