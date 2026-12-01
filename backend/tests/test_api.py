import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.analysis.flows import Flow
from app.analysis.mitigation import Mitigation
from app.api.main import create_app
from app.ingest.attack_import import Source
from app.model_catalog import ModelCatalog
from app.service import AnalysisService, Tactic
from app.startup import STARTUP
from tests.helpers import extract

LOCAL = "http://127.0.0.1:8000"


def make_service(store) -> AnalysisService:
    return AnalysisService(
        store=store,
        flows=[Flow("f1", "F1", ("T1", "T2", "T3")), Flow("f2", "F2", ("T1", "T3"))],
        mitigations=[
            Mitigation(
                "M1", "Mitigate three", "desc", frozenset({"T3"}),
                {"T3": "Turn [three](https://example.org) off.(Citation: Vendor Guide)"},
            )
        ],
        tactics=[Tactic("TA0001", "Initial Access", 0), Tactic("TA0002", "Execution", 2)],
        descriptions={"T1": "Technique one.\n\nSecond paragraph.", "T3": "Technique three."},
        sources={("G1", "T3"): Source("Vendor Report 2024", "https://example.org/report")},
    )


@pytest.fixture
def client(store):
    service = make_service(store)
    with TestClient(create_app(lambda: service), base_url=LOCAL) as test_client:
        yield test_client


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def wait_for(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


def test_service_loads_in_the_background(store):
    gate = threading.Event()

    def load():
        STARTUP.embedded(64, 3200)  # as the index build reports it
        gate.wait(5)
        return make_service(store)

    with TestClient(create_app(load, background_load=True), base_url=LOCAL) as client:
        wait_for(lambda: client.get("/api/health").json().get("stage") == "index")
        health = client.get("/api/health").json()
        assert health["status"] == "loading" and (health["done"], health["total"]) == (64, 3200)
        assert health["eta_seconds"] >= 0
        response = client.get("/api/tactics")
        assert response.status_code == 503 and "still loading" in response.json()["detail"]
        gate.set()
        wait_for(lambda: client.get("/api/health").json() == {"status": "ok"})
        assert client.get("/api/tactics").status_code == 200


def test_failed_background_load_is_reported(store):
    def load():
        raise RuntimeError("Neo4j is not reachable")

    with TestClient(create_app(load, background_load=True), base_url=LOCAL) as client:
        wait_for(lambda: client.get("/api/health").json()["status"] == "error")
        assert client.get("/api/health").json() == {"status": "error", "error": "Neo4j is not reachable"}
        assert client.get("/api/tactics").status_code == 503


def test_tactics(client):
    assert [t["id"] for t in client.get("/api/tactics").json()] == ["TA0001", "TA0002"]


def test_technique_catalog_lists_every_technique_without_descriptions(client, store):
    catalog = client.get("/api/techniques/catalog").json()
    assert [t["id"] for t in catalog] == sorted(store.techniques)
    assert {t["id"]: t["parent"] for t in catalog}["T5.001"] == "T5"
    assert all(t["description"] == "" for t in catalog)


def test_analyze_returns_ranked_steps_and_mitigations(client):
    response = client.post(
        "/api/analyze", json={"observed": [{"technique_id": "t1", "confidence": 0.9}]}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["next_steps"][0]["technique_id"] == "T3"
    assert body["next_steps"][0]["supporting_patterns"][0]["name"]  # resolved to a name
    links = {p["id"]: (p["url"], p["source"]) for p in body["next_steps"][0]["supporting_patterns"]}
    assert links["G1"] == ("https://example.org/report", "Vendor Report 2024")  # the cited report
    probabilities = [c["probability"] for c in body["next_steps"]]
    assert probabilities == sorted(probabilities, reverse=True)
    assert body["mitigations"][0]["id"] == "M1"
    assert body["mitigations"][0]["explanation"][0].startswith("Can still prevent")
    [step] = body["mitigations"][0]["apply"]
    assert step["technique_id"] == "T3"
    assert step["guidance"] == "Turn three off."  # markup and citations removed
    assert body["observed"] == [
        {
            "id": "T1",
            "name": "One",
            "parent": None,
            "tactic_orders": [0],
            "platforms": [],
            "description": "Technique one.\n\nSecond paragraph.",
        }
    ]
    first = body["next_steps"][0]
    assert first["description"] == "Technique three."
    assert isinstance(first["explanation"], list)  # points for the analyst
    assert any("Attack Flow" in point for point in first["explanation"])  # T3 followed T1 twice


def test_tags_alone_need_no_model(client):
    _, body = extract(client, {"tags": "attack.t3, attack.execution T9999"})
    assert [(t["technique_id"], t["source"], t["confidence"]) for t in body["techniques"]] == [
        ("T3", "tag", 1.0)
    ]
    assert body["techniques"][0]["explanation"][0].startswith("Taken directly from the alert tag")
    assert body["llm_used"] is None  # kept as null in the stream
    assert body["unknown_tags"] == ["T9999"]


def test_extract_needs_text_or_tags(client):
    assert extract(client, {"text": " ", "tags": ""})[0] == 422


def test_extract_takes_at_most_500_characters(client):
    assert extract(client, {"text": "x" * 501})[0] == 422


def test_extract_returns_selected_techniques(store):
    from tests.test_extraction import FakeChat, FakeEmbedding

    from app.extraction.extractor import TechniqueExtractor
    from app.extraction.index import TechniqueIndex

    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = TechniqueExtractor(
        TechniqueIndex.build(texts, FakeEmbedding()),
        FakeChat(behaviors=["three"], selection={"techniques": [{"id": "T3", "confidence": 0.8, "reason": "r"}]}),
        {t: info.name for t, info in store.techniques.items()},
        texts,
    )
    service = AnalysisService(store, [], [], [], models=ModelCatalog(extractor))
    with TestClient(create_app(lambda: service), base_url=LOCAL) as test_client:
        _, body = extract(test_client, {"text": "three"})
        _, tagged = extract(test_client, {"text": "three", "tags": "T3 attack.t1"})
        _, values = extract(test_client, {"text": "three from 10.0.0.5"})
    assert body["llm_used"] is True
    assert body["indicators"] == []
    assert values["indicators"] == [{"kind": "ip", "value": "10.0.0.5"}]
    assert body["behaviors"] == ["three"]
    assert [(t["technique_id"], t["source"]) for t in body["techniques"]] == [("T3", "llm")]
    assert body["techniques"][0]["explanation"][1] == 'The model\'s note: "r"'
    # A tag wins over the model's choice of the same technique, and comes first
    assert [(t["technique_id"], t["source"]) for t in tagged["techniques"]] == [("T3", "tag"), ("T1", "tag")]
    assert "T1" not in {s["technique_id"] for s in tagged["suggestions"]}


def test_analyze_rejects_unknown_techniques_and_bad_confidence(client):
    unknown = client.post("/api/analyze", json={"observed": [{"technique_id": "T9999"}]})
    assert unknown.status_code == 422
    assert unknown.json()["detail"] == {"unknown_techniques": ["T9999"]}
    bad = client.post("/api/analyze", json={"observed": [{"technique_id": "T1", "confidence": 2}]})
    assert bad.status_code == 422
    assert client.post("/api/analyze", json={"observed": []}).status_code == 422


def test_extract_stream_reports_steps_then_the_result(store):
    import json

    from tests.test_extraction import FakeChat, FakeEmbedding

    from app.extraction.extractor import TechniqueExtractor
    from app.extraction.index import TechniqueIndex

    texts = {t: f"{info.name} technique" for t, info in store.techniques.items()}
    extractor = TechniqueExtractor(
        TechniqueIndex.build(texts, FakeEmbedding()),
        FakeChat(behaviors=["three"], selection={"techniques": [{"id": "T3", "confidence": 0.8, "reason": "r"}]}),
        {t: info.name for t, info in store.techniques.items()},
        texts,
    )
    service = AnalysisService(store, [], [], [], models=ModelCatalog(extractor))
    with TestClient(create_app(lambda: service), base_url=LOCAL) as test_client:
        response = test_client.post("/api/extract/stream", json={"text": "three"})
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [e.get("stage") for e in events[:-1]] == ["decompose", "search", "select"]
    assert [t["technique_id"] for t in events[-1]["result"]["techniques"]] == ["T3"]


def test_extract_stream_unavailable_without_extractor(client):
    assert client.post("/api/extract/stream", json={"text": "SPN query"}).status_code == 503


def test_requests_for_other_hosts_are_rejected(client):
    # DNS rebinding: a page on evil.example re-pointed to 127.0.0.1 sends its own Host header
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/health", headers={"Host": "localhost:5173"}).status_code == 200


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/extract/stream", {"text": "x" * 20_001}),
        ("/api/extract/stream", {"tags": "T1 " * 1_000}),
        ("/api/extract/stream", {"text": "x", "model": "m" * 201}),
        ("/api/extract/stream", {"text": "  ", "tags": ""}),
        ("/api/analyze", {"observed": []}),
        ("/api/analyze", {"observed": [{"technique_id": "T1", "confidence": 0}]}),
        ("/api/analyze", {"observed": [{"technique_id": "T1", "confidence": 1.5}]}),
    ],
    ids=["text", "tags", "model", "empty", "no-observed", "conf-0", "conf-1.5"],
)
def test_oversized_or_invalid_requests_are_rejected_before_any_work(client, path, body):
    assert client.post(path, json=body).status_code == 422
