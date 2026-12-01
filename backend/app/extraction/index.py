"""Semantic search over ATT&CK technique descriptions (retrieval step, ADR 0005)."""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import math
import re
import time
from collections.abc import Callable, Collection, Mapping
from pathlib import Path
from typing import Any

from neo4j import Driver

from app.ingest.attack_import import attack_id_of
from app.llm import EmbeddingClient

log = logging.getLogger(__name__)

# Asymmetric search: some embedding models expect a task prefix or instruction
# (document prefix, query prefix); models not listed get none.
PREFIXES: dict[str, tuple[str, str]] = {
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "qwen3-embedding": (
        "",
        "Instruct: Given a description of attacker activity, retrieve the matching "
        "MITRE ATT&CK technique description\nQuery: ",
    ),
}
MAX_DESCRIPTION_CHARS = 600
MIN_EXAMPLE_CHARS = 40
SOURCE_SEPARATOR = "#"
BUILD_CHUNK = 256  # documents embedded between two cache saves
EMBED_BATCH = 32  # documents per embedding call: the progress is reported after each

TEXTS_QUERY = "MATCH (t:Technique) RETURN t.id AS id, t.description AS description"


def clean_description(text: str) -> str:
    """Drop ATT&CK markup: (Citation: ...) references and [label](url) links."""
    text = re.sub(r"\(Citation:[^)]*\)", "", text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def display_description(text: str) -> str:
    """The ATT&CK text for reading: markup dropped as above, paragraphs kept."""
    paragraphs = (clean_description(p) for p in re.split(r"\n\s*\n", text or ""))
    return "\n\n".join(p for p in paragraphs if p)


def load_technique_descriptions(driver: Driver, display: bool = False) -> dict[str, str]:
    """Cleaned descriptions: one line each for the search, with paragraphs to display."""
    clean = display_description if display else clean_description
    rows, _, _ = driver.execute_query(TEXTS_QUERY)
    return {row["id"]: clean(row["description"]) for row in rows}


def technique_text(name: str, description: str) -> str:
    """Text embedded per technique: name and the start of the cleaned description."""
    return f"{name}. {description[:MAX_DESCRIPTION_CHARS]}"


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def prefixes_for(model: str) -> tuple[str, str]:
    """(document prefix, query prefix) for an Ollama model name such as "bge-m3:latest"."""
    return PREFIXES.get(model.split(":")[0], ("", ""))


def cache_file(directory: Path, model: str) -> Path:
    return directory / f"embeddings-{re.sub(r'[^A-Za-z0-9.]+', '-', model)}.json"


def bundle_file(directory: Path, model: str) -> Path:
    """The precomputed index shipped in the repository (gzip), the seed of a missing cache."""
    return directory / (cache_file(directory, model).name + ".gz")


def _save(path: Path, model: str, items: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"model": model, "items": items}), encoding="utf-8")


def _read_items(path: Path, model: str) -> dict:
    """The cached vectors of a cache or bundle file; empty if it is for another model."""
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    return data.get("items", {}) if data.get("model") == model else {}


def document_id(technique: str, source: str | None = None) -> str:
    """Index document key: "T1059.001" for the description, "T1059.001#G0016" for a
    procedure example of source G0016."""
    return f"{technique}{SOURCE_SEPARATOR}{source}" if source else technique


def _split(doc_id: str) -> tuple[str, str | None]:
    technique, _, source = doc_id.partition(SOURCE_SEPARATOR)
    return technique, source or None


def technique_of(doc_id: str) -> str:
    return _split(doc_id)[0]


class TechniqueIndex:
    """Several documents per technique (description, procedure examples); a technique
    scores as its best-matching document."""

    def __init__(
        self, vectors: Mapping[str, list[float]], client: EmbeddingClient, query_prefix: str = ""
    ) -> None:
        self._vectors = {doc: _normalize(v) for doc, v in vectors.items()}
        self._client = client
        self._query_prefix = query_prefix

    @classmethod
    def build(
        cls,
        texts: Mapping[str, str],
        client: EmbeddingClient,
        cache_path: Path | None = None,
        model: str = "",
        bundle_path: Path | None = None,
        progress: Callable[[int, int], None] | None = None,
    ) -> TechniqueIndex:
        """Embed documents, reusing cached vectors whose text did not change.

        The cache is saved after every chunk, so an interrupted build can resume, and
        it keeps vectors of documents not requested this time (e.g. procedure examples
        when they are switched off). Without a cache, the bundled index (bundle_path)
        seeds it: only documents whose text differs from the bundled one are embedded.
        progress(done, total) is called before the first and after every embedding call.
        """
        document_prefix, query_prefix = prefixes_for(model)
        cached: dict = {}
        if cache_path and cache_path.exists():
            cached = _read_items(cache_path, model)
        seeded = False
        if not cached and bundle_path and bundle_path.exists():
            cached = _read_items(bundle_path, model)
            seeded = bool(cached)
            log.info("Search index: %d vectors from the bundled index %s", len(cached), bundle_path.name)

        items = {
            doc: cached[doc]
            for doc, text in texts.items()
            if doc in cached and cached[doc]["hash"] == _digest(document_prefix + text)
        }
        missing = [doc for doc in texts if doc not in items]
        log.info("Search index: %d documents from the cache, %d to embed", len(items), len(missing))
        if seeded and not missing and cache_path:
            _save(cache_path, model, cached)  # later starts read the plain cache
        started = time.perf_counter()
        if progress:
            progress(0, len(missing))
        for start in range(0, len(missing), BUILD_CHUNK):
            chunk = missing[start : start + BUILD_CHUNK]
            for batch_start in range(0, len(chunk), EMBED_BATCH):
                batch = chunk[batch_start : batch_start + EMBED_BATCH]
                documents = [document_prefix + texts[doc] for doc in batch]
                for doc, document, vector in zip(batch, documents, client.embed(documents), strict=True):
                    items[doc] = cached[doc] = {"hash": _digest(document), "vector": vector}
                if progress:
                    progress(start + batch_start + len(batch), len(missing))
            if cache_path:
                _save(cache_path, model, cached)
            log.info(
                "Search index: embedded %d/%d documents (%.0f s so far)",
                min(start + BUILD_CHUNK, len(missing)),
                len(missing),
                time.perf_counter() - started,
            )
        return cls({doc: item["vector"] for doc, item in items.items()}, client, query_prefix)

    def search(
        self, query: str, k: int = 15, exclude_sources: Collection[str] = ()
    ) -> list[tuple[str, float]]:
        """The k techniques most similar to the query, with cosine similarity.

        exclude_sources skips procedure examples of the given groups/campaigns/software
        (used by the evaluation to avoid leakage from the tested incident).
        """
        query_vector = _normalize(self._client.embed([self._query_prefix + query])[0])
        best: dict[str, float] = {}
        for doc, vector in self._vectors.items():
            technique, source = _split(doc)
            if source and source in exclude_sources:
                continue
            score = sum(a * b for a, b in zip(query_vector, vector))
            if score > best.get(technique, -2.0):
                best[technique] = score
        return sorted(best.items(), key=lambda item: (-item[1], item[0]))[:k]


def procedure_examples(bundle: dict[str, Any], per_technique: int) -> dict[str, str]:
    """Concrete "how X used this technique" texts from ATT&CK relationship descriptions.

    They read like incident reports, unlike the abstract technique descriptions.
    Groups and campaigns (behaviour) come before software; at most per_technique each.
    """
    if per_technique <= 0:
        return {}
    kinds = {"intrusion-set": 0, "campaign": 0, "malware": 1, "tool": 1, "attack-pattern": 2}
    ids: dict[str, tuple[str, int]] = {}
    for obj in bundle["objects"]:
        if obj["type"] in kinds and not obj.get("revoked") and not obj.get("x_mitre_deprecated"):
            attack_id = attack_id_of(obj)
            if attack_id:
                ids[obj["id"]] = (attack_id, kinds[obj["type"]])

    examples: dict[str, list[tuple[int, str, str]]] = {}
    for obj in bundle["objects"]:
        if obj["type"] != "relationship" or obj.get("relationship_type") != "uses":
            continue
        if obj.get("revoked") or obj.get("x_mitre_deprecated"):
            continue
        source, target = ids.get(obj.get("source_ref", "")), ids.get(obj.get("target_ref", ""))
        if not source or not target or source[1] == 2 or target[1] != 2:
            continue
        text = clean_description(obj.get("description", ""))
        if len(text) >= MIN_EXAMPLE_CHARS:
            examples.setdefault(target[0], []).append((source[1], source[0], text[:MAX_DESCRIPTION_CHARS]))

    selected = {}
    for technique, items in examples.items():
        for _, source, text in sorted(items)[:per_technique]:
            selected[document_id(technique, source)] = text
    return selected
