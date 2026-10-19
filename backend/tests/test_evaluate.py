import random

import pytest

from evaluation.evaluate import (
    inferred_platforms,
    nested_selection,
    paired_bootstrap,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    split_flow,
    split_observation,
    subsample,
    trivial_techniques,
)
from evaluation.flow_leakage import LEAKS, UNMATCHED, flows_of_pattern, related_flows
from app.analysis.flows import Flow
from app.analysis.patterns import Pattern


def test_ranking_metrics():
    ranked = ["a", "b", "c", "d"]
    relevant = {"b", "d", "x"}
    assert recall_at_k(ranked, relevant, 2) == pytest.approx(1 / 3)
    assert recall_at_k(ranked, relevant, 4) == pytest.approx(2 / 3)
    assert precision_at_k(ranked, relevant, 2) == pytest.approx(0.5)
    assert reciprocal_rank(ranked, relevant) == pytest.approx(0.5)
    assert reciprocal_rank(ranked, {"x"}) == 0.0


def test_random_split_is_disjoint_and_complete(store):
    pattern = store.patterns[0]
    observed, hidden = split_observation(pattern, store, 0.3, "random", random.Random(0))
    assert observed and hidden
    assert observed.isdisjoint(hidden)
    assert observed | hidden == pattern.techniques


def test_early_split_observes_earliest_tactics(store):
    # G1 = {T1 (tactic 0), T2 (tactic 2), T3 (tactic 3)}
    observed, hidden = split_observation(store.patterns[0], store, 0.3, "early", random.Random(0))
    assert observed == {"T1"}
    assert hidden == {"T2", "T3"}


def test_parent_of_observed_is_not_hidden(store):
    pattern = Pattern("X", "X", "Group", frozenset({"T5", "T5.001"}))
    rng = random.Random(0)
    for _ in range(10):
        observed, hidden = split_observation(pattern, store, 0.5, "random", rng)
        if observed == {"T5.001"}:
            assert hidden == set()


def test_trivial_techniques_are_the_most_common():
    prior = {"a": 0.5, "b": 0.1, "c": 0.5, "d": 0.3}
    assert trivial_techniques(prior, count=2) == {"a", "c"}


def test_flow_split_respects_execution_order(store):
    flow = Flow("f", "F", ("T1", "T6", "T2", "T3", "T2"))
    observed, hidden = split_flow(flow, store, 0.4)  # ceil(5 * 0.4) = 2 steps observed
    assert observed == {"T1", "T6"}
    assert hidden == {"T2", "T3"}


def test_flow_split_hides_neither_observed_nor_their_parents(store):
    flow = Flow("f", "F", ("T5.001", "T1", "T5", "T5.001"))
    observed, hidden = split_flow(flow, store, 0.5)
    assert observed == {"T5.001", "T1"}
    assert hidden == set()


def test_store_without_accepts_several_ids(store):
    assert {p.id for p in store.without("G1", "C1").patterns} == {"G2", "G3"}


def test_leak_table_is_well_formed():
    for flow_id, (patterns, reason) in LEAKS.items():
        assert patterns and reason
        assert all(p[0] in "GC" for p in patterns)  # only groups and campaigns are patterns
    assert not set(LEAKS) & set(UNMATCHED)


def test_paired_bootstrap():
    rng = random.Random(0)
    assert paired_bootstrap([0.5, 0.2], [0.5, 0.2], rng, samples=200) == (0.0, 0.0, 0.0)
    assert paired_bootstrap([1.0, 1.0, 1.0], [0.0, 0.0, 0.0], rng, samples=200) == (1.0, 1.0, 1.0)
    mean, low, high = paired_bootstrap([0.3, 0.1, 0.4, 0.0], [0.1, 0.2, 0.1, 0.0], rng, samples=500)
    assert low <= mean <= high


def test_nested_selection_never_uses_the_tested_case():
    # "b" is better overall only because of case 0, so case 0 itself must be scored with "a"
    candidates = {"a": [0.0, 0.5, 0.5], "b": [3.0, 0.4, 0.4]}
    values, chosen = nested_selection(candidates)
    assert values[0] == 0.0  # chosen on cases 1-2, where "a" is better
    assert values[1:] == [0.4, 0.4]  # with case 0 among the others, "b" wins
    assert chosen == {"a": 1, "b": 2}


def test_related_flows_and_patterns():
    assert related_flows("conti-pwc") == {"conti-cisa-alert", "conti-pwc", "conti-ransomware"}
    assert related_flows("notpetya") == {"notpetya"}
    assert flows_of_pattern("G0102") == {"conti-cisa-alert", "conti-pwc", "conti-ransomware"}
    assert flows_of_pattern("G9999") == set()


def test_subsample_keeps_requested_share(store):
    assert len(subsample(store, 0.5, random.Random(0)).patterns) == 2
    assert subsample(store, 1.0, random.Random(0)) is store


def test_inferred_platforms_need_half_of_the_observed_techniques(store):
    # T2: Windows, T3: Windows + Linux, T4: Linux
    assert inferred_platforms({"T2", "T3"}, store) == {"Windows", "Linux"}
    assert inferred_platforms({"T2", "T3", "T1"}, store) == {"Windows"}  # Linux: 1 of 3


def test_write_csv_rounds_and_unions_columns(tmp_path):
    from evaluation.results_io import write_csv

    path = tmp_path / "out" / "r.csv"
    write_csv(path, [{"method": "a", "p": 0.123456}, {"method": "b", "q": 1}])
    assert path.read_text(encoding="utf-8").splitlines() == ["method,p,q", "a,0.1235,", "b,,1"]
