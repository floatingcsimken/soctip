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


@pytest.mark.parametrize("confidence", [0.0, -0.5, 1.5])
def test_invalid_confidence_is_rejected(store, confidence):
    with pytest.raises(ValueError):
        Ranker(store).rank({"T1": confidence})
