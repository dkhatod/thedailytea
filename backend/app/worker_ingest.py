from __future__ import annotations

import time
import uuid
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.connections import ProviderApp
from app.fetch.render import RenderService
from app.plugins.host import LoadedPlugin
from app.worker_jobs import _Job
from app.worker_telemetry import JobTelemetry

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder


async def _run_ingest(
    session_factory: async_sessionmaker,
    session: AsyncSession,
    job: _Job,
    user_id: uuid.UUID,
    wid: str,
    now: datetime,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    lead: timedelta,
    secrets_key: str | None,
    attempt: int,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
) -> None:
    from app import worker as worker_module
    from app.services.jobs import finish_job

    rec = JobTelemetry(telemetry, job.id)
    started = time.monotonic()
    if job.source_id is not None:
        await worker_module._fetch_one(
            session_factory,
            user_id,
            job.source_id,
            plugins,
            http,
            secrets_key,
            render,
            provider_apps,
            fence=(job.id, wid, attempt),
            on_source=rec.source,
            on_stage=rec.source_stage,
        )
    else:
        await worker_module._refresh(
            session_factory,
            user_id,
            job.profile_id,
            plugins,
            http,
            None if job.trigger == "manual" else now - lead,
            secrets_key,
            render,
            provider_apps,
            fence=(job.id, wid, attempt),
            on_source=rec.source,
            on_stage=rec.source_stage,
        )
    if job.trigger == "schedule":
        stage = time.monotonic()
        await worker_module.pay_background(session, user_id=user_id, http=http)
        rec.stage("pictures", stage, "ok")
    finished = await finish_job(
        session,
        job.id,
        ok=True,
        worker=wid,
        user_id=user_id,
        attempt=attempt,
        now=now,
    )
    rec.stage("job", started, "ok" if finished else "failed")
    if not finished:
        worker_module.logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})
