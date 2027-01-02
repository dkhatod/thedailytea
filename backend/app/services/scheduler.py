"""The scheduler tick: papers composed at the times their owners chose.

docs/composition-engine.md §1 and §7, docs/user-flows.md §2a, decision 6 (Postgres
as queue and scheduler; catch up once). TASK-U0003.

`schedule_due` runs once per worker tick under the one owned SchedulerPolicy. For
every live paper whose `next_compose_at - policy.lead <= now`:

- **On time.** Enqueue an `ingest` job at `slot - lead` (never before now)
  and a `compose` job at the slot with `trigger=schedule`. Compose does not
  wait for ingest: it runs at the slot with what the pool holds.
- **Missed** (the slot passed the policy grace ago, so the worker was down).
  Enqueue ONE ingest and ONE `catchup` compose now. Every other missed slot is
  dropped: there is no backfill.
- Either way, `next_compose_at` moves to the first slot strictly after the later
  of the slot and now, in the same transaction as the enqueue. `FOR UPDATE SKIP
  LOCKED` on the paper row means two workers never schedule one slot twice.

The scheduler alone owns `next_compose_at`. A manual compose does not move it.
The compose job carries the paper's timezone snapshot transiently so a claimed
pair can finish under its captured facts after an account zone edit.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Mapping
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.scheduler_policy import DEFAULT_POLICY, SchedulerPolicy
from app.curated.contracts.schedule import compute_next_compose_at
from app.services.jobs import COMPOSE, INGEST, JobEnqueue, enqueue_many

logger = logging.getLogger("app.services.scheduler")

# Papers scheduled per tick. The rest wait for the next tick, so one slow
# sweep cannot starve the claim loop.
BATCH = 200


def _zone(schedule: object) -> str | None:
    if isinstance(schedule, Mapping):
        zone = schedule.get("timezone")
        return zone if isinstance(zone, str) else None
    return None


async def schedule_due(
    session: AsyncSession, *, now: datetime, policy: SchedulerPolicy = DEFAULT_POLICY
) -> int:
    """Enqueue the jobs for every due paper; returns how many were scheduled."""
    rows = await session.execute(
        text(
            "SELECT p.id, p.user_id, p.schedule, p.next_compose_at"
            " FROM papers p JOIN users u ON u.id = p.user_id"
            " WHERE p.archived_at IS NULL AND u.disabled_at IS NULL"
            " AND p.next_compose_at IS NOT NULL AND p.next_compose_at <= :horizon"
            " ORDER BY p.next_compose_at, p.id LIMIT :batch"
            " FOR UPDATE OF p SKIP LOCKED"
        ),
        {"horizon": now + policy.lead, "batch": BATCH},
    )
    updates: list[tuple[uuid.UUID, uuid.UUID, datetime | None]] = []
    jobs: list[JobEnqueue] = []
    scheduled = 0
    for record in rows.mappings().all():
        profile_id: uuid.UUID = record["id"]
        user_id: uuid.UUID = record["user_id"]
        slot: datetime = record["next_compose_at"]
        following = compute_next_compose_at(record["schedule"], max(slot, now))
        updates.append((profile_id, user_id, following))
        if following is None:
            continue
        missed = not policy.is_on_time(slot, now)
        trigger = "catchup" if missed else "schedule"
        compose_at = now if missed else max(slot, now)
        key = slot.isoformat()
        jobs.append(
            JobEnqueue(
                kind=INGEST,
                user_id=user_id,
                profile_id=profile_id,
                slot=key,
                run_at=now if missed else max(slot - policy.lead, now),
            )
        )
        jobs.append(
            JobEnqueue(
                kind=COMPOSE,
                user_id=user_id,
                profile_id=profile_id,
                slot=key,
                run_at=compose_at,
                payload={
                    "trigger": trigger,
                    "slot": key,
                    "timezone": _zone(record["schedule"]),
                },
            )
        )
        scheduled += 1
    await _set_next_many(session, updates)
    await enqueue_many(session, jobs)
    if scheduled:
        logger.info("scheduler: %d paper(s) scheduled", scheduled)
    return scheduled


async def _set_next_many(
    session: AsyncSession,
    updates: list[tuple[uuid.UUID, uuid.UUID, datetime | None]],
) -> None:
    if not updates:
        return
    ids, users, slots = zip(*updates, strict=True)
    await session.execute(
        text(
            "UPDATE papers SET next_compose_at = v.slot"
            " FROM unnest(CAST(:ids AS uuid[]), CAST(:users AS uuid[]),"
            " CAST(:slots AS timestamptz[])) AS v(id, user_id, slot)"
            " WHERE papers.id = v.id AND papers.user_id = v.user_id"
        ),
        {"ids": list(ids), "users": list(users), "slots": list(slots)},
    )
