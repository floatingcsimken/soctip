"""REST API for the web UI.

Run: uvicorn app.api.main:app --reload   (from backend/, Neo4j running)
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request

from app.api.convert import analysis_response, explain_response, extract_response, technique_out
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ExplainResponse,
    ExtractRequest,
    ExtractResponse,
    TacticOut,
    TechniqueOut,
)
from app.db import get_driver
from app.service import (
    AnalysisService,
    ExplanationUnavailableError,
    ExtractionUnavailableError,
    UnknownTechniquesError,
)


def load_from_neo4j() -> AnalysisService:
    with get_driver() as driver:
        return AnalysisService.from_neo4j(driver)


def create_app(load_service: Callable[[], AnalysisService] = load_from_neo4j) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.service = load_service()
        yield

    app = FastAPI(title="SOC TIP", lifespan=lifespan)

    def service(request: Request) -> AnalysisService:
        return request.app.state.service

    def observed_of(body: AnalyzeRequest) -> dict[str, float]:
        return {o.technique_id.strip().upper(): o.confidence for o in body.observed}

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/platforms")
    def platforms(request: Request) -> list[str]:
        return service(request).platforms()

    @app.get("/api/tactics")
    def tactics(request: Request) -> list[TacticOut]:
        return [TacticOut(id=t.id, name=t.name, order=t.order) for t in service(request).tactics]

    @app.get("/api/techniques")
    def techniques(
        request: Request, q: str = Query(min_length=1), limit: int = Query(20, ge=1, le=100)
    ) -> list[TechniqueOut]:
        return [technique_out(info) for info in service(request).search_techniques(q, limit)]

    @app.post("/api/extract")
    def extract(request: Request, body: ExtractRequest) -> ExtractResponse:
        try:
            return extract_response(service(request).extract(body.text))
        except ExtractionUnavailableError as error:
            raise HTTPException(503, f"Technique extraction unavailable: {error}") from error

    @app.post("/api/explain")
    def explain(request: Request, body: AnalyzeRequest) -> ExplainResponse:
        try:
            return explain_response(service(request).explain(observed_of(body), body.platforms or None))
        except UnknownTechniquesError as error:
            raise HTTPException(422, {"unknown_techniques": error.technique_ids}) from error
        except ExplanationUnavailableError as error:
            raise HTTPException(503, f"Explanation unavailable: {error}") from error

    @app.post("/api/analyze")
    def analyze(request: Request, body: AnalyzeRequest) -> AnalyzeResponse:
        svc, observed = service(request), observed_of(body)
        try:
            result = svc.analyze(observed, body.platforms or None)
        except UnknownTechniquesError as error:
            raise HTTPException(422, {"unknown_techniques": error.technique_ids}) from error
        return analysis_response(svc, observed, result)

    return app


app = create_app()
