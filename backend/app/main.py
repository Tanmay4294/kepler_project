import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import pymupdf
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint

from .config import Settings
from .database import Database
from .rate_limit import RateLimitMiddleware
from .routes import documents, review, sessions, verification
from .rules.rulepack import RulepackUnavailable, load_rulepack
from .services.document_service import DocumentService
from .services.field_service import FieldService
from .services.rule_service import RuleService
from .services.session_service import SessionService


logger = logging.getLogger(__name__)
NAME = "FormGuard API"
VERSION = "0.1.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    database = Database(settings.database_path)
    session_service = SessionService(database, settings.storage_dir, settings.session_ttl_seconds)
    document_service = DocumentService(session_service, settings.tesseract_cmd)
    field_service = FieldService(session_service)
    rulepack = None
    rulepack_error = None
    try:
        rulepack = load_rulepack(settings.rulepack_path)
    except RulepackUnavailable as error:
        rulepack_error = str(error)
        logger.warning("Rulepack unavailable; verification will return 503")
    rule_service = RuleService(session_service, field_service, rulepack, rulepack_error)

    def clean_storage() -> None:
        try:
            session_service.cleanup_expired()
            document_service.cleanup_orphans()
        except (OSError, sqlite3.Error):
            logger.warning("Storage cleanup will retry after a local storage error")

    async def cleanup_loop(stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=settings.cleanup_interval_seconds)
            except TimeoutError:
                await run_in_threadpool(clean_storage)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Native parser diagnostics can include data derived from uploaded files.
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        database.initialize()
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        await run_in_threadpool(clean_storage)
        await run_in_threadpool(document_service.backfill_fields)
        stop = asyncio.Event()
        task = asyncio.create_task(cleanup_loop(stop))
        try:
            yield
        finally:
            stop.set()
            await task

    app = FastAPI(title=NAME, version=VERSION, lifespan=lifespan)
    app.state.sessions = session_service
    app.state.documents = document_service
    app.state.fields = field_service
    app.state.rulepack = rulepack
    app.state.rules = rule_service

    @app.middleware("http")
    async def prevent_session_caching(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        path = request.url.path
        if path == "/sessions" or path.startswith("/sessions/"):
            response.headers["Cache-Control"] = "no-store"
            parts = path.split("/")
            session_id = None
            if response.status_code < 400 and len(parts) >= 3:
                try:
                    session_id = UUID(parts[2])
                except ValueError:
                    session_id = None
            if session_id is not None:
                revision = session_service.revision(session_id)
                if revision is not None:
                    response.headers.setdefault("X-FormGuard-Input-Revision", str(revision))
                if request.method == "GET" and len(parts) == 3 and rulepack is not None:
                    response.headers.setdefault("X-FormGuard-Rulepack-Version", rulepack.version)
                    deadline_revision = rulepack.deadline_revision()
                    if deadline_revision:
                        response.headers.setdefault("X-FormGuard-Deadline-Revision", deadline_revision)
        return response

    app.add_middleware(
        RateLimitMiddleware,
        enabled=settings.rate_limit_enabled,
        trust_proxy_headers=settings.trust_proxy_headers,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=[
            "X-FormGuard-Input-Revision", "X-FormGuard-Rulepack-Version",
            "X-FormGuard-Deadline-Revision",
        ],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Invalid request parameters"}, status_code=422)

    @app.exception_handler(OSError)
    @app.exception_handler(sqlite3.Error)
    async def storage_error(_: Request, __: Exception) -> JSONResponse:
        logger.warning("Local storage operation failed")
        return JSONResponse({"detail": "Local storage is unavailable"}, status_code=503)

    @app.get("/")
    def root() -> dict[str, str]:
        return {"name": NAME, "version": VERSION, "docs": "/docs"}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(sessions.router)
    app.include_router(documents.router)
    app.include_router(review.router)
    app.include_router(verification.router)
    return app


app = create_app()
