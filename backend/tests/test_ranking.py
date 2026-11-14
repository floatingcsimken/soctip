import math

import pytest

from app.analysis.ranking import Ranker, RankingConfig


def _by_id(result):
    return {c.technique_id: c for c in result.candidates}


def test_technique_shared_by_similar_patterns_ranks_first(store):
    result = Ranker(store).rank({"T1": 1.0, "T2": 1.0})
    assert result.candidates[0].technique_id == "T3"  # in G1 and C1
    assert set(result.candidates[0].supporting_patterns) == {"G1", "C1"}


def test_observed_techniques_are_not_candidates(store):
    candidates = _by_id(Ranker(store).rank({"T1": 1.0, "T2": 1.0}))
    assert "T1" not in candidates and "T2" not in candidates


def test_probabilities_are_valid_and_sorted(store):
    result = Ranker(store).rank({"T1": 1.0, "T2": 1.0})
    probabilities = [c.probability for c in result.candidates]
    assert all(0 < p <= 1 for p in probabilities)
    assert probabilities == sorted(probabilities, reverse=True)


def test_without_smoothing_probability_is_share_of_neighbours(store):
    # Only G2 contains T4, and G2 also contains T1 -> P(T1) = 1
    result = Ranker(store, RankingConfig(beta=0.0)).rank({"T4": 1.0})
    assert [(c.technique_id, c.probability) for c in result.candidates] == [("T1", pytest.approx(1.0))]


def test_lift_is_probability_over_prior(store):
    ranker = Ranker(store, RankingConfig(beta=0.0))
    (candidate,) = ranker.rank({"T4": 1.0}).candidates
    assert candidate.technique_id == "T1"
    assert candidate.lift == pytest.approx(1.0 / ranker.prior["T1"])  # 1.0 / 0.5


def test_software_technique_contributes_with_its_weight(store):
    # Only G3 matches T5; with beta=0, P(T6) is G3's software weight for T6
    ranker = Ranker(store, RankingConfig(beta=0.0, software_weight=0.5))
    candidates = _by_id(ranker.rank({"T5": 1.0}))
    assert candidates["T6"].probability == pytest.approx(0.5)
    assert candidates["T6"].supporting_patterns == ("G3",)
    assert ranker.prior["T6"] == pytest.approx((1 + 0.5) / 4)  # C1 own + G3 via software


def test_no_similar_pattern_falls_back_to_prior(store):
    ranker = Ranker(store)
    result = ranker.rank({"T999": 1.0})
    assert result.similar_patterns == []
    assert {c.technique_id for c in result.candidates[:3]} == {"T1", "T2", "T3"}
    for candidate in result.candidates:
        assert candidate.probability == pytest.approx(ranker.prior[candidate.technique_id])


def test_k_limits_neighbours(store):
    result = Ranker(store, RankingConfig(k=1)).rank({"T1": 1.0, "T2": 1.0})
    assert [m.pattern.id for m in result.similar_patterns] == ["G1"]


def test_parent_of_observed_subtechnique_is_excluded(store):
    assert "T5" not in _by_id(Ranker(store).rank({"T5.001": 1.0}))


def test_candidates_split_by_tactic_progression(store):
    result = Ranker(store).rank({"T3": 1.0})  # latest observed tactic order: 3
    next_ids = {c.technique_id for c in result.next_steps}
    missed_ids = {c.technique_id for c in result.missed_steps}
    assert {"T4", "T5"} <= next_ids
    assert {"T1", "T2", "T6"} <= missed_ids


def _cooccurrence(**overrides) -> RankingConfig:
    return RankingConfig(model="cooccurrence", cooccurrence_beta=0.0, software_weight=0.0, **overrides)


def test_cooccurrence_single_voter_is_conditional_probability(store):
    # T1 is in G1 {T1, T2, T3} and G2 {T1, T4} -> P(t | T1) = 1/2 for T2, T3, T4
    candidates = _by_id(Ranker(store, _cooccurrence()).rank({"T1": 1.0}))
    assert set(candidates) == {"T2", "T3", "T4"}
    for technique in ("T2", "T3", "T4"):
        assert candidates[technique].probability == pytest.approx(0.5)
    assert candidates["T2"].supporting_patterns == ("G1",)


def test_cooccurrence_rare_voter_weighs_more(store):
    # T6 (only in C1) is rarer than T1, so its vote for T2/T3 dominates
    ranker = Ranker(store, _cooccurrence())
    candidates = _by_id(ranker.rank({"T1": 1.0, "T6": 1.0}))
    assert 0.75 < candidates["T2"].probability <= 1.0
    assert candidates["T4"].probability < 0.25


def test_cooccurrence_uses_parent_for_subtechnique(store):
    # T5.001 has no pattern, but votes through its parent T5 (in G3)
    ranker = Ranker(store, _cooccurrence(parent_weight=0.5))
    assert ranker.rank({"T5.001": 1.0}).candidates == []  # G3 has nothing else
    ranker = Ranker(store, RankingConfig(model="cooccurrence", cooccurrence_beta=0.0))
    candidates = _by_id(ranker.rank({"T5.001": 1.0}))
    assert candidates["T6"].probability == pytest.approx(0.25)  # G3's software weight


def test_hybrid_is_average_of_models(store):
    observed = {"T1": 1.0, "T2": 1.0}
    knn = _by_id(Ranker(store, RankingConfig(model="knn")).rank(observed))
    cooccurrence = _by_id(Ranker(store, RankingConfig(model="cooccurrence")).rank(observed))
    hybrid = _by_id(Ranker(store, RankingConfig(model="hybrid", hybrid_alpha=0.5)).rank(observed))
    expected = (knn["T3"].probability + cooccurrence["T3"].probability) / 2
    assert hybrid["T3"].probability == pytest.approx(expected)


@pytest.mark.parametrize("model", ["knn", "cooccurrence", "hybrid"])
def test_probabilities_are_valid_for_every_model(store, model):
    result = Ranker(store, RankingConfig(model=model)).rank({"T1": 1.0, "T6": 0.5})
    assert result.candidates
    assert all(0 < c.probability <= 1 for c in result.candidates)


def test_without_proximity_score_equals_probability(store):
    for candidate in Ranker(store, RankingConfig(proximity_decay=0.0)).rank({"T3": 1.0}).candidates:
        assert candidate.score == candidate.probability


def test_proximity_prefers_nearby_tactics_without_changing_probability(store):
    observed = {"T3": 1.0}  # tactic order 3
    plain = _by_id(Ranker(store, RankingConfig(proximity_decay=0.0)).rank(observed))
    near = _by_id(Ranker(store, RankingConfig(proximity_decay=0.5)).rank(observed))
    assert near["T4"].tactic_distance == 0  # same tactic
    assert near["T1"].tactic_distance == 3
    assert near["T4"].score == pytest.approx(near["T4"].probability)
    assert near["T1"].score == pytest.approx(near["T1"].probability * math.exp(-1.5))
    assert near["T1"].probability == pytest.approx(plain["T1"].probability)


def test_candidates_are_ordered_by_score(store):
    result = Ranker(store, RankingConfig(proximity_decay=0.5)).rank({"T3": 1.0})
    scores = [c.score for c in result.candidates]
    assert scores == sorted(scores, reverse=True)


def test_platform_filter_drops_techniques_of_other_platforms(store):
    ranker = Ranker(store)
    unfiltered = set(_by_id(ranker.rank({"T1": 1.0})))
    windows = set(_by_id(ranker.rank({"T1": 1.0}, platforms=["Windows"])))
    assert "T4" in unfiltered and "T4" not in windows  # Linux only
    assert {"T2", "T3"} <= windows  # Windows, Windows + Linux
    assert "T6" in windows  # no platform data: kept


@pytest.mark.parametrize("confidence", [0.0, -0.5, 1.5])
def test_invalid_confidence_is_rejected(store, confidence):
    with pytest.raises(ValueError):
        Ranker(store).rank({"T1": confidence})


@pytest.mark.parametrize("model", ["knn", "cooccurrence", "hybrid"])
def test_contributions_add_up_to_the_probability(store, model):
    candidates = Ranker(store, RankingConfig(model=model)).rank({"T1": 1.0, "T2": 0.5}).candidates
    for c in candidates:
        parts = c.contributions
        assert math.isclose(parts.similar + parts.cooccurrence + parts.sequence, c.probability)
    assert any(c.contributions.similar for c in candidates) == (model != "cooccurrence")
    assert any(c.contributions.cooccurrence for c in candidates) == (model != "knn")


def test_used_together_counts_patterns_with_both(store):
    ranker = Ranker(store)
    assert ranker.used_together("T3", ["T1", "T2"]) == ("T2", 2)  # G1 and C1; T1 only in G1
    assert ranker.used_together("T5", ["T1"]) is None


def test_the_ranking_is_deterministic(store):
    # Same input, same output - also when the techniques arrive in another order: a
    # ranking that changes on its own could not be measured or explained (ADR 0002)
    ranker = Ranker(store)
    first = ranker.rank({"T1": 1.0, "T2": 0.6, "T5.001": 0.8})
    again = ranker.rank({"T5.001": 0.8, "T2": 0.6, "T1": 1.0})
    def key(result):
        return [(c.technique_id, c.probability, c.phase) for c in result.candidates]
    assert key(first) == key(again)
    assert [m.pattern.id for m in first.similar_patterns] == [m.pattern.id for m in again.similar_patterns]
