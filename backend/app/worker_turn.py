"""Execute one committed job claim on its own session."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.connections import ProviderApp
from app.core.scheduler_policy import SchedulerPolicy
from app.fetch.render import RenderService
from app.plugins.host import LoadedPlugin
from app.services.job_claims import JobClaim
from app.services.jobs import INGEST, finish_job
from app.worker_jobs import _job

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

logger = logging.getLogger("app.worker")


async def execute_claim(
    session_factory: async_sessionmaker,
    claim: JobClaim,
    wid: str,
    now: datetime,
    *,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    policy: SchedulerPolicy,
    secrets_key: str | None,
    render: RenderService | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    telemetry: PerformanceRecorder | None,
) -> None:
    """Run this claim's job, commit its finish, and leave a crash to the reaper."""
    from app.worker import _run_compose, _run_ingest

    if claim.user_id is None or claim.kind is None:
        logger.warning("claimed job %s is missing its owner or kind", claim.id)
        return
    async with session_factory() as session:
        try:
            job = _job(claim.id, claim.kind, claim.payload)
        except (TypeError, ValueError, KeyError):
            logger.warning("job %s has an unparseable payload", claim.id)
            finished = await finish_job(
                session,
                claim.id,
                ok=False,
                worker=wid,
                user_id=claim.user_id,
                attempt=claim.attempt,
                now=now,
                error="bad_payload",
            )
            if not finished:
                logger.warning(
                    "job claim lost",
                    extra={"job_id": claim.id, "attempt": claim.attempt},
                )
            await session.commit()
            return
        if job.kind == INGEST:
            await _run_ingest(
                session_factory,
                session,
                job,
                claim.user_id,
                wid,
                now,
                plugins,
                http,
                policy.lead,
                secrets_key,
                claim.attempt,
                render,
                provider_apps,
                telemetry=telemetry,
            )
        else:
            await _run_compose(
                session_factory,
                session,
                job,
                claim.user_id,
                wid,
                now,
                plugins,
                http,
                policy.lead,
                secrets_key,
                claim.attempt,
                render,
                provider_apps,
                telemetry=telemetry,
                policy=policy,
            )
        await session.commit()
