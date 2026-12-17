"""The result of one ingest run: the counts and the completeness state word.

Split from `ingest.py` when that module hit its recorded budget; the shape is what `refresh`,
the probe and the log read, and `finish_state` is the one place a run's closed state word and
its `{kind, code, params}` reason are chosen (`app.services.source_state.ingest_state`).
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Any

from app.services.source_state import ingest_state


@dataclass(frozen=True)
class IngestResult:
    source_id: uuid.UUID
    status: str  # ok | partial | failed | skipped
    error_code: str | None
    items_seen: int
    items_new: int
    items_invalid: int
    #: Completeness accounting (ADR-0091 am. 03): offered but queued, and pictures whose
    #: header read the run's allowance skipped (they stay owed to the decode pass).
    items_pending: int = 0
    pictures_skipped: int = 0
    next_check_at: dt.datetime | None = None
    #: Completeness state (ADR-0091 am. 03): a closed word plus its structured reason.
    #: `skipped_by_budget` is header skipped pictures plus whatever the plugin's own
    #: budget reported (capped stories, unverified archive rows, unread lengths).
    skipped_by_budget: int = 0
    state: str = "ok"
    reason: dict[str, Any] | None = None


def finish_state(
    *,
    status: str,
    error_code: str | None,
    pending: int,
    skipped_by_budget: int,
) -> tuple[str, dict[str, Any] | None]:
    """The run's `(state, reason)` from its status and debt counts."""
    state, reason, _ = ingest_state(
        status=status,
        error_code=error_code,
        pending=pending,
        skipped_by_budget=skipped_by_budget,
        next_check_at=None,
    )
    return state, reason


def when(value: object) -> dt.datetime | None:
    """An ISO instant from plugin state, or `None` when it is not one."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=dt.UTC)
