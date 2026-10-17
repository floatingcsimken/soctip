from fastapi.testclient import TestClient

from app.analysis.mitigation import Mitigation
from app.api.main import create_app
from app.explanation import Explainer
from app.llm import LLMError
from app.service import AnalysisService, Tactic


class FakeChat:
    def __init__(self, answer: dict | None = None) -> None:
        self.answer = answer
        self.prompts: list[str] = []
        self.schemas: list[dict] = []

    def complete(self, system: str, user: str) -> str:
        raise AssertionError("structured output only")

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        self.prompts.append(user)
        self.schemas.append(schema)
        if self.answer is None:
            raise LLMError("down")
        return self.answer


def _service(store, chat):
    return AnalysisService(
        store=store,
        flows=[],
        mitigations=[Mitigation("M1", "Mitigate three", "Do the thing.", frozenset({"T3"}))],
        tactics=[Tactic("TA0", "Recon", 0), Tactic("TA3", "Execution", 3)],
        explainer=Explainer(chat),
    )


ANSWER = {
    "summary": "Összefoglaló.",
    "next_steps": [
        {"technique_id": "t3", "why": "A hasonló csoportok ezt teszik."},
        {"technique_id": "T3", "why": "duplikátum"},
        {"technique_id": "T9999", "why": "kitalált"},
    ],
    "actions": [
        {"mitigation_id": "M1", "action": "Tedd meg."},
        {"mitigation_id": "M9", "action": "kitalált"},
    ],
    "caveats": "Bizonytalan.",
}


def test_context_contains_only_the_retrieved_subgraph(store):
    chat = FakeChat(ANSWER)
    _service(store, chat).explain({"T1": 1.0})
    prompt = chat.prompts[0]
    assert "T1 One [Recon]" in prompt  # observed, with tactic name
    assert "Group 1" in prompt or "Group 2" in prompt  # supporting attackers by name
    assert "M1 Mitigate three" in prompt and "Do the thing." in prompt
    # The schema restricts the model to IDs from the context
    next_ids = chat.schemas[0]["properties"]["next_steps"]["items"]["properties"]["technique_id"]["enum"]
    assert "T3" in next_ids and "T1" not in next_ids


def test_answer_is_grounded_in_the_context(store):
    result = _service(store, FakeChat(ANSWER)).explain({"T1": 1.0})
    assert [s.technique_id for s in result.next_steps] == ["T3"]
    assert [a.mitigation_id for a in result.actions] == ["M1"]
    assert result.dropped_items == 3  # duplicate + two invented IDs
    assert result.summary == "Összefoglaló." and result.context


def test_explain_endpoint(store):
    with TestClient(create_app(lambda: _service(store, FakeChat(ANSWER)))) as client:
        body = client.post("/api/explain", json={"observed": [{"technique_id": "T1"}]}).json()
    assert body["next_steps"][0] == {"technique_id": "T3", "name": "Three", "why": "A hasonló csoportok ezt teszik."}
    assert body["actions"][0]["name"] == "Mitigate three"
    assert body["dropped_items"] == 3


def test_explain_endpoint_reports_unavailable_model(store):
    with TestClient(create_app(lambda: _service(store, FakeChat(None)))) as client:
        response = client.post("/api/explain", json={"observed": [{"technique_id": "T1"}]})
    assert response.status_code == 503
