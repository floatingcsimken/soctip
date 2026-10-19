"""Do the recommended critical mitigations cover what the attacker actually did next?

On real incidents (Attack Flow, same split and leakage handling as `evaluate --mode flow`):
the first 30% of the steps are observed, mitigations are recommended from them, and we
measure which share of the techniques that truly followed the top-k mitigations would
have addressed.

    coverage@k = |hidden techniques mitigated by the top-k| / |hidden techniques|

Many techniques have no ATT&CK mitigation at all, so the ceiling (hidden techniques
mitigated by *any* mitigation) is reported too.

Methods (mitigation score = sum of P(t) over the counted candidates it mitigates):
    ranking:                    our ranking, next-phase candidates, top 20 (first version)
    ranking_all_phases:         all candidates: the phase split rests on ATT&CK tactic
                                order, which is not a timeline (experiment 6)
    ranking_full_distribution:  all next-phase candidates: the expected number of blocked
                                steps is a sum over the whole distribution, not the top 20
    ranking_all_phases_full:    both; what the application uses (experiment 10)
    popularity:                 incident-independent popularity ranking, all candidates
    static:                     the mitigations covering the most ATT&CK techniques

Every method is compared with static, and the application's method with popularity
(paired bootstrap over the incidents).

Usage: python -m evaluation.mitigation_eval
"""

from __future__ import annotations

import random
import statistics
from collections.abc import Sequence

from app.analysis.flows import Flow, load_flows
from app.analysis.mitigation import Mitigation, load_mitigations, rank_mitigations
from app.analysis.patterns import PatternStore, load_pattern_store
from app.analysis.ranking import Ranker, RankingConfig, RankingResult
from app.analysis.sequence import SequenceModel
from app.db import get_driver
from evaluation.evaluate import paired_bootstrap, split_flow
from evaluation.flow_leakage import leaked_patterns, related_flows
from evaluation.results_io import RESULTS_DIR, write_csv

KS = (1, 3, 5)
RATIO = 0.3
APP_METHOD = "ranking_all_phases_full"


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
        "ranking": (RankingConfig(), "next", 20),
        "ranking_all_phases": (RankingConfig(), "all", 20),
        "ranking_full_distribution": (RankingConfig(), "next", everything),
        APP_METHOD: (RankingConfig(), "all", everything),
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
        ranked_by_config: dict[RankingConfig, RankingResult] = {}
        for name, (config, phases, top_n) in methods.items():
            if config not in ranked_by_config:
                ranker = Ranker(background, config, sequence)
                ranked_by_config[config] = ranker.rank({t: 1.0 for t in observed})
            result = ranked_by_config[config]
            candidates = result.next_steps if phases == "next" else result.candidates
            ranked = [s.mitigation for s in rank_mitigations(candidates, mitigations, top_n=top_n)]
            for k in KS:
                results[name][f"coverage@{k}"].append(coverage(ranked[:k], hidden))
        for k in KS:
            results["static"][f"coverage@{k}"].append(coverage(static[:k], hidden))
        results["ceiling"]["coverage"].append(len(hidden & any_mitigation) / len(hidden))
    return results


def _compare(
    row: dict, values: dict[str, list[float]], baseline: dict[str, list[float]], prefix: str,
    rng: random.Random,
) -> None:
    for k in KS:
        mean, low, high = paired_bootstrap(values[f"coverage@{k}"], baseline[f"coverage@{k}"], rng)
        row.update({f"{prefix}@{k}": mean, f"{prefix}@{k}_low": low, f"{prefix}@{k}_high": high})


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
        row = {"method": name, **{f"coverage@{k}": statistics.fmean(results[name][f"coverage@{k}"]) for k in KS}}
        if name != "static":
            _compare(row, results[name], results["static"], "delta", rng)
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

    # Is the incident-specific ranking better than popularity here? (experiment 10)
    app_row = next(row for row in rows if row["method"] == APP_METHOD)
    _compare(app_row, results[APP_METHOD], results["popularity"], "vs_popularity", random.Random(0))
    print(f"{APP_METHOD} vs popularity: " + "  ".join(
        f"cov@{k} {app_row[f'vs_popularity@{k}']:+.3f} [{app_row[f'vs_popularity@{k}_low']:+.3f}, "
        f"{app_row[f'vs_popularity@{k}_high']:+.3f}]"
        for k in KS
    ))

    output = RESULTS_DIR / "mitigation_flow.csv"
    write_csv(output, rows)
    print(f"Results written to {output}")


if __name__ == "__main__":
    main()
