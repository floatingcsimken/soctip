import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.analysis.mitigation import Mitigation
from app.api.convert import analysis_response
from app.mcp_server import create_server
from app.service import AnalysisService, Tactic


def _server(store):
    service = AnalysisService(
        store=store,
        flows=[],
        mitigations=[Mitigation("M1", "Mitigate three", "", frozenset({"T3"}))],
        tactics=[Tactic("TA0", "Recon", 0)],
    )
    loads: list[int] = []

    def load() -> AnalysisService:
        loads.append(1)
        return service

    return create_server(load), service, loads


def _call(server, name, arguments):
    return asyncio.run(server.call_tool(name, arguments))


def test_tools_are_listed_without_loading_the_service(store):
    server, _, loads = _server(store)
    tools = {t.name: t for t in asyncio.run(server.list_tools())}
    assert set(tools) == {"search_techniques", "analyze_incident", "extract_techniques", "explain_incident"}
    assert "Hungarian" in tools["extract_techniques"].description
    assert loads == []


def test_analyze_incident_returns_the_same_data_as_the_rest_api(store):
    server, service, loads = _server(store)
    result = _call(server, "analyze_incident", {"techniques": [{"technique_id": "t1", "confidence": 0.9}]})
    assert not result.is_error
    observed = {"T1": 0.9}
    expected = analysis_response(service, observed, service.analyze(observed)).model_dump(mode="json")
    assert result.structured_content == expected
    _call(server, "search_techniques", {"query": "t5"})
    assert loads == [1]  # loaded once, reused


def test_errors_are_reported_to_the_client(store):
    server, _, _ = _server(store)
    with pytest.raises(ToolError, match="T9999"):
        _call(server, "analyze_incident", {"techniques": [{"technique_id": "T9999"}]})
    with pytest.raises(ToolError, match="unavailable"):
        _call(server, "extract_techniques", {"text": "SPN query"})
