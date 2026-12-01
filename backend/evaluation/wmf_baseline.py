"""TIE's method on this system's data (experiment 13).

The Technique Inference Engine (Turner et al. 2025) recommends techniques with an
implicit-feedback weighted matrix factorization (WMF, Hu, Koren and Volinsky 2008).
TIE's own model is trained on thousands of CTI reports that also describe the tested
incidents, so it cannot be compared without leakage; instead the same method is
trained on the pattern store (patterns x techniques, software-enriched weights) and
evaluated in flow mode exactly like the system (evaluation.evaluate).

Confidence of an observed cell: 1 + alpha * weight; unobserved cells: preference 0,
confidence 1. A new incident is folded in: its factor vector is solved against the
fixed technique factors, and techniques are ranked by the dot product.

Pure Python (the project has no numpy); a model trains in seconds.

Usage: python -m evaluation.wmf_baseline
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence

from app.analysis.flows import Flow, load_flows
from app.analysis.patterns import PatternStore, load_pattern_store
from app.db import get_driver
from evaluation.evaluate import (
    METHODS,
    flow_cases,
    nested_selection,
    paired_bootstrap,
    precision_at_k,
    reciprocal_rank,
    split_flow,
)
from evaluation.flow_leakage import leaked_patterns
from evaluation.results_io import RESULTS_DIR, write_csv

SOFTWARE_WEIGHT = 0.25  # as in the system's profiles
ITERATIONS = 10
CONFIGS = {  # name -> (factors, alpha, lambda)
    "wmf_k2_a10": (2, 10.0, 1.0),
    "wmf_k4_a3": (4, 3.0, 1.0),
    "wmf_k4_a10": (4, 10.0, 1.0),
    "wmf_k8_a3": (8, 3.0, 1.0),
    "wmf_k8_a10": (8, 10.0, 1.0),
    "wmf_k8_a40": (8, 40.0, 1.0),
    "wmf_k16_a10": (16, 10.0, 1.0),
    "wmf_k16_a40": (16, 40.0, 1.0),
}

Vector = list[float]


def _solve(a: list[list[float]], b: Vector) -> Vector:
    """Solve a symmetric positive definite system by Cholesky decomposition."""
    n = len(b)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = a[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            low[i][j] = s**0.5 if i == j else s / low[j][j]
    y = [0.0] * n
    for i in range(n):
        y[i] = (b[i] - sum(low[i][k] * y[k] for k in range(i))) / low[i][i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (y[i] - sum(low[k][i] * x[k] for k in range(i + 1, n))) / low[i][i]
    return x


def _gram(vectors: Sequence[Vector], k: int) -> list[list[float]]:
    g = [[0.0] * k for _ in range(k)]
    for v in vectors:
        for i in range(k):
            vi = v[i]
            if vi:
                row = g[i]
                for j in range(k):
                    row[j] += vi * v[j]
    return g


def _update(
    rows: Mapping[str, Mapping[str, float]], fixed: Mapping[str, Vector], k: int, alpha: float, lam: float
) -> dict[str, Vector]:
    """One ALS half-step: every row's vector given the other side's fixed vectors."""
    base = _gram(list(fixed.values()), k)
    out = {}
    for key, cells in rows.items():
        a = [row[:] for row in base]
        b = [0.0] * k
        for other, weight in cells.items():
            y = fixed[other]
            extra = alpha * weight
            for i in range(k):
                yi = y[i]
                b[i] += (1 + extra) * yi
                if yi:
                    row = a[i]
                    for j in range(k):
                        row[j] += extra * yi * y[j]
        for i in range(k):
            a[i][i] += lam
        out[key] = _solve(a, b)
    return out


class WMF:
    def __init__(self, store: PatternStore, k: int, alpha: float, lam: float, seed: int = 0) -> None:
        self.k, self.alpha, self.lam = k, alpha, lam
        self.store = store
        users = {p.id: p.profile(SOFTWARE_WEIGHT) for p in store.patterns}
        items: dict[str, dict[str, float]] = {t: {} for t in store.techniques}
        for pid, profile in users.items():
            for t, w in profile.items():
                if t in items:
                    items[t][pid] = w
        rng = random.Random(seed)
        self.item_vectors = {t: [rng.gauss(0, 0.1) for _ in range(k)] for t in items}
        for _ in range(ITERATIONS):
            user_vectors = _update(users, self.item_vectors, k, alpha, lam)
            self.item_vectors = _update(items, user_vectors, k, alpha, lam)

    def rank(self, observed: set[str]) -> list[str]:
        query = _update({"q": {t: 1.0 for t in observed}}, self.item_vectors, self.k, self.alpha, self.lam)["q"]
        excluded = observed | {self.store.techniques[t].parent for t in observed}
        scores = {
            t: sum(a * b for a, b in zip(query, v)) for t, v in self.item_vectors.items() if t not in excluded
        }
        return sorted(scores, key=lambda t: (-scores[t], t))


def wmf_cases(store: PatternStore, flows: Sequence[Flow], params: tuple[int, float, float]) -> dict[str, list[float]]:
    models: dict[tuple[str, ...], WMF] = {}  # one model per distinct set of removed patterns
    values: dict[str, list[float]] = {"precision@10": [], "mrr": []}
    for flow in flows:
        observed, hidden = split_flow(flow, store, 0.3)
        if not hidden:
            continue
        leaks = tuple(sorted(leaked_patterns(flow.id)))
        if leaks not in models:
            models[leaks] = WMF(store.without(*leaks), *params)
        ranked = models[leaks].rank(observed)
        values["precision@10"].append(precision_at_k(ranked, hidden, 10))
        values["mrr"].append(reciprocal_rank(ranked, hidden))
    return values


def main() -> None:
    with get_driver() as driver:
        store = load_pattern_store(driver)
        flows = load_flows(driver)
    def system(method: str) -> dict[str, list[float]]:
        return flow_cases(store, flows, METHODS[method], 1.0, 0.3, 100)

    baseline = system("popularity")
    per_method = {name: wmf_cases(store, flows, params) for name, params in CONFIGS.items()}
    nested = {}
    for metric in ("precision@10", "mrr"):
        nested[metric], chosen = nested_selection({m: v[metric] for m, v in per_method.items()})
        print(f"WMF nested choice by {metric}: {chosen}")
    per_method["wmf_nested"] = nested
    for method in ("hybrid", "hybrid_sequence_0.5"):
        per_method[method] = system(method)

    rng = random.Random(0)
    rows = []
    for name, values in per_method.items():
        row: dict[str, object] = {"method": name}
        for metric in ("precision@10", "mrr"):
            mean, low, high = paired_bootstrap(values[metric], baseline[metric], rng)
            row.update({metric: sum(values[metric]) / len(values[metric]), f"d_{metric}": mean,
                        f"d_{metric}_low": low, f"d_{metric}_high": high})
        rows.append(row)
        print(f"  {name:20} P@10={row['precision@10']:.3f} dP@10={row['d_precision@10']:+.3f} "
              f"[{row['d_precision@10_low']:+.3f}, {row['d_precision@10_high']:+.3f}]  MRR={row['mrr']:.3f} "
              f"dMRR={row['d_mrr']:+.3f} [{row['d_mrr_low']:+.3f}, {row['d_mrr_high']:+.3f}]")
    for other in ("hybrid", "hybrid_sequence_0.5"):
        for metric in ("precision@10", "mrr"):
            mean, low, high = paired_bootstrap(per_method[other][metric], per_method["wmf_nested"][metric], rng)
            print(f"{other} - wmf_nested, {metric}: {mean:+.3f} [{low:+.3f}, {high:+.3f}]")
            rows.append({"method": f"{other}_minus_wmf_nested", f"d_{metric}": mean,
                         f"d_{metric}_low": low, f"d_{metric}_high": high})
    write_csv(RESULTS_DIR / "wmf_flow.csv", rows)


if __name__ == "__main__":
    main()
