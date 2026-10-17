"""MCP server (requirement B1): the analysis core as tools for MCP clients, e.g. an
assistant or IDE on the analyst's machine. Same service and response models as the
REST API (app.api.convert), so both interfaces return the same data.

Run: python -m app.mcp_server   (stdio transport; from backend/, Neo4j and Ollama running)
"""

from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from app.api.convert import analysis_response, explain_response, extract_response, technique_out
from app.api.main import load_from_neo4j
from app.api.schemas import AnalyzeResponse, ExplainResponse, ExtractResponse, TechniqueOut
from app.service import (
    AnalysisService,
    ExplanationUnavailableError,
    ExtractionUnavailableError,
    UnknownTechniquesError,
)

INSTRUCTIONS = (
    "Decision support for SOC analysts based on MITRE ATT&CK. Typical use: extract_techniques "
    "on an alert, log excerpt or the analyst's own (possibly Hungarian) description, then "
    "analyze_incident with the confirmed techniques to get likely next attacker steps, steps that "
    "probably happened unnoticed, and the most effective mitigations; explain_incident writes a "
    "short Hungarian briefing. The ranking is a deterministic algorithm over ATT&CK and real "
    "incident sequences; only extraction and explanation use a local language model, which takes "
    "about a minute on CPU."
)


class ObservedTechnique(BaseModel):
    technique_id: str = Field(description="ATT&CK technique ID, e.g. T1558.003")
    confidence: float = Field(1.0, gt=0, le=1, description="How sure the observation is")


def create_server(load_service: Callable[[], AnalysisService] = load_from_neo4j) -> MCPServer:
    server = MCPServer(name="soc-tip", instructions=INSTRUCTIONS)
    loaded: list[AnalysisService] = []

    def service() -> AnalysisService:
        # Loaded on first use: listing the tools needs no database
        if not loaded:
            loaded.append(load_service())
        return loaded[0]

    def observed_of(techniques: list[ObservedTechnique]) -> dict[str, float]:
        return {t.technique_id.strip().upper(): t.confidence for t in techniques}

    @server.tool()
    def search_techniques(query: str, limit: int = 10) -> list[TechniqueOut]:
        """Find ATT&CK techniques by ID prefix (e.g. "T1021") or by name (e.g. "kerberos")."""
        return [technique_out(info) for info in service().search_techniques(query, min(limit, 50))]

    @server.tool()
    def analyze_incident(
        techniques: list[ObservedTechnique], platforms: list[str] | None = None
    ) -> AnalyzeResponse:
        """Rank likely next attacker steps, probably missed steps, critical mitigations and
        similar known attackers for the observed techniques. Fast and deterministic.
        platforms (e.g. ["Windows"]) drops techniques of other platforms."""
        svc, observed = service(), observed_of(techniques)
        try:
            return analysis_response(svc, observed, svc.analyze(observed, platforms or None))
        except UnknownTechniquesError as error:
            raise ToolError(f"Unknown technique IDs: {', '.join(error.technique_ids)}") from error

    @server.tool()
    def extract_techniques(text: str) -> ExtractResponse:
        """Map free text (alert, log excerpt, analyst's note; Hungarian or English) to ATT&CK
        techniques with confidence and reason, plus close suggestions. Uses the local language
        model: about a minute on CPU. Results should be confirmed before analyze_incident."""
        try:
            return extract_response(service().extract(text))
        except ExtractionUnavailableError as error:
            raise ToolError(f"Technique extraction unavailable: {error}") from error

    @server.tool()
    def explain_incident(
        techniques: list[ObservedTechnique], platforms: list[str] | None = None
    ) -> ExplainResponse:
        """Short Hungarian briefing (summary, what to watch, what to do) written by the local
        language model strictly from the analysis results; about a minute on CPU."""
        try:
            return explain_response(service().explain(observed_of(techniques), platforms or None))
        except UnknownTechniquesError as error:
            raise ToolError(f"Unknown technique IDs: {', '.join(error.technique_ids)}") from error
        except ExplanationUnavailableError as error:
            raise ToolError(f"Explanation unavailable: {error}") from error

    return server


def main() -> None:
    create_server().run("stdio")


if __name__ == "__main__":
    main()
