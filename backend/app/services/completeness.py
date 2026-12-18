"""The completeness scorecard a probe prints: offered vs stored vs owed, per source and paper.

One owner for the arithmetic `make grab-probe` and a later eval row read (brief
`grab-completeness-2`); the caller supplies the raw rows, never a formatted verdict. An offered
item sits beside `stored_new` and `owed` so a truncated feed shows the window it covered instead
of reading 100 % complete.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import EditionReadRepo
from app.repositories.source_defer import SourceDeferRepository
from app.services import source_state
from app.services.edition_counts import source_counts

#: The closed state words are the six constants in `source_state`; this module never
#: invents a new one.


def parse_when(stamp: object) -> dt.datetime | None:
    """An ISO instant from a plugin's state string, or `None` when it is not one."""
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo is not None else when.replace(tzinfo=dt.UTC)


def as_when(value: object) -> dt.datetime | None:
    """A stored datetime (aware UTC), or an ISO instant parsed, or `None`."""
    if isinstance(value, dt.datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)
    return parse_when(value)


def seconds_until(stamp: object, now: dt.datetime) -> int:
    """Seconds from `now` until an ISO instant, or 0 when absent or already past."""
    when = parse_when(stamp)
    return max(0, round((when - now).total_seconds())) if when is not None else 0


def result_record(result: Any) -> dict[str, Any]:
    """One ingest result as the probe's JSON record (every field the scorecard reads)."""
    next_check = getattr(result, "next_check_at", None)
    return {
        "status": result.status,
        "error_code": result.error_code,
        "items_seen": result.items_seen,
        "items_new": result.items_new,
        "items_invalid": result.items_invalid,
        "items_pending": getattr(result, "items_pending", 0),
        "pictures_skipped": getattr(result, "pictures_skipped", 0),
        "skipped_by_budget": getattr(result, "skipped_by_budget", 0),
        "state": getattr(result, "state", "ok"),
        "reason": getattr(result, "reason", None),
        "next_check_at": next_check.isoformat() if next_check is not None else None,
    }


def cadence_seconds(moments: Sequence[dt.datetime]) -> float | None:
    """The source's published cadence (`span / (n - 1)`), or `None` below two dated items."""
    dated = sorted(moments)
    if len(dated) < 2:
        return None
    return (dated[-1] - dated[0]).total_seconds() / (len(dated) - 1)


def completeness_scorecard(
    per_source: Mapping[str, Mapping[str, Any]],
    *,
    now: dt.datetime,
    cancelled_sources: int = 0,
) -> dict[str, Any]:
    """Per source `offered/stored_new/invalid/skipped_by_budget/owed/deferred_s/next_check_at`
    plus `completeness = stored_new / (stored_new + owed)`, and the paper's sums with
    `cancelled_sources` and the sources failing past twice their own observed cadence.
    """
    rows: dict[str, dict[str, Any]] = {}
    offered = stored = owed = 0
    failed_past: list[str] = []
    for sid, row in per_source.items():
        seen = int(row.get("offered") or 0)
        new = int(row.get("stored_new") or 0)
        invalid = int(row.get("invalid") or 0)
        skipped = int(row.get("skipped_by_budget") or 0)
        debt = int(row.get("owed") or 0)
        share = new / (new + debt) if (new + debt) else 1.0
        cadence = row.get("cadence_s")
        last_ok_age = row.get("last_ok_age_s")
        if (
            row.get("status") == "failed"
            and cadence is not None
            and (last_ok_age is None or last_ok_age > 2 * cadence)
        ):
            failed_past.append(sid)
        rows[sid] = {
            "offered": seen,
            "stored_new": new,
            "invalid": invalid,
            "skipped_by_budget": skipped,
            "owed": debt,
            "deferred_s": seconds_until(row.get("next_check_at"), now),
            "next_check_at": row.get("next_check_at"),
            "completeness": round(share, 4),
        }
        offered += seen
        stored += new
        owed += debt
    total_share = stored / (stored + owed) if (stored + owed) else 1.0
    return {
        "sources": rows,
        "paper": {
            "offered": offered,
            "stored": stored,
            "owed": owed,
            "completeness": round(total_share, 4),
            "cancelled_sources": cancelled_sources,
            "sources_failed_past_2x_cadence": sorted(failed_past),
        },
    }


def source_completeness(
    *,
    row: Mapping[str, Any],
    result: Mapping[str, Any],
    waiting: int,
    owed_pictures: int,
    moments: Sequence[dt.datetime],
    last_ok: dt.datetime | None,
    now: dt.datetime,
    next_fetch_at: object = None,
) -> dict[str, Any]:
    """The completeness fields one probe source row gains (state, reason, cadence, owed).

    `next_fetch_at` is the persisted `source_state.next_fetch_at`: a source cut at the deadline
    has no `IngestResult`, so only that row names its deferral. Without one the plugin's own
    `next_check_at` still reads as before.
    """
    stored = as_when(next_fetch_at)
    next_check = stored.isoformat() if stored is not None else result.get("next_check_at")
    state_word, reason = source_state.persisted_state(
        last_status=row.get("status"),
        last_error=row.get("error_code"),
        next_fetch_at=stored if stored is not None else parse_when(next_check),
        pending=waiting,
        owed_pictures=owed_pictures,
        now=now,
    )
    return {
        "pending_stories": waiting,
        "owed_pictures": owed_pictures,
        "cadence_s": cadence_seconds(moments),
        "last_ok_age_s": (now - last_ok).total_seconds() if last_ok is not None else None,
        "state": state_word,
        "reason": reason,
        "completeness": {
            "offered": result.get("items_seen", 0),
            "stored_new": result.get("items_new", 0),
            "invalid": result.get("items_invalid", 0),
            "skipped_by_budget": result.get("skipped_by_budget", 0),
            "owed": waiting + owed_pictures,
            "pending": result.get("items_pending", 0),
            "pictures_skipped": result.get("pictures_skipped", 0),
            "deferred_s": seconds_until(next_check, now),
            "next_check_at": next_check,
            "state": state_word,
            **({"reason": reason} if reason is not None else {}),
        },
    }


def probe_scorecard(
    per_source: dict[str, dict[str, Any]],
    *,
    debt: Mapping[str, Any],
    cancelled_sources: int,
    now: dt.datetime,
) -> dict[str, Any]:
    """Fill each probe source row's completeness fields and score the paper."""
    moments = debt["moments"]
    next_fetch_of = debt.get("next_fetch_of") or {}
    for sid, row in per_source.items():
        result = row.get("ingest_result") or {}
        source = source_uuid(sid)
        row.update(
            source_completeness(
                row=row,
                result=result,
                waiting=debt["pending_of"].get(sid, 0),
                owed_pictures=debt["owed_pics_of"].get(sid, 0),
                moments=moments.get(source, ()) if source is not None else (),
                last_ok=debt["last_ok_of"].get(sid),
                now=now,
                next_fetch_at=next_fetch_of.get(sid),
            )
        )
    scorecard = completeness_scorecard(
        scorecard_input(per_source), now=now, cancelled_sources=cancelled_sources
    )
    for sid, scored in scorecard["sources"].items():
        if sid in per_source:
            per_source[sid]["completeness"].update(
                {"deferred_s": scored["deferred_s"], "completeness": scored["completeness"]}
            )
    return scorecard


def scorecard_input(per_source: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Project probe source rows to the scorecard's inputs (the raw counts and cadence)."""
    keys = ("offered", "stored_new", "invalid", "skipped_by_budget", "owed", "next_check_at")
    return {
        sid: {
            **{key: (row.get("completeness") or {}).get(key) for key in keys},
            "status": row.get("status"),
            "cadence_s": row.get("cadence_s"),
            "last_ok_age_s": row.get("last_ok_age_s"),
        }
        for sid, row in per_source.items()
    }


def source_uuid(value: str) -> uuid.UUID | None:
    """The probe's string source id as a UUID, or `None` when it is not one."""
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


async def probe_debt(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_ids: Sequence[uuid.UUID],
    now: dt.datetime,
) -> dict[str, Any]:
    """The pool-held debt and history a probe needs: last success, item moments, pending/owed."""
    rows = await session.execute(
        text(
            "select source_id, max(finished_at) from source_runs"
            " where user_id=:u and status in ('ok', 'partial') group by source_id"
        ),
        {"u": user_id},
    )
    last_ok_of = {str(row[0]): row[1] for row in rows.all()}
    repo = SourceDeferRepository(session, user_id=user_id)
    moments = await repo.recent_published(list(source_ids), limit=50)
    next_fetch = await repo.next_fetch_at_map()
    reads = EditionReadRepo(session)
    paper_sources = await reads.load_sources(profile_id=profile_id, user_id=user_id)
    pool_read = await reads.load_pool(
        profile_id=profile_id,
        user_id=user_id,
        source_ids=[source.source_id for source in paper_sources],
        now=now,
    )
    pending, owed = source_counts(pool_read.candidates)
    return {
        "last_ok_of": last_ok_of,
        "moments": moments,
        "next_fetch_of": {str(key): when for key, when in next_fetch.items()},
        "pending_of": {str(s.source_id): pending.get(s.alias, 0) for s in paper_sources},
        "owed_pics_of": {str(s.source_id): owed.get(s.alias, 0) for s in paper_sources},
    }


def paper_summary(
    per_source: Mapping[str, Mapping[str, Any]],
    scorecard: Mapping[str, Any],
    *,
    deferred_sources: int,
    cancelled_sources: int,
) -> dict[str, Any]:
    """The paper-level completeness block the probe records (offered/stored/owed/deferred)."""
    paper = scorecard["paper"]
    rows = [row.get("completeness") or {} for row in per_source.values()]
    return {
        "sources_deferred": deferred_sources,
        "offered": sum(row.get("offered") or 0 for row in rows),
        "stored_new": paper["stored"],
        "owed": paper["owed"],
        "completeness": paper["completeness"],
        "cancelled_sources": cancelled_sources,
        "sources_failed_past_2x_cadence": paper["sources_failed_past_2x_cadence"],
        "skipped_by_budget": sum(row.get("skipped_by_budget") or 0 for row in rows),
        "pending": sum(row.get("pending", 0) for row in rows),
        "pictures_skipped": sum(row.get("pictures_skipped", 0) for row in rows),
    }
