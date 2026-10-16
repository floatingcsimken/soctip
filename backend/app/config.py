from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # .env is looked up both in backend/ and in the repository root
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "socpassword"

    attack_stix_url: str = (
        "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/"
        "master/enterprise-attack/enterprise-attack.json"
    )
    # MITRE CTID Attack Flow corpus, pinned to a commit for reproducible results
    attack_flow_contents_api: str = (
        "https://api.github.com/repos/center-for-threat-informed-defense/attack-flow/contents/corpus"
    )
    attack_flow_ref: str = "5c8bf4ca9ff64ef9b55c38a2505db318750cbcda"
    data_dir: Path = Path("data/raw")


settings = Settings()
