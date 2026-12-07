import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import agents, auth, documents, extraction, generation, health
from app.core import database
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.services.agents import service as agent_service

logger = logging.getLogger("app.request")

STATIC_DIR = Path(__file__).parent / "static"


class RevalidatedStaticFiles(StaticFiles):
    """Static files that browsers must revalidate on every load.

    File names carry no version hash, so without this browsers keep serving old
    JS/CSS after a deploy. `no-cache` still lets them reuse their copy when the
    server answers 304 Not Modified (ETag/Last-Modified), so repeat loads stay cheap.
    """

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Agent tasks run inside this process, so any still active now died with the old one.
    try:
        with database.SessionLocal() as db:
            interrupted = agent_service.fail_interrupted_tasks(db)
        if interrupted:
            logger.warning("Marked interrupted agent tasks as failed", extra={"count": interrupted})
    except Exception:
        logger.exception("Could not recover interrupted agent tasks")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": int((time.monotonic() - started) * 1000),
            },
        )
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        content: dict = {"detail": exc.message, "code": exc.code}
        if exc.errors:
            content["errors"] = exc.errors
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error", extra={"path": request.url.path})
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    app.include_router(health.router)
    app.include_router(auth.router)
    # Registered before `documents` so /documents/generated is not parsed as /documents/{id}.
    app.include_router(generation.router)
    app.include_router(documents.router)
    app.include_router(extraction.router)
    app.include_router(agents.router)

    # Web interface (plain HTML/JS, no build step). The API stays at the root paths.
    app.mount("/app", RevalidatedStaticFiles(directory=STATIC_DIR, html=True), name="frontend")

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/app/")

    return app


app = create_app()
