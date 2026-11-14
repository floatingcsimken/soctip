from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.analysis.patterns import TechniqueInfo
from app.api.main import create_app
from app.environment import CATALOG, PREPARATION, UnknownEnvironmentError, is_preparation_only, resolve
from app.extraction.extractor import TechniqueExtractor
from app.extraction.index import TechniqueIndex
from app.service import AnalysisService
from tests.test_extraction import NAMES, TEXTS, FakeChat, FakeEmbedding

LOCAL = "http://127.0.0.1"
# The platforms of ATT&CK Enterprise v20.0 on the analyst's side (PRE is the attacker's)
ATTACK_PLATFORMS = {
    "Windows", "Linux", "macOS", "ESXi", "Containers", "IaaS", "SaaS", "Office Suite",
    "Identity Provider", "Network Devices",
}


def test_catalog_maps_only_to_real_platforms_and_never_to_pre():
    assert len({i.id for i in CATALOG}) == len(CATALOG)
    assert all(i.platforms and set(i.platforms) <= ATTACK_PLATFORMS for i in CATALOG)
    assert {p for i in CATALOG for p in i.platforms} == ATTACK_PLATFORMS  # every platform reachable


def test_resolve_collects_platforms_and_hints():
    env = resolve(["entra-id", "microsoft-365", "entra-id"])
    assert env.platforms == {"Identity Provider", "Office Suite", "SaaS"}
    assert env.hints == ("Microsoft Entra ID (Azure AD)", "Microsoft 365 (Exchange Online, SharePoint, Teams)")
    with pytest.raises(UnknownEnvironmentError):
        resolve(["windows-workstations", "mainframe"])


def test_the_filter_keeps_techniques_without_platform_data():
    env = resolve(["linux-servers"])
    assert env.allows(["Linux", "Windows"])
    assert not env.allows(["Windows"])
    assert env.allows([])
    assert resolve([]).allows(["Windows"])  # no environment: no filter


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
    # The ranker itself (used by the evaluation) still scores it
    assert "T7" in {c.technique_id for c in service.ranker.rank({"T1": 1.0, "T2": 1.0}).candidates}


def test_the_environment_filters_the_ranking(store):
    service = AnalysisService(store, [], [], [])
    everything = {c.technique_id for c in service.analyze({"T1": 1.0}).next_steps}
    linux = {c.technique_id for c in service.analyze({"T1": 1.0}, environment=["linux-servers"]).next_steps}
    assert "T2" in everything and "T2" not in linux  # T2 runs on Windows only
    assert "T3" in linux  # Windows and Linux


def test_the_environment_filters_and_informs_the_extraction():
    chat = FakeChat(behaviors=["remote desktop and powershell"], selection={"techniques": []})
    extractor = TechniqueExtractor(TechniqueIndex.build(TEXTS, FakeEmbedding()), chat, NAMES, TEXTS)
    result = extractor.extract(
        "remote desktop and powershell",
        allowed=lambda t: t != "T1021.001",
        environment_hints=["Linux servers"],
    )
    candidates = {s.technique_id for s in result.suggestions} | {s.technique_id for s in result.techniques}
    assert "T1021.001" not in candidates
    assert "T1059.001" in candidates
    assert "The affected environment: Linux servers" in chat.prompts[-1]


def test_api_lists_the_catalog_and_rejects_unknown_items(store):
    service = AnalysisService(store, [], [], [])
    with TestClient(create_app(lambda: service), base_url=LOCAL) as client:
        catalog = client.get("/api/environments").json()
        assert catalog[0] == {
            "id": "windows-workstations",
            "label": "Windows-munkaállomások",
            "group": "Végpontok és szerverek",
            "platforms": ["Windows"],
        }
        observed = [{"technique_id": "T1"}]
        assert client.post("/api/analyze", json={"observed": observed, "environment": ["linux-servers"]}).status_code == 200
        bad = client.post("/api/analyze", json={"observed": observed, "environment": ["mainframe"]})
        assert bad.status_code == 422
        assert client.post("/api/extract", json={"tags": "T1", "environment": ["mainframe"]}).status_code == 422


def test_preparation_techniques_are_never_suggested_through_the_api(store_with_preparation):
    service = AnalysisService(store_with_preparation, [], [], [])
    with TestClient(create_app(lambda: service), base_url=LOCAL) as client:
        body = client.post("/api/analyze", json={"observed": [{"technique_id": "T1"}, {"technique_id": "T2"}]}).json()
    suggested = {c["technique_id"] for c in body["next_steps"] + body["missed_steps"]}
    assert suggested and "T7" not in suggested
