import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pymupdf
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint

from .config import Settings
from .database import Database
from .routes import documents, review, sessions
from .services.document_service import DocumentService
from .services.field_service import FieldService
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

    @app.middleware("http")
    async def prevent_session_caching(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if request.url.path == "/sessions" or request.url.path.startswith("/sessions/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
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
    return app


app = create_app()
