"""How one guard receipt becomes the runs/git/env row values the lake stores."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from .commands import index_fields
from .common import canonical


def receipt_run_id(row: dict[str, Any]) -> str:
    return "receipt-" + hashlib.sha256(canonical(row).encode("utf-8")).hexdigest()[:16]


def stamp(row: dict[str, Any]) -> tuple[datetime | None, datetime | None]:
    raw = row.get("ts")
    if not isinstance(raw, str):
        return None, None
    try:
        started = (
            datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(UTC).replace(tzinfo=None)
        )
    except ValueError:
        return None, None
    seconds = row.get("seconds")
    finished = started + timedelta(seconds=seconds) if isinstance(seconds, int) else started
    return started, finished


def int_or_none(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def dirty(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def indexed(conn: Any, parsed: list[dict[str, Any]]) -> int:
    wanted = {receipt_run_id(row) for row in parsed}
    if not wanted:
        return 0
    held = conn.execute("SELECT run_id FROM runs WHERE run_id IN ?", [sorted(wanted)]).fetchall()
    return len(held)


def measured(row: dict[str, Any]) -> str:
    kept = ("cmd", "kit", "lane", "seconds", "peak_mb", "cap_mb", "timeout_s")
    return canonical({**{key: row[key] for key in kept if key in row}, **index_fields(row)})
