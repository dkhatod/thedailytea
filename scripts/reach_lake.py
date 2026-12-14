"""The recorded evidence a reach report is scored against: an as-of lake, and the escape rate.

The selector reads whatever a lake contains, so replaying a past change against today's lake leaks
the future. This module builds the view a change would have seen, then scores it with the same
``record_selection`` -> ``compute_escapes`` pair the nightly uses, so there is one implementation
of the scoring rule.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from reach_partition import (  # pyrefly: ignore[missing-import]
    GLOBAL_INPUTS,
    Unmeasurable,
    _git,
)
from tdt_test_visibility import lake as lake_mod
from tdt_test_visibility import selector


def _copy_table(
    conn: Any, table: str, where: str, params: list[Any], *, strict: bool = False
) -> None:
    """Copy the columns an old lake shares with today's schema.

    Strict for the change's own runs: an old lake carries a narrower `test_results` (12 columns,
    not 15), and `INSERT ... SELECT *` cannot fill the difference. Swallowing that failure scored
    every escape as zero on a real 46,527-row lake, so the own-runs copy must raise instead.
    """
    try:
        dst = [row[0] for row in conn.execute(f"DESCRIBE {table}").fetchall()]
        src = {row[0] for row in conn.execute(f"DESCRIBE src.{table}").fetchall()}
        cols = [c for c in dst if c in src]
        if not cols:
            return
        joined = ", ".join(cols)
        # Table and column names come from DESCRIBE of our own schema, never from input; the
        # filter is parameterised.
        conn.execute(
            f"INSERT INTO {table} ({joined}) SELECT {joined} FROM src.{table} WHERE {where}",  # noqa: S608
            params,
        )
    except Exception:
        if strict:
            raise


def as_of_lake(source: Path, cutoff: datetime, own_runs: list[str]) -> Any:
    """An in-memory lake of what was known at `cutoff`, plus the change's own runs.

    The selector reads whatever a lake contains, so replaying a past change against today's lake
    leaks the future: the history channel would select the very failure it is meant to have
    missed (recon-index line 18). This view removes the leak without changing the selector.
    """
    import duckdb

    conn = duckdb.connect(":memory:")
    lake_mod.ensure_schema(conn)
    conn.execute(f"ATTACH '{source}' AS src (READ_ONLY)")
    _copy_table(conn, "runs", "started_at <= ?", [cutoff])
    _copy_table(conn, "test_results", "run_id IN (SELECT run_id FROM runs)", [])
    _copy_table(conn, "coverage_runs", "collected_at <= ?", [cutoff])
    _copy_table(conn, "test_coverage", "run_id IN (SELECT run_id FROM coverage_runs)", [])
    if own_runs:
        marks = ",".join("?" * len(own_runs))
        _copy_table(conn, "runs", f"run_id IN ({marks})", own_runs, strict=True)
        _copy_table(conn, "test_results", f"run_id IN ({marks})", own_runs, strict=True)
    conn.execute("DETACH src")
    return conn


def escapes(root: Path, lake_path: Path, limit: int | None = None) -> dict[str, Any]:
    """Score every change the lake has recorded outcomes for: excluded-and-failing is an escape."""
    if not lake_path.is_file():
        raise Unmeasurable(f"unmeasurable: no lake at {lake_path}")
    import duckdb

    src = duckdb.connect(str(lake_path), read_only=True)
    try:
        changes = src.execute(
            "SELECT g.sha, min(r.started_at), list(DISTINCT r.run_id) FROM runs r"
            " JOIN git_snapshots g ON g.run_id = r.run_id"
            " WHERE g.sha IS NOT NULL AND g.sha <> '' AND r.started_at IS NOT NULL"
            " GROUP BY g.sha ORDER BY 2"
        ).fetchall()
    finally:
        src.close()
    if not changes:
        raise Unmeasurable("unmeasurable: the lake records no run with a git sha, so no sample")
    rows: list[dict[str, Any]] = []
    for sha, started, run_ids in changes[: limit or len(changes)]:
        code, out = _git(root, "rev-parse", "--verify", f"{sha}^")
        if code != 0:
            rows.append(
                {
                    "sha": sha,
                    "scored": False,
                    "why": "no parent commit to diff against",
                    "excluded_failing_nodeids": 0,
                    "escaped_nodeids": [],
                    "excused": 0,
                }
            )
            continue
        parent = out.strip()
        cutoff = started - timedelta(seconds=1)
        # Two views of the same source. The selection sees only what was known at the commit; the
        # score sees the outcomes too. One lake would let the history channel select the very
        # failure it is supposed to have missed, which is the leak this pair of views removes.
        known = as_of_lake(lake_path, cutoff, [])
        try:
            selection = selector.select_tests(known, parent, head_sha=sha, root=root)
            # What the selection could have named. A nodeid no prior run ever recorded cannot be
            # selected, so its failure is evidence about the lake, not about the selector.
            known_ids = {
                str(row[0])
                for row in known.execute("SELECT DISTINCT nodeid FROM test_results").fetchall()
            }
        finally:
            known.close()
        conn = as_of_lake(lake_path, cutoff, [str(r) for r in run_ids])
        try:
            selection_id = selector.record_selection(conn, selection, pr=sha)
            conn.execute(
                "UPDATE selection_runs SET created_at = ? WHERE run_id = ?", [cutoff, selection_id]
            )
            score = selector.compute_escapes(conn, selection_id)
            excluded_nodeids = _excluded_failing_nodeids(conn, selection, cutoff)
        finally:
            conn.close()
        escaped = set(score["escaped_nodeids"])
        unseen = escaped - known_ids
        escaped -= unseen
        rows.append(
            {
                "sha": sha[:12],
                "scored": True,
                "mode": selection.mode,
                "selected_nodeids": len(selection.selected),
                "universe_nodeids": selection.stats.get("universe", 0),
                "excluded_failing_nodeids": len(excluded_nodeids & known_ids),
                "unseen_failure_nodeids": sorted(unseen),
                "escaped_nodeids": sorted(escaped),
                "escaped_pairs": score["escaped"],
                "excused": score["excused"],
                "failures_in_selected": score["failures_in_selected"],
                "rate_nodeids": (len(escaped) / len(excluded_nodeids)) if excluded_nodeids else 0.0,
                "rate_pairs": score["rate"],
            }
        )
    scored = [row for row in rows if row["scored"]]
    excluded_total = sum(row["excluded_failing_nodeids"] for row in scored)
    escaped_total = sum(len(row["escaped_nodeids"]) for row in scored)
    why = None
    if not excluded_total:
        why = (
            "no failing nodeid known at selection time fell outside the selection: every "
            "recorded failure was either selected or first seen in the change's own run"
        )
    return {
        "lake": str(lake_path),
        "sample": {
            "changes": len(scored),
            "changes_available": len(changes),
            "excluded_failures": excluded_total,
            "unit": "nodeids: distinct failing test ids outside the selection, per change",
            "escaped": escaped_total,
            "unseen": sum(len(row["unseen_failure_nodeids"]) for row in scored),
            "excused": sum(row["excused"] for row in scored),
            "rate": (escaped_total / excluded_total) if excluded_total else None,
            "why_no_rate": why,
            "selection_time": "each change's first recorded run, minus one second (as-of)",
        },
        "changes": rows,
    }


def _excluded_failing_nodeids(conn: Any, selection: Any, cutoff: datetime) -> set[str]:
    """The denominator: failing nodeids in the change's own runs that the selection skipped."""
    selected = set(selection.selected)
    try:
        rows = conn.execute(
            "SELECT DISTINCT nodeid FROM test_results WHERE lower(coalesce(outcome, ''))"
            " IN ('failed', 'fail', 'error') AND run_id IN (SELECT run_id FROM runs"
            " WHERE started_at > ?)",
            [cutoff],
        ).fetchall()
    except Exception:
        return set()
    return {str(row[0]) for row in rows} - selected


def _commit_for(root: Path, path: str, look: int = 40) -> tuple[str, bool]:
    """(most recent commit touching `path`, whether it touched nothing else of substance).

    A commit that touched three global inputs at once cannot show what *one* of them selects, so
    the nearest single-input commit is preferred; a dependency bump (`uv.lock`) still counts as
    one input, because no test reaches uv.lock except through pyproject.toml.
    """
    code, out = _git(root, "log", f"-{look}", "--format=%H", "--", path)
    commits = [line.strip() for line in out.splitlines() if line.strip()] if code == 0 else []
    if not commits:
        return "", False
    for sha in commits:
        code, names = _git(root, "show", "--name-only", "--format=", sha)
        changed = {line.strip() for line in names.splitlines() if line.strip()}
        if changed and changed - {path, "uv.lock"} == set():
            return sha, True
    return commits[0], False


def global_inputs(root: Path, conn: Any) -> list[dict[str, Any]]:
    """Measure each global input on a real commit that touched it."""
    rows: list[dict[str, Any]] = []
    for spec in GLOBAL_INPUTS:
        sha, only = _commit_for(root, spec["input"])
        row: dict[str, Any] = {
            **spec,
            "measured": False,
            "selected": None,
            "universe": None,
            "mode": None,
            "commit": sha[:12] or None,
            "input_alone": only,
        }
        if sha:
            code, parent = _git(root, "rev-parse", "--verify", f"{sha}^")
            if code == 0:
                try:
                    selection = selector.select_tests(conn, parent.strip(), head_sha=sha, root=root)
                    row.update(
                        measured=True,
                        selected=len(selection.selected),
                        universe=selection.stats.get("universe"),
                        mode=selection.mode,
                        changed=selection.changed_files,
                    )
                except Exception as exc:  # a broken diff is not a measurement
                    row["why"] = f"selection failed: {exc}"
        rows.append(row)
    return rows
