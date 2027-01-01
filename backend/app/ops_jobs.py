from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.config import Settings

SessionFactory = Callable[[Settings], tuple[AsyncEngine, async_sessionmaker[AsyncSession]]]


def _json_default(value: object) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


async def jobs_health(settings: Settings, session_factory: SessionFactory) -> int:
    from app.services.clock import resolve_now
    from app.services.worker_health import job_queue_health

    engine, factory = session_factory(settings)
    try:
        async with factory() as session:
            snapshot = await job_queue_health(session, now=resolve_now(None))
        body = {
            "as_of": snapshot.as_of,
            "worker_alive": snapshot.worker_alive,
            "worker_last_beat_at": snapshot.worker_last_beat_at,
            "pending_by_kind": snapshot.pending_by_kind,
            "running_by_kind": snapshot.running_by_kind,
            "oldest_pending_age_seconds": snapshot.oldest_pending_age_seconds,
            "stale_running": snapshot.stale_running,
            "failed_24h_by_code": snapshot.failed_24h_by_code,
            "dead_24h_by_code": snapshot.dead_24h_by_code,
            "expired_job_requests": snapshot.expired_job_requests,
        }
        sys.stdout.write(json.dumps(body, sort_keys=True, default=_json_default) + "\n")
        return 0
    finally:
        await engine.dispose()
