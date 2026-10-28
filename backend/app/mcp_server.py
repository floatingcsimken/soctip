"""MCP server (requirement B1): the analysis core as tools for MCP clients, e.g. an
assistant or IDE on the analyst's machine. Same service and response models as the
REST API (app.api.convert), so both interfaces return the same data.

Run: python -m app.mcp_server   (stdio transport; from backend/, Neo4j and Ollama running)
"""

from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.api.convert import analysis_response, extract_response, observed_confidences, technique_out
from app.api.main import load_from_neo4j
from app.api.schemas import AnalyzeResponse, ExtractResponse, ObservedTechnique, TechniqueOut
from app.service import AnalysisService, ExtractionUnavailableError, UnknownTechniquesError

INSTRUCTIONS = (
    "Decision support for SOC analysts based on MITRE ATT&CK. Typical use: extract_techniques "
    "on an alert, log excerpt or the analyst's own (possibly Hungarian) description, then "
    "analyze_incident with the confirmed techniques to get likely next attacker steps, steps that "
    "probably happened unnoticed, and the most effective mitigations, each with its evidence "
    "(probability, how many times more likely than average, similar known attackers). The ranking "
    "is a deterministic algorithm over ATT&CK and real incident sequences; only extraction uses a "
    "local language model, which takes 30-70 seconds on CPU."
)


def create_server(load_service: Callable[[], AnalysisService] = load_from_neo4j) -> MCPServer:
    server = MCPServer(name="soc-tip", instructions=INSTRUCTIONS)
    loaded: list[AnalysisService] = []

    def service() -> AnalysisService:
        # Loaded on first use: listing the tools needs no database
        if not loaded:
            loaded.append(load_service())
        return loaded[0]

    @server.tool()
    def search_techniques(query: str, limit: int = 10) -> list[TechniqueOut]:
        """Find ATT&CK techniques by ID prefix (e.g. "T1021") or by name (e.g. "kerberos")."""
        svc = service()
        return [
            technique_out(info, svc.descriptions.get(info.id, ""))
            for info in svc.search_techniques(query, min(limit, 50))
        ]

    @server.tool()
    def analyze_incident(
        techniques: list[ObservedTechnique], platforms: list[str] | None = None
    ) -> AnalyzeResponse:
        """Rank likely next attacker steps, probably missed steps, critical mitigations and
        similar known attackers for the observed techniques. Fast and deterministic.
        platforms (e.g. ["Windows"]) drops techniques of other platforms."""
        svc, observed = service(), observed_confidences(techniques)
        try:
            return analysis_response(svc, observed, svc.analyze(observed, platforms or None))
        except UnknownTechniquesError as error:
            raise ToolError(f"Unknown technique IDs: {', '.join(error.technique_ids)}") from error

    @server.tool()
    def extract_techniques(text: str = "", tags: str = "") -> ExtractResponse:
        """Map free text (alert, log excerpt, analyst's note; Hungarian or English) to ATT&CK
        techniques with confidence and an explanation, plus close suggestions. Uses the local
        language model: 30-70 seconds on CPU. tags: the alert's ATT&CK tags (e.g.
        "attack.t1059.001 attack.execution"); tagged techniques are taken as they are, without
        the model. Results should be confirmed before analyze_incident."""
        if not text.strip() and not tags.strip():
            raise ToolError("Give a text, tags or both")
        try:
            return extract_response(service().extract(text, tags))
        except ExtractionUnavailableError as error:
            raise ToolError(f"Technique extraction unavailable: {error}") from error

    return server


def main() -> None:
    create_server().run("stdio")


if __name__ == "__main__":
    main()
