"""Trusted observed runs for escape scoring: a clean run at exactly one sha.

Split from ``escape_scoring``: which clean run may speak for a sha is a different
responsibility from attributing failure pairs. A run at another sha, or on a dirty tree,
is never a truth or base run for a selection recorded at ``sha``. ``with_tests`` excludes
receipt/crashed runs that measured no tests; ``stage`` names one stage (the landing's
full `land-suite` truth run) and leaves the base-failure question open when ``None``.
"""

from __future__ import annotations

from typing import Any

from .selector_common import _rows


def clean_runs_at(
    conn: Any, sha: str | None, *, with_tests: bool, stage: str | None = None
) -> list[str]:
    """Trusted observed runs whose clean git snapshot measured exactly ``sha``."""
    if not sha:
        return []
    sql = (
        "SELECT r.run_id FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " WHERE g.sha = ? AND g.dirty = false AND r.verdict IN ('green', 'red')"
    )
    params: list[Any] = [sha]
    if stage is not None:
        sql += " AND r.stage = ?"
        params.append(stage)
    if with_tests:
        sql += " AND EXISTS (SELECT 1 FROM test_results t WHERE t.run_id = r.run_id)"
    sql += " ORDER BY r.started_at DESC, r.run_id DESC"
    return [str(row[0]) for row in _rows(conn, sql, params)]
