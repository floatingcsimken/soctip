import pytest

from app.analysis.flows import Flow
from app.analysis.ranking import Ranker, RankingConfig
from app.analysis.sequence import SequenceModel

# Tactic orders (conftest): T1=0, T6=1, T2=2, T3=3, T4=3, T5=5; T5.001 is a sub-technique of T5
FLOWS = [
    Flow("f1", "F1", ("T1", "T2", "T3")),
    Flow("f2", "F2", ("T1", "T3")),
    Flow("f3", "F3", ("T2", "T1")),  # T1 is last here: no evidence about what follows it
]
PRIOR = {t: 0.5 for t in ("T1", "T2", "T3", "T4", "T5", "T5.001", "T6")}


def test_technique_level_is_share_of_incidents_where_b_came_later(store):
    # After T1: f1 -> {T2, T3}, f2 -> {T3}  =>  P(T3) = 2/2, P(T2) = 1/2
    after = SequenceModel(FLOWS, store.techniques, kappa=0.0).predict({"T1": 1.0}, PRIOR)
    assert after == {"T2": pytest.approx(0.5), "T3": pytest.approx(1.0)}


def test_kappa_shrinks_confidence_from_little_evidence(store):
    sure = SequenceModel(FLOWS, store.techniques, kappa=0.0).predict({"T1": 1.0}, PRIOR)
    cautious = SequenceModel(FLOWS, store.techniques, kappa=1.0).predict({"T1": 1.0}, PRIOR)
    assert cautious["T3"] < sure["T3"]
    assert cautious["T3"] > cautious["T2"]


def test_unseen_subtechnique_backs_off_to_family(store):
    flows = [Flow("f", "F", ("T5", "T6"))]
    after = SequenceModel(flows, store.techniques, kappa=0.0).predict({"T5.001": 1.0}, PRIOR)
    assert after == {"T6": pytest.approx(1.0)}


def test_unseen_technique_backs_off_to_tactic(store):
    # T4 never occurs, but its tactic (3) is followed by tactic 5 = {T5, T5.001}
    flows = [Flow("f", "F", ("T3", "T5"))]
    after = SequenceModel(flows, store.techniques, kappa=0.0).predict({"T4": 1.0}, PRIOR)
    assert after == {"T5": pytest.approx(0.5), "T5.001": pytest.approx(0.5)}


def test_predictions_are_confidence_weighted_average(store):
    model = SequenceModel(FLOWS, store.techniques, kappa=0.0)
    # T2: f1 -> {T3}, f3 -> {T1}  =>  P(T3 | T2) = 1/2, P(T1 | T2) = 1/2
    after = model.predict({"T1": 1.0, "T2": 0.5}, PRIOR)
    assert after["T3"] == pytest.approx((1.0 * 1.0 + 0.5 * 0.5) / 1.5)


def test_ranker_blends_sequence_probability(store):
    model = SequenceModel(FLOWS, store.techniques, kappa=0.0)
    observed = {"T1": 1.0}
    only_sequence = Ranker(store, RankingConfig(sequence_weight=1.0), model).rank(observed)
    assert {c.technique_id: c.probability for c in only_sequence.candidates} == {
        "T2": pytest.approx(0.5),
        "T3": pytest.approx(1.0),
    }
    plain = Ranker(store, RankingConfig()).rank(observed)
    unused = Ranker(store, RankingConfig(sequence_weight=0.0), model).rank(observed)
    assert [c.probability for c in unused.candidates] == [c.probability for c in plain.candidates]


def test_followed_counts_exact_technique_evidence(store):
    model = SequenceModel([Flow("a", "A", ("T1", "T2", "T3")), Flow("b", "B", ("T1", "T3"))], store.techniques)
    assert model.followed("T1", "T3") == (2, 2)
    assert model.followed("T1", "T2") == (1, 2)
    assert model.followed("T3", "T1") == (0, 0)  # nothing came after T3
