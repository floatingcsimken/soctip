"""REST API for the web UI.

Run: uvicorn app.api.main:app --reload   (from backend/, Neo4j running)
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request

from app.analysis.patterns import TechniqueInfo
from app.analysis.ranking import Candidate
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CandidateOut,
    MitigationOut,
    PatternRef,
    SimilarPatternOut,
    TacticOut,
    TechniqueOut,
)
from app.db import get_driver
from app.service import AnalysisService, UnknownTechniquesError


def _load_from_neo4j() -> AnalysisService:
    with get_driver() as driver:
        return AnalysisService.from_neo4j(driver)


def create_app(load_service: Callable[[], AnalysisService] = _load_from_neo4j) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.service = load_service()
        yield

    app = FastAPI(title="SOC TIP", lifespan=lifespan)

    def service(request: Request) -> AnalysisService:
        return request.app.state.service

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
        return [_technique_out(info) for info in service(request).search_techniques(q, limit)]

    @app.post("/api/analyze")
    def analyze(request: Request, body: AnalyzeRequest) -> AnalyzeResponse:
        svc = service(request)
        observed = {o.technique_id.strip().upper(): o.confidence for o in body.observed}
        try:
            result = svc.analyze(observed, body.platforms or None)
        except UnknownTechniquesError as error:
            raise HTTPException(422, {"unknown_techniques": error.technique_ids}) from error

        def candidate_out(c: Candidate) -> CandidateOut:
            return CandidateOut(
                technique_id=c.technique_id,
                name=c.name,
                probability=c.probability,
                lift=c.lift,
                phase=c.phase,
                tactic_orders=list(svc.store.techniques[c.technique_id].tactic_orders),
                supporting_patterns=[
                    PatternRef(id=p, name=svc.pattern_names.get(p, p)) for p in c.supporting_patterns
                ],
            )

        return AnalyzeResponse(
            similar_patterns=[
                SimilarPatternOut(
                    id=m.pattern.id,
                    name=m.pattern.name,
                    kind=m.pattern.kind,
                    similarity=m.similarity,
                    shared_techniques=list(m.shared_techniques),
                )
                for m in result.similar_patterns
            ],
            next_steps=[candidate_out(c) for c in result.next_steps],
            missed_steps=[candidate_out(c) for c in result.missed_steps],
            mitigations=[
                MitigationOut(
                    id=s.mitigation.id,
                    name=s.mitigation.name,
                    description=s.mitigation.description,
                    coverage=s.coverage,
                    covered_techniques=list(s.covered_techniques),
                )
                for s in result.mitigations
            ],
        )

    return app


def _technique_out(info: TechniqueInfo) -> TechniqueOut:
    return TechniqueOut(
        id=info.id,
        name=info.name,
        parent=info.parent,
        tactic_orders=list(info.tactic_orders),
        platforms=list(info.platforms),
    )


app = create_app()
