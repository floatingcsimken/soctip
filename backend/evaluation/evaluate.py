"""Offline evaluation of the ranking (requirements §5).

Leave-one-out: every pattern with enough techniques is removed from the store,
a part of its techniques is "observed", and we measure how well the ranking
recovers the hidden rest. Repeated with sub-sampled stores to study how the
size of the background data affects quality.

"flow" mode uses real incidents (Attack Flow) instead: the first steps are
observed and the techniques that truly came after them are hidden.

Usage: python -m evaluation.evaluate [--mode random|early|flow] [--fractions 0.1 0.25 0.5 1]
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from app.analysis.flows import Flow, load_flows
from app.analysis.patterns import Pattern, PatternStore, load_pattern_store
from app.analysis.ranking import Ranker, RankingConfig
from app.db import get_driver
from evaluation.flow_leakage import LEAKS, leaked_patterns

KS = (5, 10, 20)
# The most common techniques are "trivial" predictions: guessing them needs no
# knowledge about the incident. novel_* metrics only count the other hits.
TRIVIAL_COUNT = 20

# Every entry names its model explicitly, so changing RankingConfig defaults
# cannot silently change what a baseline measures.
METHODS: dict[str, RankingConfig] = {
    # No neighbours -> pure prior. Both variants are needed: the software-enriched
    # prior is itself stronger, which must not be credited to the similarity model.
    "popularity_no_software": RankingConfig(model="knn", k=0, software_weight=0.0),
    "popularity": RankingConfig(model="knn", k=0),
    "jaccard_knn": RankingConfig(model="knn", method="jaccard", software_weight=0.0),
    "idf_cosine_knn_no_software": RankingConfig(model="knn", software_weight=0.0),
    "idf_cosine_knn": RankingConfig(model="knn"),
    "cooccurrence": RankingConfig(model="cooccurrence"),
    "hybrid": RankingConfig(model="hybrid"),
}
# Kill-chain proximity variants (experiment 6)
METHODS.update(
    {
        f"{model}_proximity_{decay}": RankingConfig(model=model, proximity_decay=decay)
        for model in ("knn", "cooccurrence", "hybrid")
        for decay in (0.1, 0.25, 0.5)
    }
)

RESULTS_DIR = Path(__file__).parent / "results"


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / k


def reciprocal_rank(ranked: Sequence[str], relevant: set[str]) -> float:
    for position, technique in enumerate(ranked, start=1):
        if technique in relevant:
            return 1.0 / position
    return 0.0


def trivial_techniques(prior: Mapping[str, float], count: int = TRIVIAL_COUNT) -> set[str]:
    return {t for t, _ in sorted(prior.items(), key=lambda item: (-item[1], item[0]))[:count]}


def split_observation(
    pattern: Pattern, store: PatternStore, ratio: float, mode: str, rng: random.Random
) -> tuple[set[str], set[str]]:
    """Split a pattern's techniques into (observed, hidden).

    "random": a random subset is observed. "early": the techniques of the earliest
    tactics are observed, so the hidden part is mostly what comes next.
    """
    techniques = sorted(pattern.techniques)
    count = max(1, math.ceil(len(techniques) * ratio))
    if mode == "early":
        rng.shuffle(techniques)  # random tie-break inside a tactic
        techniques.sort(key=lambda t: min(store.techniques[t].tactic_orders, default=99))
        observed = set(techniques[:count])
    else:
        observed = set(rng.sample(techniques, count))
    # The ranker never proposes observed techniques or their parents
    parents = {store.techniques[t].parent for t in observed}
    hidden = pattern.techniques - observed - parents
    return observed, hidden


def subsample(store: PatternStore, fraction: float, rng: random.Random) -> PatternStore:
    if fraction >= 1:
        return store
    count = max(1, round(len(store.patterns) * fraction))
    return replace(store, patterns=tuple(rng.sample(store.patterns, count)))


def evaluate(
    store: PatternStore,
    config: RankingConfig,
    fraction: float,
    ratio: float,
    mode: str,
    seed: int,
    min_techniques: int,
) -> dict[str, float]:
    rng = random.Random(seed)
    background = subsample(store, fraction, rng)
    test_patterns = [p for p in store.patterns if len(p.techniques) >= min_techniques]

    metrics = _new_metrics()
    for pattern in test_patterns:
        observed, hidden = split_observation(pattern, store, ratio, mode, rng)
        if hidden:
            _score_case(metrics, Ranker(background.without(pattern.id), config), observed, hidden)
    return _average(metrics)


def split_flow(flow: Flow, store: PatternStore, ratio: float) -> tuple[set[str], set[str]]:
    """Observe the first steps of a real incident; the techniques after them are hidden."""
    count = max(1, math.ceil(len(flow.steps) * ratio))
    observed = set(flow.steps[:count])
    parents = {store.techniques[t].parent for t in observed}
    hidden = set(flow.steps[count:]) - observed - parents
    return observed, hidden


def evaluate_flows(
    store: PatternStore,
    flows: Sequence[Flow],
    config: RankingConfig,
    fraction: float,
    ratio: float,
    seed: int,
    remove_leaks: bool = True,
) -> dict[str, float]:
    """Leave-one-flow-out on real incidents, in their true execution order.

    Patterns describing the same incident (evaluation/flow_leakage.py) are
    removed from the background store while their flow is tested.
    """
    background = subsample(store, fraction, random.Random(seed))
    metrics = _new_metrics()
    for flow in flows:
        observed, hidden = split_flow(flow, store, ratio)
        if not hidden:
            continue
        leaks = leaked_patterns(flow.id) if remove_leaks else ()
        _score_case(metrics, Ranker(background.without(*leaks), config), observed, hidden)
    return _average(metrics)


def _new_metrics() -> dict[str, list[float]]:
    metrics: dict[str, list[float]] = {"mrr": [], "novel_recall@10": [], "novel_precision@10": []}
    for k in KS:
        metrics[f"recall@{k}"] = []
        metrics[f"max_recall@{k}"] = []  # ceiling: min(k, |hidden|) / |hidden|
        metrics[f"precision@{k}"] = []
    return metrics


def _score_case(
    metrics: dict[str, list[float]], ranker: Ranker, observed: set[str], hidden: set[str]
) -> None:
    ranked = [c.technique_id for c in ranker.rank({t: 1.0 for t in observed}).candidates]
    metrics["mrr"].append(reciprocal_rank(ranked, hidden))
    for k in KS:
        metrics[f"recall@{k}"].append(recall_at_k(ranked, hidden, k))
        metrics[f"max_recall@{k}"].append(min(k, len(hidden)) / len(hidden))
        metrics[f"precision@{k}"].append(precision_at_k(ranked, hidden, k))

    novel = hidden - trivial_techniques(ranker.prior)
    metrics["novel_precision@10"].append(precision_at_k(ranked, novel, 10))
    if novel:
        metrics["novel_recall@10"].append(recall_at_k(ranked, novel, 10))


def _average(metrics: dict[str, list[float]]) -> dict[str, float]:
    return {name: statistics.fmean(values) for name, values in metrics.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("random", "early", "flow"), default="random")
    parser.add_argument(
        "--keep-leaks",
        action="store_true",
        help="flow mode: keep patterns of the same incident in the store (to measure leakage)",
    )
    parser.add_argument("--ratio", type=float, default=0.3, help="observed share of techniques")
    parser.add_argument("--fractions", type=float, nargs="+", default=[0.1, 0.25, 0.5, 1.0])
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument(
        "--first-seed", type=int, default=100, help="held-out seeds; 0-2 were used for tuning"
    )
    parser.add_argument("--tag", default="", help="suffix of the results file, e.g. 'tuning'")
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=list(METHODS))
    parser.add_argument("--min-techniques", type=int, default=10)
    args = parser.parse_args()

    with get_driver() as driver:
        store = load_pattern_store(driver)
        flows = load_flows(driver) if args.mode == "flow" else []
    if flows:
        _check_leak_table(store, flows)

    def run(config: RankingConfig, fraction: float, seed: int) -> dict[str, float]:
        if args.mode == "flow":
            return evaluate_flows(
                store, flows, config, fraction, args.ratio, seed, remove_leaks=not args.keep_leaks
            )
        return evaluate(store, config, fraction, args.ratio, args.mode, seed, args.min_techniques)

    rows = []
    for fraction in args.fractions:
        for method in args.methods:
            config = METHODS[method]
            runs = [
                run(config, fraction, seed)
                for seed in range(args.first_seed, args.first_seed + args.seeds)
            ]
            averaged = {name: statistics.fmean(run[name] for run in runs) for name in runs[0]}
            # Spread across seeds, i.e. how much the result depends on the random split
            spread = {
                f"{name}_std": statistics.stdev(run[name] for run in runs) if len(runs) > 1 else 0.0
                for name in runs[0]
            }
            rows.append(
                {"mode": args.mode, "fraction": fraction, "method": method, **averaged, **spread}
            )
            print(
                f"{args.mode:6} store={fraction:>4.0%}  {method:27}"
                f"  R@10={averaged['recall@10']:.3f} (max {averaged['max_recall@10']:.3f})"
                f"  P@10={averaged['precision@10']:.3f}±{spread['precision@10_std']:.3f}"
                f"  MRR={averaged['mrr']:.3f}±{spread['mrr_std']:.3f}"
                f"  nP@10={averaged['novel_precision@10']:.3f}±{spread['novel_precision@10_std']:.3f}"
            )

    RESULTS_DIR.mkdir(exist_ok=True)
    suffix = f"_{args.tag}" if args.tag else ""
    output = RESULTS_DIR / f"ranking_{args.mode}{suffix}.csv"
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(
            {key: round(value, 4) if isinstance(value, float) else value for key, value in row.items()}
            for row in rows
        )
    print(f"Results written to {output}")


def _check_leak_table(store: PatternStore, flows: Sequence[Flow]) -> None:
    """Fail loudly if the hand-made leak table refers to unknown flows or patterns."""
    flow_ids = {f.id for f in flows}
    pattern_ids = {p.id for p in store.patterns}
    for flow_id, (patterns, _) in LEAKS.items():
        if flow_id not in flow_ids:
            raise ValueError(f"leak table: unknown flow {flow_id}")
        missing = set(patterns) - pattern_ids
        if missing:
            raise ValueError(f"leak table: unknown patterns {missing} for {flow_id}")
    print(f"{len(flows)} flows, leak table covers {len(LEAKS)} of them")


if __name__ == "__main__":
    main()
