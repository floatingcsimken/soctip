"""Semantic search over ATT&CK technique descriptions (retrieval step, ADR 0005)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping
from pathlib import Path

from neo4j import Driver

from app.llm import EmbeddingClient

# nomic-embed-text expects task prefixes for asymmetric search
DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "
MAX_DESCRIPTION_CHARS = 600

TEXTS_QUERY = "MATCH (t:Technique) RETURN t.id AS id, t.description AS description"


def clean_description(text: str) -> str:
    """Drop ATT&CK markup: (Citation: ...) references and [label](url) links."""
    text = re.sub(r"\(Citation:[^)]*\)", "", text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def load_technique_descriptions(driver: Driver) -> dict[str, str]:
    rows, _, _ = driver.execute_query(TEXTS_QUERY)
    return {row["id"]: clean_description(row["description"]) for row in rows}


def technique_text(name: str, description: str) -> str:
    """Text embedded per technique: name and the start of the cleaned description."""
    return f"{name}. {description[:MAX_DESCRIPTION_CHARS]}"


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


class TechniqueIndex:
    def __init__(self, vectors: Mapping[str, list[float]], client: EmbeddingClient) -> None:
        self._vectors = {t: _normalize(v) for t, v in vectors.items()}
        self._client = client

    @classmethod
    def build(
        cls,
        texts: Mapping[str, str],
        client: EmbeddingClient,
        cache_path: Path | None = None,
        model: str = "",
    ) -> TechniqueIndex:
        """Embed technique texts, reusing cached vectors whose text did not change."""
        cached: dict = {}
        if cache_path and cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if data.get("model") == model:
                cached = data.get("items", {})

        items = {
            t: cached[t]
            for t, text in texts.items()
            if t in cached and cached[t]["hash"] == _digest(DOCUMENT_PREFIX + text)
        }
        missing = [t for t in texts if t not in items]
        if missing:
            documents = [DOCUMENT_PREFIX + texts[t] for t in missing]
            for t, document, vector in zip(missing, documents, client.embed(documents), strict=True):
                items[t] = {"hash": _digest(document), "vector": vector}
            if cache_path:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps({"model": model, "items": items}), encoding="utf-8")
        return cls({t: item["vector"] for t, item in items.items()}, client)

    def search(self, query: str, k: int = 15) -> list[tuple[str, float]]:
        """The k techniques most similar to the query, with cosine similarity."""
        query_vector = _normalize(self._client.embed([QUERY_PREFIX + query])[0])
        scores = [
            (t, sum(a * b for a, b in zip(query_vector, vector))) for t, vector in self._vectors.items()
        ]
        scores.sort(key=lambda item: (-item[1], item[0]))
        return scores[:k]
