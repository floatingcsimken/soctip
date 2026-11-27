from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.analysis.patterns import PREPARATION, TechniqueInfo, is_preparation_only
from app.api.main import create_app
from app.service import MISSED_STEPS_SHOWN, NEXT_STEPS_SHOWN, AnalysisService

LOCAL = "http://127.0.0.1"


def test_preparation_only():
    assert is_preparation_only([PREPARATION])
    assert not is_preparation_only([PREPARATION, "Windows"])
    assert not is_preparation_only([])


@pytest.fixture
def store_with_preparation(store):
    """The common store plus T7, a technique of the attacker's preparation, used by G1."""
    techniques = {**store.techniques, "T7": TechniqueInfo("T7", "Seven", tactic_orders=(0,), platforms=(PREPARATION,))}
    patterns = tuple(
        replace(p, techniques=p.techniques | {"T7"}) if p.id == "G1" else p for p in store.patterns
    )
    return replace(store, patterns=patterns, techniques=techniques)


def test_preparation_techniques_are_never_suggested(store_with_preparation):
    service = AnalysisService(store_with_preparation, [], [], [])
    result = service.analyze({"T1": 1.0, "T2": 1.0})
    suggested = {c.technique_id for c in [*result.next_steps, *result.missed_steps]}
    assert "T7" not in suggested
    assert suggested  # the others still are
    assert len(result.next_steps) <= NEXT_STEPS_SHOWN and len(result.missed_steps) <= MISSED_STEPS_SHOWN
    # The ranker itself (used by the evaluation) still scores it
    assert "T7" in {c.technique_id for c in service.ranker.rank({"T1": 1.0, "T2": 1.0}).candidates}


def test_preparation_techniques_are_never_suggested_through_the_api(store_with_preparation):
    service = AnalysisService(store_with_preparation, [], [], [])
    with TestClient(create_app(lambda: service), base_url=LOCAL) as client:
        body = client.post("/api/analyze", json={"observed": [{"technique_id": "T1"}, {"technique_id": "T2"}]}).json()
    suggested = {c["technique_id"] for c in body["next_steps"] + body["missed_steps"]}
    assert suggested and "T7" not in suggested
