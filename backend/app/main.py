"""FastAPI entry point (docs/ARCHITECTURE.md §5, §10, §13).

The browser talks only to SvelteKit; this app is on the internal network.
`/healthz` is liveness; `/readyz` is readiness (DB round-trip + migration
head). Both are unauthenticated (§10).

Logging is structured JSON with a request ID on every line. The redaction
filter is attached at the root logger, so a secret that reaches `logger.info`
is masked before it can reach any handler — §13: no secret/content logging.
"""

from __future__ import annotations

import json
import logging
import secrets
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import db
from app.api.errors import install_error_handlers
from app.api.v1.account import router as account_router
from app.api.v1.appearance_prefs import router as appearance_prefs_router
from app.api.v1.auth import router as auth_router
from app.api.v1.connections import router as connections_router
from app.api.v1.editions import router as editions_router
from app.api.v1.highlights import router as highlights_router
from app.api.v1.instance import router as instance_router
from app.api.v1.item_search import router as item_search_router
from app.api.v1.item_versions import router as item_versions_router
from app.api.v1.layouts import router as layouts_router
from app.api.v1.notebook_prefs import router as notebook_prefs_router
from app.api.v1.notes import router as notes_router
from app.api.v1.onboarding import router as onboarding_router
from app.api.v1.paper_desks import router as paper_desks_router
from app.api.v1.paper_library import router as paper_library_router
from app.api.v1.plugins import router as plugins_router
from app.api.v1.reader import router as reader_router
from app.api.v1.reads import router as reads_router
from app.api.v1.recipes import router as recipes_router
from app.api.v1.schedules import router as schedules_router
from app.api.v1.sources import router as sources_router
from app.api.v1.weather_prefs import router as weather_prefs_router
from app.config import Settings, load_settings
from app.core.auth.touch import SessionToucher
from app.fetch import build_client
from app.http_compression import install_http_compression
from app.http_telemetry import enable_if_configured
from app.log_redaction import redact
from app.logging_utils import safe_exception
from app.migrations import alembic_config

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class _RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, object] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "msg": redact(record.getMessage()),
        }
        for key in ("job_id", "job_kind", "stage", "outcome", "duration_ms", "exception"):
            if key in record.__dict__:
                data[key] = record.__dict__[key]
        if record.exc_info and record.exc_info[1]:
            data["exception"] = safe_exception(record.exc_info[1])
        return json.dumps(data)


def setup_logging() -> None:
    """Attach JSON formatter + redaction filter to the root logger.

    Attaching at the root is the "never bypassed" half of §13: handlers on
    child loggers propagate records here after this filter has run.
    """
    root = logging.getLogger()
    has_json_handler = any(
        isinstance(getattr(h, "formatter", None), _JsonFormatter) for h in root.handlers
    )
    if not has_json_handler:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        handler.addFilter(_RedactionFilter())
        root.addHandler(handler)
    for handler in root.handlers:
        if not any(filter.__class__.__name__ == "_RedactionFilter" for filter in handler.filters):
            handler.addFilter(_RedactionFilter())
    root.setLevel(logging.INFO)


def _script_heads(root: Path) -> list[str]:
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(alembic_config(root)).get_heads()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    setup_logging()
    engine = db.create_async_engine_from_settings(settings)
    logger = logging.getLogger("app.main")
    REPO_ROOT = Path(__file__).resolve().parents[2]

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            yield
        finally:
            await engine.dispose()
    app = FastAPI(lifespan=lifespan)
    app.state.engine = engine
    app.state.settings = settings
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    # The client for calls to a provider's account service (the sign-in code
    # exchange). The shared fetch layer and its guard; tests swap in a fake.
    app.state.provider_http_factory = lambda: build_client(timeout_s=15.0)
    # The off-path session touch (TASK-DK0064): one shared scheduler, and a
    # set keeping the fire-and-forget tasks alive until they finish.
    app.state.session_toucher = SessionToucher()
    app.state.background_tasks = set()
    install_error_handlers(app)
    install_http_compression(app)
    enable_if_configured(app, engine, settings)
    app.include_router(auth_router)
    app.include_router(account_router)
    app.include_router(appearance_prefs_router)
    app.include_router(weather_prefs_router)
    app.include_router(sources_router)
    app.include_router(paper_library_router)
    app.include_router(connections_router)
    app.include_router(instance_router)
    app.include_router(editions_router)
    app.include_router(onboarding_router)
    app.include_router(plugins_router)
    app.include_router(recipes_router)
    app.include_router(reader_router)
    app.include_router(notebook_prefs_router)
    app.include_router(highlights_router)
    app.include_router(item_versions_router)
    app.include_router(item_search_router)
    app.include_router(notes_router)
    app.include_router(reads_router)
    app.include_router(schedules_router)
    app.include_router(paper_desks_router)
    app.include_router(layouts_router)

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or secrets.token_hex(16)
        token = request_id_var.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        database = False
        current_head: str | None = None
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                row = await conn.execute(text("SELECT version_num FROM alembic_version"))
                current_head = row.scalar_one_or_none()
            database = True
        except Exception:
            logger.info("readyz: database unreachable")
        status = "ok" if database else "degraded"
        if database:
            try:
                heads = _script_heads(REPO_ROOT)
                if current_head not in heads:
                    status = "degraded"
                    logger.info(
                        "readyz: migration head mismatch: %r not in %r", current_head, heads
                    )
            except Exception:
                logger.info("readyz: could not read alembic script directory")

        body = {"database": database, "migration_head": current_head, "status": status}
        return JSONResponse(body, status_code=200 if status == "ok" else 503)

    return app


def main() -> None:
    import os

    import uvicorn

    app = create_app()
    # 127.0.0.1 by default: the API is on the internal network (§5) and SvelteKit
    # proxies to it. Containers set TDT_API_HOST=0.0.0.0 deliberately.
    host = os.environ.get("TDT_API_HOST", "127.0.0.1")
    uvicorn.run(app, host=host, port=8000)


if __name__ == "__main__":
    main()
