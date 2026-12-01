"""Leakage check of the search index (consultant's remark on KK3).

The index holds ATT&CK procedure examples. Examples of the tested incident's own actor
are already excluded (evaluation.flow_leakage), but an example of another actor or a
software may cite the same report that the Attack Flow was built from. This script

1. compares the source URLs of every Attack Flow (flow-level external references) with
   the URLs cited by the procedure examples in the index;
2. reruns the retrieval stage (no LLM) with the overlapping examples also excluded,
   for the English, Hungarian and imprecise Hungarian sets.

Usage: python -m evaluation.retrieval_leakage
"""

from __future__ import annotations

import json
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from app.analysis.patterns import load_pattern_store
from app.config import settings
from app.db import get_driver
from app.extraction.index import (
    MAX_DESCRIPTION_CHARS,
    MIN_EXAMPLE_CHARS,
    _normalize,
    clean_description,
    document_id,
    technique_of,
)
from app.ingest.attack_flow_import import bundle_resolver, properties_of, slug
from app.ingest.attack_import import attack_id_of, load_attack_bundle
from app.service import build_extractor
from evaluation.extraction_eval import (
    HUNGARIAN_CASES,
    LabelledText,
    load_cases,
    load_hungarian_cases,
    retrieval_metrics,
)
from evaluation.flow_leakage import leaked_patterns
from evaluation.results_io import RESULTS_DIR, write_csv


def normalize_url(url: str) -> str:
    url = url.strip().lower()
    url = re.sub(r"^https?://", "", url)
    url = re.sub(r"^www\.", "", url)
    url = re.split(r"[?#]", url)[0]
    return url.rstrip("/")


def flow_urls(corpus_dir: Path) -> dict[str, set[str]]:
    """Source report URLs of every flow (the flow object's external references)."""
    out: dict[str, set[str]] = {}
    for path in sorted(corpus_dir.glob("*.afb")):
        urls: set[str] = set()
        for obj in json.loads(path.read_text(encoding="utf-8"))["objects"]:
            if obj["id"] != "flow":
                continue
            for _, ref in properties_of(obj).get("external_references") or []:
                url = dict(ref).get("url")
                if url:
                    urls.add(normalize_url(url))
        out[slug(path.stem)] = urls
    return out


def example_urls(bundle: dict[str, Any], per_technique: int) -> dict[str, set[str]]:
    """Cited URLs of the procedure examples in the index (same selection as
    app.extraction.index.procedure_examples)."""
    kinds = {"intrusion-set": 0, "campaign": 0, "malware": 1, "tool": 1, "attack-pattern": 2}
    ids: dict[str, tuple[str, int]] = {}
    for obj in bundle["objects"]:
        if obj["type"] in kinds and not obj.get("revoked") and not obj.get("x_mitre_deprecated"):
            attack_id = attack_id_of(obj)
            if attack_id:
                ids[obj["id"]] = (attack_id, kinds[obj["type"]])
    examples: dict[str, list[tuple[int, str, str, frozenset[str]]]] = defaultdict(list)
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
            urls = frozenset(
                normalize_url(r["url"]) for r in obj.get("external_references", []) if r.get("url")
            )
            examples[target[0]].append((source[1], source[0], text[:MAX_DESCRIPTION_CHARS], urls))
    selected: dict[str, set[str]] = defaultdict(set)
    for technique, items in examples.items():
        for _, source, _, urls in sorted(items, key=lambda i: i[:3])[:per_technique]:
            selected[document_id(technique, source)] |= urls
    return selected


def main() -> None:
    bundle = load_attack_bundle()
    flows = flow_urls(settings.attack_flow_dir)
    examples = example_urls(bundle, settings.procedure_examples_per_technique)
    overlapping = {
        flow: {doc for doc, urls in examples.items() if urls & flow_set}
        for flow, flow_set in flows.items()
    }
    with_urls = sum(1 for urls in flows.values() if urls)
    hit_flows = sum(1 for docs in overlapping.values() if docs)
    print(f"flows: {len(flows)}, with source URLs: {with_urls}, "
          f"with an overlapping procedure example: {hit_flows}")
    for flow, docs in sorted(overlapping.items()):
        if docs:
            print(f"  {flow}: {len(docs)} examples, e.g. {sorted(docs)[:4]}")

    with get_driver() as driver:
        extractor = build_extractor(driver, load_pattern_store(driver))
    if extractor is None:
        raise SystemExit("Ollama is not reachable")
    index = extractor.index

    def search(case: LabelledText, extra: bool) -> list[tuple[str, float]]:
        actors = set(leaked_patterns(case.flow))
        skip = overlapping.get(case.flow, set()) if extra else set()
        query = _normalize(index._client.embed([index._query_prefix + case.text])[0])
        best: dict[str, float] = {}
        for doc, vector in index._vectors.items():
            technique, _, source = doc.partition("#")
            if (source and source in actors) or doc in skip:
                continue
            score = sum(a * b for a, b in zip(query, vector))
            if score > best.get(technique, -2.0):
                best[technique] = score
        return sorted(best.items(), key=lambda item: (-item[1], item[0]))[:15]

    resolve = bundle_resolver(bundle)
    sets = {
        "en": load_cases(settings.attack_flow_dir, resolve),
        "hu": load_hungarian_cases(HUNGARIAN_CASES, vague=False)[0],
        "hu-vague": load_hungarian_cases(HUNGARIAN_CASES, vague=True)[0],
    }
    rows = []
    for name, cases in sets.items():
        # Cases whose own true technique has an example citing the case's source report
        affected = [
            c for c in cases
            if any(technique_of(doc) == c.technique_id for doc in overlapping.get(c.flow, set()))
        ]
        for extra in (False, True):
            metrics = retrieval_metrics(cases, lambda c: search(c, extra))
            row = {"set": name, "url_exclusion": extra, "affected_cases": len(affected), **metrics}
            rows.append(row)
            print(row)
        if affected:
            for extra in (False, True):
                metrics = retrieval_metrics(affected, lambda c: search(c, extra))
                row = {"set": f"{name}_affected", "url_exclusion": extra,
                       "affected_cases": len(affected), **metrics}
                rows.append(row)
                print(row)
    write_csv(RESULTS_DIR / "retrieval_leakage.csv", rows)
    print("share of examples with a cited URL:",
          f"{statistics.fmean(bool(u) for u in examples.values()):.2f}")


if __name__ == "__main__":
    main()
