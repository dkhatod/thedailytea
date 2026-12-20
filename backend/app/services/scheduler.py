"""The scheduler tick: papers composed at the times their owners chose.

docs/composition-engine.md §1 and §7, docs/user-flows.md §2a, decision 6 (Postgres
as queue and scheduler; catch up once). TASK-U0003.

`schedule_due` runs once per worker tick. For every live paper whose
`next_compose_at - lead <= now`:

- **On time.** Enqueue an `ingest` job at `slot - lead` (never before now)
  and a `compose` job at the slot with `trigger=schedule`. Compose does not
  wait for ingest: it runs at the slot with what the pool holds.
- **Missed** (the slot passed more than `catchup_grace` ago, so the worker
  was down). Enqueue ONE ingest and ONE `catchup` compose now. Every other
  missed slot is dropped: there is no backfill.
- Either way, `next_compose_at` moves to the first slot after the later of
  the slot and now, in the same transaction as the enqueue. `FOR UPDATE SKIP
  LOCKED` on the paper row means two workers never schedule one slot twice.

The scheduler alone owns `next_compose_at`. A manual compose does not move it.

This is a system sweep over every user's papers, like the job reaper in
`app.services.jobs`; each job it writes is scoped by the paper's `user_id`.
The caller owns the transaction.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schedule import compute_next_compose_at
from app.services.jobs import COMPOSE, INGEST, enqueue

logger = logging.getLogger("app.services.scheduler")

# A slot seen this soon after it passed is scheduler latency, not downtime.
# Also stops a zero lead time from making every edition "late".
MIN_CATCHUP_GRACE = timedelta(minutes=5)

# Papers scheduled per tick. The rest wait for the next tick, so one slow
# sweep cannot starve the claim loop.
BATCH = 200


def catchup_grace(lead: timedelta) -> timedelta:
    """How late a slot may start and still count as on time."""
    return max(lead, MIN_CATCHUP_GRACE)


def effective_trigger(
    trigger: str, *, slot: datetime | None, now: datetime, lead: timedelta
) -> str:
    """The edition's trigger when its compose starts at `now`.

    A scheduled compose that starts more than the grace after its slot is a
    catch-up: the masthead must not claim a 09:00 edition was the 07:00 one.
    """
    if trigger == "schedule" and slot is not None and now - slot > catchup_grace(lead):
        return "catchup"
    return trigger


async def schedule_due(session: AsyncSession, *, now: datetime, lead: timedelta) -> int:
    """Enqueue the jobs for every due paper; returns how many were scheduled."""
    await _seed_unscheduled(session, now=now)
    rows = await session.execute(
        text(
            "SELECT p.id, p.user_id, p.schedule, p.next_compose_at"
            " FROM profiles p JOIN users u ON u.id = p.user_id"
            " WHERE p.archived_at IS NULL AND u.disabled_at IS NULL"
            " AND p.next_compose_at IS NOT NULL AND p.next_compose_at <= :horizon"
            " ORDER BY p.next_compose_at, p.id LIMIT :batch"
            " FOR UPDATE OF p SKIP LOCKED"
        ),
        {"horizon": now + lead, "batch": BATCH},
    )
    scheduled = 0
    for record in rows.mappings().all():
        profile_id: uuid.UUID = record["id"]
        user_id: uuid.UUID = record["user_id"]
        slot: datetime = record["next_compose_at"]
        following = compute_next_compose_at(record["schedule"], max(slot, now))
        await _set_next(session, profile_id, user_id, following)
        if following is None:
            # Malformed schedule: logged by the slot function. Leave the paper
            # unscheduled rather than stop every other paper (principle 4).
            continue
        missed = now - slot > catchup_grace(lead)
        trigger = "catchup" if missed else "schedule"
        compose_at = now if missed else max(slot, now)
        key = slot.isoformat()
        await enqueue(
            session,
            kind=INGEST,
            user_id=user_id,
            profile_id=profile_id,
            slot=key,
            run_at=now if missed else max(slot - lead, now),
        )
        await enqueue(
            session,
            kind=COMPOSE,
            user_id=user_id,
            profile_id=profile_id,
            slot=key,
            run_at=compose_at,
            payload={"trigger": trigger, "slot": key},
        )
        scheduled += 1
    if scheduled:
        logger.info("scheduler: %d paper(s) scheduled", scheduled)
    return scheduled


async def _seed_unscheduled(session: AsyncSession, *, now: datetime) -> None:
    """Give a paper with no `next_compose_at` its next future slot.

    Papers written before the scheduler existed have none. They start at
    their next slot; there is nothing to catch up on.
    """
    rows = await session.execute(
        text(
            "SELECT p.id, p.user_id, p.schedule"
            " FROM profiles p JOIN users u ON u.id = p.user_id"
            " WHERE p.archived_at IS NULL AND u.disabled_at IS NULL"
            " AND p.next_compose_at IS NULL"
            " ORDER BY p.id LIMIT :batch FOR UPDATE OF p SKIP LOCKED"
        ),
        {"batch": BATCH},
    )
    for record in rows.mappings().all():
        slot = compute_next_compose_at(record["schedule"], now)
        if slot is not None:
            await _set_next(session, record["id"], record["user_id"], slot)


async def _set_next(
    session: AsyncSession, profile_id: uuid.UUID, user_id: uuid.UUID, slot: datetime | None
) -> None:
    await session.execute(
        text("UPDATE profiles SET next_compose_at = :t WHERE id = :p AND user_id = :u"),
        {"t": slot, "p": profile_id, "u": user_id},
    )
