import pytest

from app.analysis.flows import Flow
from app.analysis.mitigation import Mitigation
from evaluation.mitigation_eval import coverage, evaluate, static_ranking

MITIGATIONS = [
    Mitigation("M1", "Covers three", "", frozenset({"T3"})),
    Mitigation("M2", "Covers four and six", "", frozenset({"T4", "T6"})),
    Mitigation("M3", "Covers nothing hidden", "", frozenset({"T9"})),
]


def test_coverage_is_share_of_hidden_techniques_mitigated():
    assert coverage(MITIGATIONS[:1], {"T3", "T4"}) == pytest.approx(0.5)
    assert coverage(MITIGATIONS[:2], {"T3", "T4"}) == pytest.approx(1.0)
    assert coverage([], {"T3"}) == 0.0


def test_static_ranking_prefers_broad_mitigations():
    assert [m.id for m in static_ranking(MITIGATIONS)][0] == "M2"


def test_evaluate_reports_aligned_values_and_ceiling(store):
    # f1: ceil(5 * 0.3) = 2 steps observed, hidden T3, T4, T5 - and T5 has no mitigation
    flows = [Flow("f1", "F1", ("T1", "T2", "T3", "T4", "T5")), Flow("f2", "F2", ("T1", "T3", "T6"))]
    results = evaluate(store, flows, MITIGATIONS)
    counts = {len(values) for method in results.values() for values in method.values()}
    assert counts == {2}  # one value per incident for every method and metric
    assert all(0 <= v <= 1 for method in results.values() for values in method.values() for v in values)
    assert results["ceiling"]["coverage"][0] == pytest.approx(2 / 3)
