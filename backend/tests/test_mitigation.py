import pytest

from app.analysis.mitigation import Mitigation, rank_mitigations
from app.analysis.ranking import Candidate


def _candidate(technique_id: str, probability: float) -> Candidate:
    return Candidate(technique_id, technique_id, probability, 1.0, probability, 0, "next", ())


CANDIDATES = [_candidate("T1", 0.9), _candidate("T2", 0.5), _candidate("T3", 0.4), _candidate("T4", 0.1)]

MITIGATIONS = [
    Mitigation("M1", "Broad", "", frozenset({"T2", "T3"})),
    Mitigation("M2", "Narrow", "", frozenset({"T1"})),
    Mitigation("M3", "Irrelevant", "", frozenset({"T9"})),
    Mitigation("M4", "Tail only", "", frozenset({"T4"})),
]


def test_coverage_is_sum_of_covered_probabilities():
    scores = {s.mitigation.id: s for s in rank_mitigations(CANDIDATES, MITIGATIONS)}
    assert scores["M1"].coverage == pytest.approx(0.9)
    assert scores["M2"].coverage == pytest.approx(0.9)
    assert scores["M1"].covered_techniques == ("T2", "T3")


def test_mitigations_without_covered_candidates_are_dropped():
    ids = {s.mitigation.id for s in rank_mitigations(CANDIDATES, MITIGATIONS)}
    assert "M3" not in ids


def test_sorted_by_coverage_with_stable_tie_break():
    scores = rank_mitigations(CANDIDATES, MITIGATIONS)
    assert [s.mitigation.id for s in scores] == ["M1", "M2", "M4"]


def test_only_top_n_candidates_are_considered():
    ids = {s.mitigation.id for s in rank_mitigations(CANDIDATES, MITIGATIONS, top_n=3)}
    assert "M4" not in ids  # T4 is the 4th most probable candidate
