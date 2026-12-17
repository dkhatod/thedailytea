"""One source's completeness state as a closed word plus a structured reason (ADR-0091 am. 03).

The reader-visible and probe-visible states are a closed list — `ok`, `pending`, `deferred`,
`skipped_by_budget`, `owed`, `failed` — and a reason is `{kind, code, params}`, never prose
(AGENTS.md invariant). A source is never a silent `ok` while it still holds owed work.

Two callers: the ingest computes the run's state from what the plugin and the header budget
reported; the edition and `make grab-probe` compute the persisted state from the rows the
worker wrote (`source_runs`, `source_state.next_fetch_at`, the pool's pending stories and owed
pictures), so the derivation lives in one place.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

OK = "ok"
PENDING = "pending"
DEFERRED = "deferred"
SKIPPED_BY_BUDGET = "skipped_by_budget"
OWED = "owed"
FAILED = "failed"

STATES = (OK, PENDING, DEFERRED, SKIPPED_BY_BUDGET, OWED, FAILED)


def ingest_state(
    *,
    status: str,
    error_code: str | None,
    pending: int,
    skipped_by_budget: int,
    next_check_at: dt.datetime | None,
) -> tuple[str, dict[str, Any] | None, dt.datetime | None]:
    """`(state, reason, next_check_at)` for one ingest run.

    Precedence: failed (the run was refused) > pending (stories queued) > skipped_by_budget
    (a budget left work owed) > ok. A skipped run is not a failure.
    """
    if status == FAILED:
        return FAILED, {"kind": "fetch", "code": error_code or "failed"}, next_check_at
    if status == "skipped":
        return OK, None, next_check_at
    if pending > 0:
        return (
            PENDING,
            {"kind": "story_frontier", "code": "queued", "params": {"pending": pending}},
            next_check_at,
        )
    if skipped_by_budget > 0:
        return (
            SKIPPED_BY_BUDGET,
            {"kind": "budget", "code": "skipped", "params": {"count": skipped_by_budget}},
            next_check_at,
        )
    return OK, None, next_check_at


def persisted_state(
    *,
    last_status: str | None,
    last_error: str | None,
    next_fetch_at: dt.datetime | None,
    pending: int,
    owed_pictures: int,
    now: dt.datetime,
) -> tuple[str, dict[str, Any] | None]:
    """The state of a source from what is stored, for the edition and the probe.

    A source inside a deferral window (`next_fetch_at > now`) with no queued story is
    `deferred` — the source the deadline cut, named rather than silently absent.
    """
    if pending > 0:
        return PENDING, {"kind": "story_frontier", "code": "queued", "params": {"pending": pending}}
    if owed_pictures > 0:
        return OWED, {"kind": "picture", "code": "unmeasured", "params": {"count": owed_pictures}}
    if last_status == FAILED:
        return FAILED, {"kind": "fetch", "code": last_error or "failed"}
    if next_fetch_at is not None and next_fetch_at > now:
        seconds = round((next_fetch_at - now).total_seconds())
        return DEFERRED, {
            "kind": "fetch",
            "code": "deferred",
            "params": {"deferred_s": seconds, "next_check_at": next_fetch_at.isoformat()},
        }
    return OK, None
