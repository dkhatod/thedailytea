"""The worker's job shapes: one claimed job, its trigger rule, and the payload it came from.

Split out of `worker.py` when that module sat 3 lines under its 665-line budget (the page-need
join-point hook needed room there). Re-exported by `app.worker`: every caller keeps its name.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict

from app.services.jobs import COMPOSE, INGEST


@dataclass(frozen=True)
class _Job:
    id: int
    kind: str
    profile_id: uuid.UUID
    trigger: str
    slot: datetime | None
    timezone: str | None = None
    # Set on an `ingest` job made by "Fetch now": fetch only this source.
    source_id: uuid.UUID | None = None
    first_edition: bool = False


def refreshes_before_compose(*, trigger: str, first_edition: bool) -> bool:
    """Every manual press fetches before it composes (ADR-0009; docs/user-flows.md §2a).

    "Generate now" waits for the fetch inside the job, so a press on an empty pool
    prints the reader's posts and a press whose fetch fails states that failure on
    the source. `first_edition` does not gate the fetch — it only selects the longer
    refresh budget in `_refresh`. Scheduled composes do not fetch: their ingest job
    ran a lead time earlier. Narrowing this to first editions (2026-12-02) made a
    generate-now press compose the pool as it stood: empty editions, no new posts,
    and a failing source that never stated `failed`/`unreachable`.
    """
    return trigger == "manual"


def _job(job_id: int, kind: str, payload: object) -> _Job:
    """A claimed job's kind and payload: the paper, the trigger, the slot.

    `jobs.payload` is `jsonb`, so psycopg hands it over as a `dict` already; a
    `str` is accepted too, in case a caller or driver returns raw JSON. A
    compose payload without a trigger predates the scheduler: it is manual.
    """
    data = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    if not isinstance(data, dict):
        raise TypeError("job payload is not an object")
    if kind not in (COMPOSE, INGEST):
        raise ValueError(f"unknown job kind: {kind}")
    default = "schedule" if kind == INGEST and "source_id" not in data else "manual"
    trigger = str(data.get("trigger", default))
    if trigger not in ("manual", "schedule", "catchup"):
        raise ValueError(f"unknown trigger: {trigger}")
    slot = data.get("slot")
    return _Job(
        id=job_id,
        kind=kind,
        profile_id=uuid.UUID(data["profile_id"]),
        trigger=trigger,
        slot=datetime.fromisoformat(slot) if isinstance(slot, str) else None,
        source_id=uuid.UUID(data["source_id"]) if "source_id" in data else None,
        first_edition=data.get("first_edition") is True,
        timezone=data.get("timezone") if isinstance(data.get("timezone"), str) else None,
    )


class _Dating(TypedDict, total=False):
    slot: datetime | None
    pinned_timezone: str | None


def _dating(job: _Job, trigger: str) -> _Dating:
    if trigger in ("schedule", "catchup"):
        return {"slot": job.slot, "pinned_timezone": job.timezone}
    return {}
