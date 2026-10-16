import random

import pytest

from evaluation.evaluate import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    split_observation,
    subsample,
    trivial_techniques,
)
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


def test_subsample_keeps_requested_share(store):
    assert len(subsample(store, 0.5, random.Random(0)).patterns) == 2
    assert subsample(store, 1.0, random.Random(0)) is store
