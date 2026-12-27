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
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import db
from app.api.v1.account import router as account_router
from app.api.v1.appearance_prefs import router as appearance_prefs_router
from app.api.v1.auth import router as auth_router
from app.api.v1.connections import router as connections_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.editions import router as editions_router
from app.api.v1.fetch_policy import router as fetch_policy_router
from app.api.v1.highlights import router as highlights_router
from app.api.v1.instance import router as instance_router
from app.api.v1.item_search import router as item_search_router
from app.api.v1.item_versions import router as item_versions_router
from app.api.v1.music_follows import router as music_follows_router
from app.api.v1.notebook_prefs import router as notebook_prefs_router
from app.api.v1.notes import router as notes_router
from app.api.v1.onboarding import router as onboarding_router
from app.api.v1.paper_desks import router as paper_desks_router
from app.api.v1.paper_library import router as paper_library_router
from app.api.v1.paper_sections import router as paper_sections_router
from app.api.v1.plugins import router as plugins_router
from app.api.v1.reader import router as reader_router
from app.api.v1.reads import router as reads_router
from app.api.v1.recipes import router as recipes_router
from app.api.v1.schedules import router as schedules_router
from app.api.v1.source_preview import router as source_preview_router
from app.api.v1.sources import router as sources_router
from app.api.v1.weather_prefs import router as weather_prefs_router
from app.config import Settings, load_settings
from app.core.auth.touch import SessionToucher
from app.fetch.client import PROVIDER_API, build_client
from app.health_support import script_heads
from app.http_compression import install_http_compression
from app.http_telemetry import enable_if_configured
from app.log_redaction import redact
from app.logging_utils import safe_exception
from app.openapi_contract import install_openapi_contract
from app.platform.errors import install_error_handlers
from app.request_ids import install_request_ids, request_id_var
from app.schemas.health import ReadyzResponse
from app.services.clock import SYSTEM_CLOCK, Clock
from app.services.musicbrainz import MusicBrainzPacer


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


def create_app(settings: Settings | None = None, *, clock: Clock | None = None) -> FastAPI:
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
    app.state.clock = clock or SYSTEM_CLOCK
    app.state.settings = settings
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.provider_http_factory = lambda: build_client(timeout_s=15.0, scope=PROVIDER_API)
    app.state.musicbrainz_http_factory = lambda: build_client(timeout_s=15.0, scope=PROVIDER_API)
    app.state.musicbrainz_pacer = MusicBrainzPacer()
    # The off-path session touch (TASK-DK0064): one shared scheduler, and a
    # set keeping the fire-and-forget tasks alive until they finish.
    app.state.session_toucher = SessionToucher()
    app.state.background_tasks = set()
    install_error_handlers(app)
    install_openapi_contract(app)
    install_http_compression(app)
    enable_if_configured(app, engine, settings)
    install_request_ids(app)
    app.include_router(auth_router)
    app.include_router(account_router)
    app.include_router(appearance_prefs_router)
    app.include_router(weather_prefs_router)
    app.include_router(sources_router)
    app.include_router(source_preview_router)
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
    app.include_router(music_follows_router)
    app.include_router(fetch_policy_router)
    app.include_router(discovery_router)
    app.include_router(paper_sections_router)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get(
        "/readyz",
        response_model=ReadyzResponse,
        responses={503: {"model": ReadyzResponse}},
    )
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
                heads = script_heads(REPO_ROOT)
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
    app = create_app()
    uvicorn.run(app, host=app.state.settings.api_host, port=8000)


if __name__ == "__main__":
    main()
