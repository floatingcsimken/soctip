"""REST API for the web UI.

Run: uvicorn app.api.main:app --reload   (from backend/, Neo4j running)
"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import queue
import threading
import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import StreamingResponse

from app import cancellation
from app.api.convert import analysis_response, extract_response, observed_confidences, technique_out
from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ExtractEvent,
    ExtractRequest,
    EnvironmentItemOut,
    ExtractResponse,
    ModelOut,
    TacticOut,
    TechniqueOut,
)
from app.cancellation import Cancelled, CancelToken
from app.config import settings
from app.db import get_driver
from app.environment import CATALOG, UnknownEnvironmentError
from app.environment import resolve as resolve_environment
from app.logging_config import new_request_id, request_id, setup_logging
from app.service import (
    AnalysisService,
    ExtractionUnavailableError,
    UnknownModelError,
    UnknownTechniquesError,
)

log = logging.getLogger(__name__)

EVENT_POLL_SECONDS = 0.05  # how often the stream looks for a new extraction event
DISCONNECT_CHECK_SECONDS = 0.5  # how often it asks whether the client is still there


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

    @app.get("/api/models")
    def models(request: Request) -> list[ModelOut]:
        """The chat models for the extraction: the local one first, then the cloud ones."""
        return [
            ModelOut(id=o.id, label=o.label, cloud=o.cloud, available=o.available, reason=o.reason)
            for o in service(request).models()
        ]

    @app.get("/api/environments")
    def environments() -> list[EnvironmentItemOut]:
        """The environment catalog: products and systems, with their ATT&CK platforms."""
        return [
            EnvironmentItemOut(id=i.id, label=i.label, group=i.group, platforms=list(i.platforms)) for i in CATALOG
        ]

    def check_environment(ids: list[str]) -> None:
        try:
            resolve_environment(ids)
        except UnknownEnvironmentError as error:
            raise HTTPException(422, {"unknown_environment": error.ids}) from error

    def check_model(svc: AnalysisService, body: ExtractRequest) -> None:
        """Before any work starts: an unknown model or environment is a bad request, an
        unusable model 503."""
        check_environment(body.environment)
        if not body.text.strip():
            return  # tags alone need no model
        try:
            svc.model_option(body.model)
        except UnknownModelError as error:
            raise HTTPException(422, str(error)) from error
        except ExtractionUnavailableError as error:
            raise HTTPException(503, f"Technique extraction unavailable: {error}") from error

    @app.post("/api/extract")
    def extract(request: Request, body: ExtractRequest) -> ExtractResponse:
        """For scripts: the UI uses /api/extract/stream. This one cannot be stopped - a
        closed connection does not cancel it - so a request holds the model until done."""
        svc = service(request)
        check_model(svc, body)
        try:
            return extract_response(
                svc.extract(body.text, body.tags, model=body.model, environment=body.environment)
            )
        except ExtractionUnavailableError as error:
            raise HTTPException(503, f"Technique extraction unavailable: {error}") from error

    @app.post("/api/extract/stream")
    def extract_stream(request: Request, body: ExtractRequest) -> StreamingResponse:
        """The same as /api/extract, as newline-delimited JSON: one {"stage": ...} line
        when each step starts (30-70 s with the local model), then {"result": ...}
        or {"error": ...}."""
        svc = service(request)
        check_model(svc, body)
        events: queue.Queue[ExtractEvent | None] = queue.Queue()
        # Cancelled when the client goes away: the "Stop" button aborts the request, and
        # so does closing the page. The thread then stops at the next check
        token = CancelToken()

        def run() -> None:
            cancellation.current.set(token)
            started = time.perf_counter()
            try:
                result = svc.extract(
                    body.text,
                    body.tags,
                    lambda stage: events.put(ExtractEvent(stage=stage)),
                    model=body.model,
                    environment=body.environment,
                )
                events.put(ExtractEvent(result=extract_response(result)))
            except Cancelled:
                log.info("Extraction stopped by the client after %.1f s", time.perf_counter() - started)
            except ExtractionUnavailableError as error:
                log.warning("Extraction unavailable: %s", error)
                events.put(ExtractEvent(error=f"Technique extraction unavailable: {error}"))
            except Exception:
                # Without this the thread would die silently and the client would wait
                log.exception("Extraction failed")
                events.put(ExtractEvent(error="Technique extraction failed, see the backend log"))
            finally:
                events.put(None)

        async def lines() -> AsyncIterator[str]:
            # Polled instead of a blocking get: a request cancelled by a disconnect then
            # stops here, and the finally block stops the thread. Whether the server
            # notices a disconnect by itself depends on the ASGI version, so it is also
            # asked directly
            checked = time.monotonic()
            try:
                while True:
                    try:
                        event = events.get_nowait()
                    except queue.Empty:
                        if time.monotonic() - checked >= DISCONNECT_CHECK_SECONDS:
                            checked = time.monotonic()
                            if await request.is_disconnected():
                                log.info("Client disconnected: stopping the extraction")
                                return
                        await asyncio.sleep(EVENT_POLL_SECONDS)
                        continue
                    if event is None:
                        return
                    yield event.model_dump_json(exclude_none=True) + "\n"
            finally:
                token.cancel()  # no effect on an extraction that has finished

        # The thread keeps the request ID, so its log lines belong to this request
        context = contextvars.copy_context()
        threading.Thread(target=context.run, args=(run,), daemon=True).start()
        return StreamingResponse(lines(), media_type="application/x-ndjson")

    @app.post("/api/analyze")
    def analyze(request: Request, body: AnalyzeRequest) -> AnalyzeResponse:
        svc, observed = service(request), observed_confidences(body.observed)
        check_environment(body.environment)
        try:
            result = svc.analyze(observed, environment=body.environment)
        except UnknownTechniquesError as error:
            raise HTTPException(422, {"unknown_techniques": error.technique_ids}) from error
        return analysis_response(svc, observed, result)

    return app


app = create_app(log_dir=settings.log_dir)
