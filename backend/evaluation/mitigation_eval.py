"""Do the recommended critical mitigations cover what the attacker actually did next?

On real incidents (Attack Flow, same split and leakage handling as `evaluate --mode flow`):
the first 30% of the steps are observed, mitigations are recommended from them, and we
measure which share of the techniques that truly followed the top-k mitigations would
have addressed.

    coverage@k = |hidden techniques mitigated by the top-k| / |hidden techniques|

Many techniques have no ATT&CK mitigation at all, so the ceiling (hidden techniques
mitigated by *any* mitigation) is reported too.

Methods (mitigation score = sum of P(t) over the counted candidates it mitigates):
    ranking:                    our ranking, next-phase candidates, top 20 (the app so far)
    ranking_all_phases:         all candidates: the phase split rests on ATT&CK tactic
                                order, which is not a timeline (experiment 6)
    ranking_full_distribution:  all next-phase candidates: the expected number of blocked
                                steps is a sum over the whole distribution, not the top 20
    ranking_all_phases_full:    both
    popularity:                 incident-independent popularity ranking, all candidates
    static:                     the mitigations covering the most ATT&CK techniques

Usage: python -m evaluation.mitigation_eval
"""

from __future__ import annotations

import csv
import random
import statistics
from collections.abc import Sequence

from app.analysis.flows import Flow, load_flows
from app.analysis.mitigation import Mitigation, load_mitigations, rank_mitigations
from app.analysis.patterns import PatternStore, load_pattern_store
from app.analysis.ranking import Ranker, RankingConfig
from app.analysis.sequence import SequenceModel
from app.db import get_driver
from evaluation.evaluate import RESULTS_DIR, paired_bootstrap, split_flow
from evaluation.flow_leakage import leaked_patterns, related_flows

KS = (1, 3, 5)
RATIO = 0.3


def coverage(mitigations: Sequence[Mitigation], hidden: set[str]) -> float:
    covered = set().union(*(m.techniques for m in mitigations)) if mitigations else set()
    return len(hidden & covered) / len(hidden) if hidden else 0.0


def static_ranking(mitigations: Sequence[Mitigation]) -> list[Mitigation]:
    return sorted(mitigations, key=lambda m: (-len(m.techniques), m.id))


def evaluate(
    store: PatternStore, flows: Sequence[Flow], mitigations: Sequence[Mitigation]
) -> dict[str, dict[str, list[float]]]:
    """Per-flow values (aligned across methods) for every method and metric."""
    any_mitigation = set().union(*(m.techniques for m in mitigations))
    static = static_ranking(mitigations)
    # (ranking config, which candidates count, how many) per method
    everything = len(store.techniques)
    methods = {
        "ranking": (RankingConfig(), "next", 20),  # the app's first version
        "ranking_all_phases": (RankingConfig(), "all", 20),
        "ranking_full_distribution": (RankingConfig(), "next", everything),
        "ranking_all_phases_full": (RankingConfig(), "all", everything),
        "popularity": (RankingConfig(model="knn", k=0, sequence_weight=0.0), "all", everything),
    }
    results: dict[str, dict[str, list[float]]] = {
        name: {f"coverage@{k}": [] for k in KS} for name in [*methods, "static"]
    }
    results["ceiling"] = {"coverage": []}

    for flow in flows:
        observed, hidden = split_flow(flow, store, RATIO)
        if not hidden:
            continue
        background = store.without(*leaked_patterns(flow.id))
        related = related_flows(flow.id)
        sequence = SequenceModel([f for f in flows if f.id not in related], store.techniques)
        rankers: dict[RankingConfig, object] = {}
        for name, (config, phases, top_n) in methods.items():
            if config not in rankers:
                rankers[config] = Ranker(background, config, sequence).rank({t: 1.0 for t in observed})
            result = rankers[config]
            candidates = result.next_steps if phases == "next" else result.candidates
            ranked = [s.mitigation for s in rank_mitigations(candidates, mitigations, top_n=top_n)]
            for k in KS:
                results[name][f"coverage@{k}"].append(coverage(ranked[:k], hidden))
        for k in KS:
            results["static"][f"coverage@{k}"].append(coverage(static[:k], hidden))
        results["ceiling"]["coverage"].append(len(hidden & any_mitigation) / len(hidden))
    return results


def main() -> None:
    with get_driver() as driver:
        store = load_pattern_store(driver)
        flows = load_flows(driver)
        mitigations = load_mitigations(driver)

    results = evaluate(store, flows, mitigations)
    ceiling = statistics.fmean(results["ceiling"]["coverage"])
    print(f"{len(results['ceiling']['coverage'])} incidents; ceiling (hidden techniques with any "
          f"mitigation): {ceiling:.3f}")
    print("static top-3:", ", ".join(f"{m.id} {m.name}" for m in static_ranking(mitigations)[:3]))

    rng = random.Random(0)
    rows = []
    for name in [n for n in results if n != "ceiling"]:
        row = {"method": name}
        for k in KS:
            values = results[name][f"coverage@{k}"]
            row[f"coverage@{k}"] = statistics.fmean(values)
            if name != "static":
                mean, low, high = paired_bootstrap(values, results["static"][f"coverage@{k}"], rng)
                row.update({f"delta@{k}": mean, f"delta@{k}_low": low, f"delta@{k}_high": high})
        rows.append(row)
        print(
            f"{name:26} "
            + "  ".join(
                f"cov@{k}={row[f'coverage@{k}']:.3f}"
                + (f" (vs static {row[f'delta@{k}']:+.3f} [{row[f'delta@{k}_low']:+.3f}, "
                   f"{row[f'delta@{k}_high']:+.3f}])" if name != "static" else "")
                for k in KS
            )
        )

    RESULTS_DIR.mkdir(exist_ok=True)
    output = RESULTS_DIR / "mitigation_flow.csv"
    fields = sorted({key for row in rows for key in row}, key=lambda f: (f != "method", f))
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(
            {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in rows
        )
    print(f"Results written to {output}")


if __name__ == "__main__":
    main()
