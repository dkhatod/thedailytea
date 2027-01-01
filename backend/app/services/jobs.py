"""Job queue operations (docs/schema.md §3.5; TASK-DK0003).

Queue operations, all scoped by `user_id` (docs/data-model.md invariants); claims live
in `app.services.job_claims`, and completion/retry disposition lives in
`app.services.job_completion`.

- `enqueue` (and `enqueue_compose`) — idempotent per dedupe key: the partial unique index
  `jobs_dedupe_active_uq` allows at most one active (pending/running) job per
  key, and the `ON CONFLICT` branch returns the existing job instead of
  failing.
- `finish_job` — fenced completion with bounded retry, permanent failure or dead.
- `reap_stale_running` — a worker that died mid-job leaves its job `running`;
  past the timeout the job goes back to `pending` or `dead` under the retry policy.

None of these commit: the caller owns the transaction (the worker commits the
claim before running the job, so a crash leaves a recoverable `running` row).
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.job_completion import STALE_REAP_BATCH as STALE_REAP_BATCH
from app.services.job_completion import STALE_RUNNING_TIMEOUT as STALE_RUNNING_TIMEOUT
from app.services.job_completion import finish_job as finish_job
from app.services.job_completion import reap_stale_running as reap_stale_running
from app.services.job_enqueue import COMPOSE as COMPOSE
from app.services.job_enqueue import INGEST as INGEST
from app.services.job_enqueue import JobEnqueue as JobEnqueue
from app.services.job_enqueue import enqueue as enqueue
from app.services.job_enqueue import enqueue_compose as enqueue_compose
from app.services.job_enqueue import enqueue_many as enqueue_many
from app.services.job_failures import error_json as error_json


async def job_state(session: AsyncSession, job_id: int, *, user_id: uuid.UUID) -> str | None:
    """A job's state, or `None` if it is not this user's."""
    row = await session.execute(
        text("SELECT state FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user_id},
    )
    return row.scalar_one_or_none()
