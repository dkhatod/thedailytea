"""Shared lake-read primitives for the selector and its escape scorer.

Split from ``selector.py`` when both files reached their recorded size budget:
the two modules read the same lake the same fail-soft way, and one home for the
outcome vocabularies, the flaky rule, the test-path predicate and the
row/timestamp coercions keeps them from drifting. ``selector`` re-exports
every name here, so callers that reach
``selector._rows`` / ``selector.is_flaky`` keep working.
"""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any

_FAIL_OUTCOMES = ("failed", "fail", "error")
_PASS_OUTCOMES = ("passed", "pass")


def _is_test_file(path: str) -> bool:
    """Whether a path is a test file, not a top-level `scripts/test_*.py` tool module."""
    p = Path(path)
    name = p.name
    if ".test." in name or ".spec." in name:
        return True
    if not name.endswith(".py"):
        return False
    if not (name.startswith("test_") or name.endswith("_test.py")):
        return False
    return len(p.parts) == 1 or "tests" in p.parts[:-1]


def is_flaky(hist: dict[str, Any]) -> bool:
    """Spike definition: failures and passes under more than one signature."""
    return bool(
        hist.get("fails", 0) > 0
        and hist.get("passes", 0) > 0
        and len(hist.get("signatures") or ()) > 1
    )


def _rows(conn: Any, sql: str, params: Any = ()) -> list[tuple[Any, ...]]:
    """Fail-soft query: a lake predating a table reads as empty, not a crash."""
    try:
        cur = conn.execute(sql, list(params)) if params else conn.execute(sql)
        return [tuple(row) for row in cur.fetchall()]
    except Exception:
        return []


def _as_naive(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, str) and value:
        with suppress(ValueError):
            return datetime.fromisoformat(value.replace("Z", "")).replace(tzinfo=None)
    return None
