"""REST API for the web UI.

Run: uvicorn app.api.main:app --reload   (from backend/, Neo4j running)
"""

from __future__ import annotations

import contextvars
import logging
import queue
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import StreamingResponse

from app.api.convert import analysis_response, extract_response, observed_confidences, technique_out
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ExtractEvent,
    ExtractRequest,
    ExtractResponse,
    TacticOut,
    TechniqueOut,
)
from app.config import settings
from app.db import get_driver
from app.logging_config import new_request_id, request_id, setup_logging
from app.service import AnalysisService, ExtractionUnavailableError, UnknownTechniquesError

log = logging.getLogger(__name__)


def load_from_neo4j() -> AnalysisService:
    with get_driver() as driver:
        return AnalysisService.from_neo4j(driver)


def create_app(
    load_service: Callable[[], AnalysisService] = load_from_neo4j,
    allowed_hosts: Sequence[str] = tuple(settings.allowed_hosts),
    log_dir: Path | None = None,  # None: console only (tests)
    log_level: str = settings.log_level,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Here, not at import: importing the module (tests) must not create a log file
        setup_logging(log_level, log_dir)
        started = time.perf_counter()
        log.info("Starting: loading data and models")
        app.state.service = load_service()
        log.info("Ready in %.1f s", time.perf_counter() - started)
        yield
        log.info("Shutting down")

    app = FastAPI(title="SOC TIP", lifespan=lifespan)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        token = request_id.set(new_request_id())
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("%s %s failed", request.method, request.url.path)
            raise
        else:
            # A streamed extraction is logged here when its first byte is ready; the
            # extraction logs its own end
            log.info(
                "%s %s -> %d in %.0f ms",
                request.method,
                request.url.path,
                response.status_code,
                (time.perf_counter() - started) * 1000,
            )
            return response
        finally:
            request_id.reset(token)

    # Requests with any other Host header get 400 (DNS rebinding protection).
    # Added last, so it runs first: rejected requests are not logged as served
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))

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
        svc = service(request)
        return [technique_out(info, svc.descriptions.get(info.id, "")) for info in svc.search_techniques(q, limit)]

    @app.get("/api/techniques/catalog")
    def technique_catalog(request: Request) -> list[TechniqueOut]:
        """Every technique without its description: the tag picker loads it once."""
        store = service(request).store
        return [technique_out(store.techniques[t]) for t in sorted(store.techniques)]

    @app.post("/api/extract")
    def extract(request: Request, body: ExtractRequest) -> ExtractResponse:
        try:
            return extract_response(service(request).extract(body.text, body.tags))
        except ExtractionUnavailableError as error:
            raise HTTPException(503, f"Technique extraction unavailable: {error}") from error

    @app.post("/api/extract/stream")
    def extract_stream(request: Request, body: ExtractRequest) -> StreamingResponse:
        """The same as /api/extract, as newline-delimited JSON: one {"stage": ...} line
        when each step starts (the extraction takes 30-70 s on CPU), then {"result": ...}
        or {"error": ...}."""
        svc = service(request)
        if svc.extractor is None and body.text.strip():  # tags alone need no model
            raise HTTPException(503, "Technique extraction unavailable: no embedding model")
        events: queue.Queue[ExtractEvent | None] = queue.Queue()

        def run() -> None:
            try:
                result = svc.extract(body.text, body.tags, lambda stage: events.put(ExtractEvent(stage=stage)))
                events.put(ExtractEvent(result=extract_response(result)))
            except ExtractionUnavailableError as error:
                log.warning("Extraction unavailable: %s", error)
                events.put(ExtractEvent(error=f"Technique extraction unavailable: {error}"))
            except Exception:
                # Without this the thread would die silently and the client would wait
                log.exception("Extraction failed")
                events.put(ExtractEvent(error="Technique extraction failed, see the backend log"))
            finally:
                events.put(None)

        def lines() -> Iterator[str]:
            while (event := events.get()) is not None:
                yield event.model_dump_json(exclude_none=True) + "\n"

        # The thread keeps the request ID, so its log lines belong to this request
        context = contextvars.copy_context()
        threading.Thread(target=context.run, args=(run,), daemon=True).start()
        return StreamingResponse(lines(), media_type="application/x-ndjson")

    @app.post("/api/analyze")
    def analyze(request: Request, body: AnalyzeRequest) -> AnalyzeResponse:
        svc, observed = service(request), observed_confidences(body.observed)
        try:
            result = svc.analyze(observed, body.platforms or None)
        except UnknownTechniquesError as error:
            raise HTTPException(422, {"unknown_techniques": error.technique_ids}) from error
        return analysis_response(svc, observed, result)

    return app


app = create_app(log_dir=settings.log_dir)
