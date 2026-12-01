"""Checks of the sequence model and of the ranking's outputs on real incidents (experiment 12).

All checks run in flow mode with the same leakage handling as evaluation.evaluate:

- markov:      "b comes some time after a" (the system) vs. a first-order Markov chain
               "b comes directly after a" (edges of the flow graph), same back-off.
- calibration: are the P(t) values probabilities? Reliability table over all candidates.
- phase:       is the next / missed split right? The middle of each incident is observed,
               the techniques before it are truly missed, the ones after it truly next.
- stats:       incidents with fewer than 10 hidden techniques; techniques never seen in
               Attack Flow.

Usage: python -m evaluation.sequence_checks markov|calibration|phase|stats
"""

from __future__ import annotations

import argparse
import math
import random
from collections.abc import Callable, Iterable, Mapping, Sequence

from app.analysis.flows import Flow, load_flows
from app.analysis.patterns import PatternStore, TechniqueInfo, load_pattern_store
from app.analysis.ranking import Ranker, RankingConfig
from app.analysis.sequence import SequenceModel, _Level
from app.db import get_driver
from evaluation.evaluate import (
    METHODS,
    nested_selection,
    paired_bootstrap,
    precision_at_k,
    reciprocal_rank,
    split_flow,
)
from evaluation.flow_leakage import leaked_patterns, related_flows
from evaluation.results_io import RESULTS_DIR, write_csv

RATIO = 0.3
SequenceFactory = Callable[[Sequence[Flow], Mapping[str, TechniqueInfo]], SequenceModel]


class _DirectLevel(_Level):
    """Counts only direct successors (edges of the flow graph), as a Markov chain does."""

    def count(self, flows: Iterable[Flow]) -> None:
        for flow in flows:
            successors: dict = {}
            for a, b in flow.transitions:
                for key in self.keys_of(a):
                    later = successors.setdefault(key, set())
                    later.update(k for k in self.keys_of(b) if k != key)
            for key, later in successors.items():
                if later:
                    self.occurrences[key] += 1
                    self.after[key].update(later)


def markov_model(flows: Sequence[Flow], techniques: Mapping[str, TechniqueInfo]) -> SequenceModel:
    """The system's SequenceModel with the 'some time later' counting replaced by direct steps."""
    model = SequenceModel(flows, techniques)
    for i, level in enumerate(model._levels):
        direct = _DirectLevel(level.keys_of)
        direct.count(flows)
        direct.members = level.members
        model._levels[i] = direct
    return model


def after_model(flows: Sequence[Flow], techniques: Mapping[str, TechniqueInfo]) -> SequenceModel:
    return SequenceModel(flows, techniques)


def _rankers(
    store: PatternStore,
    flows: Sequence[Flow],
    config: RankingConfig,
    factory: SequenceFactory | None,
):
    """(flow, ranker) per tested flow, with the leakage handling of evaluation.evaluate."""
    for flow in flows:
        related = related_flows(flow.id)
        training = [f for f in flows if f.id not in related]
        sequence = factory(training, store.techniques) if factory and config.sequence_weight > 0 else None
        yield flow, Ranker(store.without(*leaked_patterns(flow.id)), config, sequence)


def _flow_metrics(store, flows, config, factory) -> dict[str, list[float]]:
    values: dict[str, list[float]] = {"precision@10": [], "mrr": [], "recall@10": []}
    for flow, ranker in _rankers(store, flows, config, factory):
        observed, hidden = split_flow(flow, store, RATIO)
        if not hidden:
            continue
        ranked = [c.technique_id for c in ranker.rank({t: 1.0 for t in observed}).candidates]
        values["precision@10"].append(precision_at_k(ranked, hidden, 10))
        values["mrr"].append(reciprocal_rank(ranked, hidden))
        values["recall@10"].append(len(set(ranked[:10]) & hidden) / len(hidden))
    return values


def check_markov(store: PatternStore, flows: Sequence[Flow]) -> None:
    baseline = _flow_metrics(store, flows, METHODS["popularity"], None)
    variants = {
        f"{name}_{gamma}": (RankingConfig(model="hybrid", sequence_weight=gamma), factory)
        for name, factory in (("after", after_model), ("markov", markov_model))
        for gamma in (0.25, 0.5, 0.75, 0.9, 1.0)
    }
    per_variant = {name: _flow_metrics(store, flows, *spec) for name, spec in variants.items()}
    # gamma chosen on the other flows only, for both counting rules (as in experiment 8)
    for name in ("after", "markov"):
        candidates = {v: per_variant[v] for v in per_variant if v.startswith(name)}
        nested = {}
        for metric in ("precision@10", "mrr"):
            nested[metric], chosen = nested_selection({v: c[metric] for v, c in candidates.items()})
            print(f"{name}: nested choice of gamma by {metric}: {chosen}")
        per_variant[f"{name}_nested"] = nested

    rng = random.Random(0)
    rows = []
    for name, values in per_variant.items():
        row: dict[str, object] = {"method": name}
        for metric in ("precision@10", "mrr"):
            mean, low, high = paired_bootstrap(values[metric], baseline[metric], rng)
            row.update(
                {
                    metric: sum(values[metric]) / len(values[metric]),
                    f"d_{metric}": mean,
                    f"d_{metric}_low": low,
                    f"d_{metric}_high": high,
                }
            )
        rows.append(row)
        print(
            f"  {name:16} P@10={row['precision@10']:.3f} dP@10={row['d_precision@10']:+.3f} "
            f"[{row['d_precision@10_low']:+.3f}, {row['d_precision@10_high']:+.3f}]  "
            f"MRR={row['mrr']:.3f} dMRR={row['d_mrr']:+.3f} [{row['d_mrr_low']:+.3f}, {row['d_mrr_high']:+.3f}]"
        )
    # Direct comparison of the two counting rules at the system's gamma
    for gamma in ("0.5", "1.0"):
        for metric in ("precision@10", "mrr"):
            mean, low, high = paired_bootstrap(
                per_variant[f"after_{gamma}"][metric], per_variant[f"markov_{gamma}"][metric], rng
            )
            print(f"after - markov, gamma={gamma}, {metric}: {mean:+.3f} [{low:+.3f}, {high:+.3f}]")
            rows.append(
                {"method": f"after_minus_markov_{gamma}", f"d_{metric}": mean,
                 f"d_{metric}_low": low, f"d_{metric}_high": high}
            )
    write_csv(RESULTS_DIR / "sequence_markov.csv", rows)


BINS = (0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0001)


def check_calibration(store: PatternStore, flows: Sequence[Flow]) -> None:
    rows = []
    for name in ("hybrid", "hybrid_sequence_0.5"):
        config = METHODS[name]
        pairs: list[tuple[float, int]] = []
        top10: list[tuple[float, int]] = []
        for flow, ranker in _rankers(store, flows, config, after_model):
            observed, hidden = split_flow(flow, store, RATIO)
            if not hidden:
                continue
            candidates = ranker.rank({t: 1.0 for t in observed}).candidates
            pairs += [(c.probability, int(c.technique_id in hidden)) for c in candidates]
            top10 += [(c.probability, int(c.technique_id in hidden)) for c in candidates[:10]]
        ece = 0.0
        for low, high in zip(BINS, BINS[1:]):
            inside = [(p, y) for p, y in pairs if low <= p < high]
            if not inside:
                continue
            mean_p = sum(p for p, _ in inside) / len(inside)
            rate = sum(y for _, y in inside) / len(inside)
            ece += len(inside) / len(pairs) * abs(mean_p - rate)
            rows.append(
                {"method": name, "bin": f"[{low:.2f}, {min(high, 1):.2f})", "count": len(inside),
                 "mean_probability": mean_p, "hit_rate": rate}
            )
            print(f"{name:20} [{low:.2f}, {min(high, 1):.2f})  n={len(inside):6}  "
                  f"mean P={mean_p:.3f}  hit rate={rate:.3f}")
        mean_top = sum(p for p, _ in top10) / len(top10)
        rate_top = sum(y for _, y in top10) / len(top10)
        print(f"{name:20} ECE={ece:.3f}  top-10: mean P={mean_top:.3f}, hit rate (P@10)={rate_top:.3f}")
        rows.append({"method": name, "bin": "ECE", "mean_probability": ece})
        rows.append({"method": name, "bin": "top10", "count": len(top10),
                     "mean_probability": mean_top, "hit_rate": rate_top})
    write_csv(RESULTS_DIR / "calibration_flow.csv", rows)


def split_middle(flow: Flow, store: PatternStore, ratio: float) -> tuple[set[str], set[str], set[str]]:
    """Observe the middle of an incident: (observed, truly earlier, truly later).

    A technique on both sides of the window is ambiguous and left out.
    """
    n = len(flow.steps)
    count = max(1, math.ceil(n * ratio))
    start = (n - count) // 2
    observed = set(flow.steps[start:start + count])
    parents = {store.techniques[t].parent for t in observed}
    before = set(flow.steps[:start]) - observed - parents
    after = set(flow.steps[start + count:]) - observed - parents
    return observed, before - after, after - before


def check_phase(store: PatternStore, flows: Sequence[Flow]) -> None:
    config = METHODS["hybrid_sequence_0.5"]
    rows = []
    for scope in ("all", "top10"):
        counts = {("next", "next"): 0, ("next", "missed"): 0, ("missed", "next"): 0, ("missed", "missed"): 0}
        for flow, ranker in _rankers(store, flows, config, after_model):
            observed, before, after = split_middle(flow, store, RATIO)
            candidates = ranker.rank({t: 1.0 for t in observed}).candidates
            if scope == "top10":
                candidates = candidates[:10]
            for c in candidates:
                truth = "missed" if c.technique_id in before else "next" if c.technique_id in after else None
                if truth:
                    counts[(c.phase, truth)] += 1
        total = sum(counts.values())
        correct = counts[("next", "next")] + counts[("missed", "missed")]
        truly_next = counts[("next", "next")] + counts[("missed", "next")]
        labelled_next = counts[("next", "next")] + counts[("next", "missed")]
        labelled_missed = counts[("missed", "missed")] + counts[("missed", "next")]
        row = {
            "scope": scope,
            "techniques": total,
            "accuracy": correct / total,
            "majority_baseline": max(truly_next, total - truly_next) / total,
            "next_precision": counts[("next", "next")] / labelled_next if labelled_next else 0.0,
            "missed_precision": counts[("missed", "missed")] / labelled_missed if labelled_missed else 0.0,
            "truly_next_share": truly_next / total,
            **{f"pred_{p}_true_{t}": n for (p, t), n in counts.items()},
        }
        rows.append(row)
        print(row)
    write_csv(RESULTS_DIR / "phase_flow.csv", rows)


def check_stats(store: PatternStore, flows: Sequence[Flow]) -> None:
    small = []
    for flow in flows:
        _, hidden = split_flow(flow, store, RATIO)
        if len(hidden) < 10:
            small.append((flow.id, len(flow.steps), len(hidden)))
    print(f"{len(small)} of {len(flows)} flows have fewer than 10 hidden techniques:")
    for row in small:
        print("  ", row)
    seen = {t for flow in flows for t in flow.steps}
    families = {store.techniques[t].parent or t for t in seen if t in store.techniques}
    unseen = [t for t in store.techniques if t not in seen]
    unseen_family = [t for t in unseen if (store.techniques[t].parent or t) not in families]
    print(f"techniques: {len(store.techniques)}, seen in Attack Flow: {len(seen & set(store.techniques))}, "
          f"unseen: {len(unseen)} ({len(unseen) / len(store.techniques):.0%}), "
          f"unseen with unseen family too: {len(unseen_family)}")


CHECKS = {
    "markov": check_markov,
    "calibration": check_calibration,
    "phase": check_phase,
    "stats": check_stats,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=CHECKS)
    args = parser.parse_args()
    with get_driver() as driver:
        store = load_pattern_store(driver)
        flows = load_flows(driver)
    CHECKS[args.check](store, flows)


if __name__ == "__main__":
    main()
