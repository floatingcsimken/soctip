"""Grid search over the ranking parameters (k, beta, parent_weight).

Parameters are selected on tuning seeds; the best configuration is then
re-evaluated on separate held-out seeds, so the reported score is not the
one the selection was overfitted to.

Usage: python -m evaluation.sweep [--mode random|early]
"""

from __future__ import annotations

import argparse
import csv
import itertools
import statistics
from collections.abc import Sequence

from app.analysis.patterns import PatternStore, load_pattern_store
from app.analysis.ranking import RankingConfig
from app.db import get_driver
from evaluation.evaluate import METHODS, RESULTS_DIR, evaluate

K_VALUES = (5, 10, 20, 40)
BETA_VALUES = (0.0, 0.25, 1.0, 4.0)
PARENT_WEIGHTS = (0.0, 0.5, 1.0)
TUNING_SEEDS = (0, 1, 2)
HELDOUT_SEEDS = (100, 101, 102)


def _mean_over_seeds(
    store: PatternStore, config: RankingConfig, seeds: Sequence[int], args: argparse.Namespace
) -> dict[str, float]:
    runs = [
        evaluate(store, config, 1.0, args.ratio, args.mode, seed, args.min_techniques)
        for seed in seeds
    ]
    return {name: statistics.fmean(run[name] for run in runs) for name in runs[0]}


def _summary(metrics: dict[str, float]) -> str:
    return (
        f"R@10={metrics['recall@10']:.3f}  P@10={metrics['precision@10']:.3f}"
        f"  MRR={metrics['mrr']:.3f}  nP@10={metrics['novel_precision@10']:.3f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("random", "early"), default="random")
    parser.add_argument("--ratio", type=float, default=0.3)
    parser.add_argument("--min-techniques", type=int, default=10)
    args = parser.parse_args()

    with get_driver() as driver:
        store = load_pattern_store(driver)

    rows = []
    grid = list(itertools.product(K_VALUES, BETA_VALUES, PARENT_WEIGHTS))
    for index, (k, beta, parent_weight) in enumerate(grid, start=1):
        config = RankingConfig(model="knn", k=k, beta=beta, parent_weight=parent_weight)
        metrics = _mean_over_seeds(store, config, TUNING_SEEDS, args)
        rows.append({"k": k, "beta": beta, "parent_weight": parent_weight, **metrics})
        print(f"[{index:2}/{len(grid)}] k={k:<3} beta={beta:<5} parent={parent_weight:<4} {_summary(metrics)}")

    RESULTS_DIR.mkdir(exist_ok=True)
    output = RESULTS_DIR / f"sweep_{args.mode}.csv"
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows({key: round(value, 4) for key, value in row.items()} for row in rows)

    rows.sort(key=lambda row: -row["recall@10"])
    print("\nTop 5 on tuning seeds:")
    for row in rows[:5]:
        print(f"  k={row['k']:<3} beta={row['beta']:<5} parent={row['parent_weight']:<4} {_summary(row)}")

    best = rows[0]
    best_config = RankingConfig(
        model="knn", k=best["k"], beta=best["beta"], parent_weight=best["parent_weight"]
    )
    print(f"\nHeld-out seeds {HELDOUT_SEEDS}:")
    for label, config in (
        ("popularity", METHODS["popularity"]),
        ("default", METHODS["idf_cosine_knn"]),
        ("best", best_config),
    ):
        print(f"  {label:10} {_summary(_mean_over_seeds(store, config, HELDOUT_SEEDS, args))}")
    print(f"Results written to {output}")


if __name__ == "__main__":
    main()
