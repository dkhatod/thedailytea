"""D5-A zone edit: future snapshots change, pinned work finishes, pending pairs go whole."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.job_keys import dedupe_key
from app.curated.contracts.schedule import Schedule, next_slot, parse_schedule, parse_timezone
from app.repositories.profiles import ProfileRepository
from app.repositories.scheduled_jobs import ActiveJob, ScheduledJobRepo
from app.services.jobs import COMPOSE, INGEST

_MANUAL_SLOTS = frozenset({"manual", "onboarding"})


class StoredScheduleUnavailable(AppError):
    """A stored paper schedule cannot be rewritten for a new account zone."""

    code = "schedule_unavailable"
    http_status = 409


class PendingJobConflict(AppError):
    """Active scheduled work cannot be proved a whole pair; refuse the edit."""

    code = "pending_job_conflict"
    http_status = 409


async def apply_account_timezone(
    session: AsyncSession, *, user_id: uuid.UUID, timezone: str, now: datetime
) -> None:
    """Update future paper schedule snapshots and reconcile their active jobs."""
    profiles = ProfileRepository(session, user_id=user_id)
    for profile in await profiles.list_for_timezone_change():
        try:
            old = parse_schedule(profile.schedule)
        except ValueError:
            raise StoredScheduleUnavailable("stored schedule is unreadable") from None
        new = Schedule(days=old.days, time=old.time, timezone=parse_timezone(timezone))
        await _reconcile_future_jobs(session, user_id=user_id, profile_id=profile.id, now=now)
        await profiles.update_schedule(
            profile.id,
            schedule=new.to_json(),
            next_compose_at=next_slot(new, now),
        )


def _slot_of(job: ActiveJob, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> str | None:
    prefix = f"{job.kind}:{user_id}:{profile_id}:"
    if not job.dedupe_key.startswith(prefix):
        raise PendingJobConflict("active job identity does not match this paper")
    slot = job.dedupe_key[len(prefix) :]
    trigger = job.payload.get("trigger")
    if slot in _MANUAL_SLOTS or slot.startswith("source-") or trigger == "manual":
        return None
    if job.kind == COMPOSE and trigger not in ("schedule", "catchup"):
        raise PendingJobConflict("compose job trigger cannot be proved")
    if job.kind == INGEST and trigger not in (None, "schedule", "catchup"):
        raise PendingJobConflict("ingest job trigger cannot be proved")
    try:
        parsed = datetime.fromisoformat(slot)
    except ValueError:
        raise PendingJobConflict("active job slot cannot be proved") from None
    if parsed.tzinfo is None:
        raise PendingJobConflict("active job slot has no timezone")
    return slot


async def _reconcile_future_jobs(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, now: datetime
) -> None:
    repo = ScheduledJobRepo(session, user_id=user_id)
    jobs = await repo.active_for_profile(
        profile_id,
        ingest_prefix=f"{INGEST}:{user_id}:{profile_id}:",
        compose_prefix=f"{COMPOSE}:{user_id}:{profile_id}:",
    )
    groups: dict[str, list[ActiveJob]] = {}
    for job in jobs:
        slot = _slot_of(job, user_id=user_id, profile_id=profile_id)
        if slot is not None:
            groups.setdefault(slot, []).append(job)
    for slot_str, members in groups.items():
        slot = datetime.fromisoformat(slot_str)
        if any(member.state == "running" for member in members):
            continue  # why: claimed/running work stays pinned to old slot/zone · proof3
        if slot <= now:
            continue  # why: due/past pending work is pinned like a claim · proof3
        ids = await _supersede_ids(repo, members, slot_str, user_id, profile_id)
        if await repo.delete_pending(ids) != len(ids):
            raise PendingJobConflict("a pending job changed during the zone edit")


async def _supersede_ids(
    repo: ScheduledJobRepo,
    members: list[ActiveJob],
    slot_str: str,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
) -> list[int]:
    kinds = {member.kind for member in members}
    if len(members) == 2 and kinds == {INGEST, COMPOSE}:
        return [member.id for member in members]
    if len(members) == 1 and members[0].kind == COMPOSE:
        ingest_key = dedupe_key(INGEST, user_id, profile_id, slot_str)
        if await repo.has_terminal(ingest_key):
            return [members[0].id]
    raise PendingJobConflict("scheduled future job pair cannot be proved whole")
