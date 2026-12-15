"""Did this observed run reach its own end? One owner for the fact three readers copied.

``coverage_runs.ok`` means "these rows are this run's whole coverage". At HEAD it meant "some
worker files parsed", so a run SIGTERM'd at 2794 of 6286 tests was published as a complete
coverage run (receipt ``20261215T064757-1bd0584a41``, exit 143, 54 121 rows) and the nightly
selector consumed it as the whole story.

Nothing had to be invented: the end is already recorded, in **three** different shapes, all
measured on real run dirs under ``.cache/tdt-visibility/runs/``:

* ``20261215T064757-1bd0584a41`` — killed by SIGTERM. It **did** write ``stage.end
  {exit:143}`` on the way out, then ``run.exit {exit:143, termination:"SIGTERM"}``, and its
  ``progress.txt`` ends ``… 2794/6286 done 18 workers <- killed: SIGTERM``.
* ``20261215T064009-e65e91bb9f`` — hard-killed. It wrote **no** ``stage.end`` and **no**
  ``run.exit``; the last event is a ``heartbeat`` and ``progress.txt`` ends ``… 2748/6286 done``.
* a green 2-second run — ``run.exit {exit:0, termination:null}`` and **no** ``progress.txt``.

So ``stage.end`` is neither necessary nor sufficient, and neither is the exit code: a red run
that ended itself is complete, and the hard kill above exited 1 without ending. The predicate
is ``run.exit`` alone — present with ``termination`` null means the child ended itself;
present with a signal or a kill exit code means it was stopped; absent means the end was never
recorded. `summary.py` owns the kill classification (``KILL_CODES``, ``verdict``); this module
owns the same question for *coverage completeness* and imports that owner rather than copying it.

Two things the exit code alone cannot see, both measured on this machine:

* ``20261214T212608-968d1ad636`` — ``run.exit {exit: 2}``, no ``termination``: pytest's own
  INTERRUPTED. It read COMPLETE at **1647 of 7119**, because 2 is not a signal. ``INCOMPLETE_EXITS``
  is pytest's documented list of codes that are not an end.
* a run whose ``progress.txt`` never reached its own denominator, exited 0 and was published as
  the whole selection. ``COMPLETE`` therefore also needs the tally to reach ``collected``, unless
  the run wrote no tally at all or its own junit report accounts for the whole selection (the
  progress writer lags: ``20261214T190030-2af80c57c6`` reads 32/47 with 47 passed and exit 0).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .home import run_root
from .summary import KILL_CODES

#: Bounded tail of ``events.jsonl``. The terminal events are the last lines the observer
#: writes; the nightly feed's file is 92 MB, so parsing it whole would put a multi-second
#: read on a path whose whole budget is seconds. Measured on that file: 0.4 ms.
TAIL_BYTES = 256 * 1024

#: The killer's marker on the progress line (``killer.py`` writes ``<- killed: <how>``).
KILL_MARK = "<- killed: "
#: The progress writer's tally: ``… 2794/6286 done 18 workers``.
PROGRESS_RE = re.compile(r"(\d+)/(\d+) done\b")
#: Events that record the child's end. ``stage.end`` is deliberately not one of them.
END_EVENTS = ("run.exit", "run.end")
#: The observer's opening event, and the first line it writes. A plugin-only pytest run
#: writes events too (``stage.exit`` once per worker, ``test.begin``, ``outcome``…) but never
#: this one, so a dir without it was never observed and cannot be called unfinished.
BEGIN_EVENT = "run.begin"

COMPLETE, KILLED, UNKNOWN, UNOBSERVED = "complete", "killed", "unknown", "unobserved"
#: The exit code says the run ended itself, and its own tally says it did not execute the
#: selection it was given. Neither a kill nor a finished run: named for what the record shows.
SHORT = "short"

#: pytest's documented exit codes that are **not** "this run reached its own end": 2
#: INTERRUPTED, 3 INTERNAL ERROR, 4 USAGE ERROR, 5 NO TESTS COLLECTED. 0 is green, 1 is a red run
#: that finished and stays an ordinary end. `summary.py`'s ``KILL_CODES`` stays the signal-derived
#: list: a signal is not an exit status, and this module must not conflate the two questions.
EXIT_NAMES = {2: "INTERRUPTED", 3: "INTERNAL ERROR", 4: "USAGE ERROR", 5: "NO TESTS COLLECTED"}
INCOMPLETE_EXITS = frozenset(EXIT_NAMES)

#: The stored ``ok`` bit is a **view**, not a history: `coverage_ingest.ingest_coverage_data`
#: deletes the run's rows and upserts ``coverage_runs`` on ``run_id``, so re-ingesting a run dir
#: rewrites its ``ok``. Forging a historical ``ok=true`` and re-ingesting the same dir takes
#: ``1 stale ok run(s) of 8`` to ``0 stale ok run(s) of 7``: the row is erased, not kept beside
#: the new one. A stale count is therefore a live measurement of the lake as last ingested, not a
#: record of what was believed before this fix — one row per run, always the newest ingest. This
#: is the query, and a disagreement is counted, never rewritten by this module.
STALE_OK_QUERY = "SELECT run_id FROM coverage_runs WHERE ok ORDER BY collected_at DESC"

#: One ``<testcase>`` per test the run's junit report accounts for, whatever the outcome.
JUNIT_CASE = b"<testcase"


@dataclass(frozen=True)
class RunEnd:
    """What the run record says about how the run stopped, and how far it got."""

    state: str
    executed: int | None = None
    collected: int | None = None
    stop: str | None = None

    @property
    def complete(self) -> bool:
        return self.state == COMPLETE

    @property
    def measured(self) -> bool:
        """Whether this run's coverage may be published as the run's whole set.

        Only evidence *against* completeness refuses: a run the observer saw finish, and a
        dir no observer ever opened (nothing to contradict). A recorded run with no end, or
        one stopped by a signal, does not publish.
        """
        return self.state in (COMPLETE, UNOBSERVED)

    def describe(self, run_id: str) -> str:
        """The first-line reason a NOT MEASURED row carries, in the gates' shape."""
        tally = f"{_count(self.executed)}/{_count(self.collected)} executed"
        if self.state == KILLED:
            return f"NOT MEASURED: coverage for {run_id} — {tally} before {self.stop}"
        if self.state == UNKNOWN:
            return f"NOT MEASURED: coverage for {run_id} — {tally}, no run.exit recorded"
        if self.state == SHORT:
            return f"NOT MEASURED: coverage for {run_id} — {tally}, {self.stop}"
        return ""


def _count(value: int | None) -> str:
    return "-" if value is None else str(value)


def _read_tail(path: Path, size: int = TAIL_BYTES) -> str:
    """The last ``size`` bytes, decoded leniently: a kill can cut a line in half."""
    with path.open("rb") as handle:
        handle.seek(0, 2)
        handle.seek(max(0, handle.tell() - size))
        return handle.read().decode("utf-8", "replace")


def _observed(events_path: Path) -> bool:
    """Whether the observer opened this run: ``run.begin`` is the first event it writes."""
    if not events_path.is_file():
        return False
    with events_path.open("rb") as handle:
        head = handle.read(TAIL_BYTES).decode("utf-8", "replace")
    for line in head.splitlines():
        try:
            if json.loads(line).get("kind") == BEGIN_EVENT:
                return True
        except ValueError:
            continue
    return False


def _terminal(events_path: Path) -> dict[str, Any] | None:
    """The last ``run.exit``/``run.end`` payload in the tail, or None when none was written."""
    if not events_path.is_file():
        return None
    for line in reversed(_read_tail(events_path).splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("kind") in END_EVENTS:
            payload = event.get("payload")
            return payload if isinstance(payload, dict) else {}
    return None


def _progress(progress_path: Path) -> tuple[int | None, int | None, str | None]:
    """``executed, collected`` and the killer's word, from the last progress line."""
    if not progress_path.is_file():
        return None, None, None
    last = next(
        (line for line in reversed(_read_tail(progress_path).splitlines()) if line.strip()), ""
    )
    match = PROGRESS_RE.search(last)
    executed = int(match.group(1)) if match else None
    collected = int(match.group(2)) if match else None
    stop = last.split(KILL_MARK, 1)[1].strip() if KILL_MARK in last else None
    return executed, collected, stop or None


def _manifest_collected(manifest_path: Path) -> int | None:
    """The collected denominator for a run too short to have written a progress line."""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    selection = manifest.get("selection_ids") if isinstance(manifest, dict) else None
    return len(selection) if isinstance(selection, list) and selection else None


def _native_cases(run_dir: Path) -> int | None:
    """How many tests the run's own junit report accounts for, or None when it wrote none.

    Counted off the XML bytes rather than parsed: this runs only when a tally disagrees, and
    7 119 cases is a megabyte, so building a tree would be the expensive way to count one word.
    """
    native = run_dir / "native"
    if not native.is_dir():
        return None
    files = sorted(native.glob("*.xml"))
    if not files:
        return None
    total = 0
    for path in files:
        try:
            total += path.read_bytes().count(JUNIT_CASE)
        except OSError:
            return None
    return total


def _short(run_dir: Path, executed: int | None, collected: int | None) -> bool:
    """Whether the tally is short of its denominator **and** nothing else accounts for it.

    The progress writer lags its own run: ``20261214T190030-2af80c57c6`` ends ``master idle
    32/47 done``, exits 0, and its junit holds 47 passed. So a short tally is only evidence
    against completeness when the run's native report cannot account for the selection either.
    """
    if executed is None or collected is None or executed >= collected:
        return False
    cases = _native_cases(run_dir)
    return cases is None or cases < collected


def run_end(run_dir: Path) -> RunEnd:
    """Read one run dir's own record of its end. Never trusts a summary; never raises."""
    run_dir = Path(run_dir)
    events_path = run_dir / "events.jsonl"
    payload = _terminal(events_path)
    executed, collected, marker = _progress(run_dir / "progress.txt")
    if collected is None:
        collected = _manifest_collected(run_dir / "manifest.json")
    if not _observed(events_path):
        return RunEnd(UNOBSERVED, executed, collected, None)
    if payload is None:
        return RunEnd(UNKNOWN, executed, collected, None)
    exit_code = payload.get("exit")
    termination = payload.get("termination")
    if termination or exit_code in KILL_CODES:
        stop = str(termination or marker or f"exit {exit_code}")
        return RunEnd(KILLED, executed, collected, stop)
    if exit_code in INCOMPLETE_EXITS:
        stop = f"pytest exit {exit_code} ({EXIT_NAMES[exit_code]})"
        return RunEnd(KILLED, executed, collected, stop)
    if _short(run_dir, executed, collected):
        why = "the tally short" if exit_code is None else f"exit {exit_code} with the tally short"
        return RunEnd(SHORT, executed, collected, why)
    return RunEnd(COMPLETE, executed, collected, None)


def ok_and_reason(summary: dict[str, Any], run_dir: Path, run_id: str) -> None:
    """Set ``ok`` from the run's recorded end, and the reason when it did not finish.

    Called by the ingest in place of its ``parsed >= 1 and failed == 0`` line, so ``ok``
    keeps one definition: worker files parsed, none failed, **and** the run reached its end.
    """
    end = run_end(run_dir)
    summary["state"] = end.state
    summary["finished"] = end.complete
    summary["executed"] = end.executed
    summary["collected"] = end.collected
    summary["reason"] = "" if end.measured else end.describe(run_id)
    summary["ok"] = bool(summary["parsed"] >= 1 and summary["failed"] == 0 and end.measured)


@dataclass(frozen=True)
class CoveragePick:
    """The run the selector will read, and the one line saying which and why."""

    run_id: str | None
    collected_at: datetime | None
    note: str
    skipped: tuple[tuple[str, str], ...] = ()


def coverage_runs_by_recency(conn: Any, *, limit: int = 8) -> list[tuple[str, Any, bool]]:
    """Candidate coverage runs, newest first, pytest only — ok rows **and** their neighbours.

    The not-ok rows are the point: the consumer has to name the run it refused, so it cannot
    start from ``WHERE ok``. Vitest coverage rows carry test-*file* nodeids (file-level
    attribution), so consuming one here would add file paths as selected nodeids and mix
    granularities. NULL runner is legacy pytest. A pre-runner lake opened read-only has no
    ``runner`` column at all (``ensure_schema`` never ran): retry unfiltered there, where
    every run is legacy pytest.
    """
    try:
        rows = conn.execute(
            "SELECT run_id, collected_at, ok FROM coverage_runs"
            " WHERE coalesce(runner, 'pytest') = 'pytest'"
            " ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT ?",
            [limit],
        ).fetchall()
    except Exception:  # pre-runner lake opened read-only (no ensure_schema)
        rows = conn.execute(
            "SELECT run_id, collected_at, ok FROM coverage_runs"
            " ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT ?",
            [limit],
        ).fetchall()
    return [(str(row[0]), row[1], bool(row[2])) for row in rows]


def _tally(end: RunEnd) -> str:
    if end.executed is None and end.collected is None:
        return ""
    return f", {_count(end.executed)}/{_count(end.collected)}"


def _why(end: RunEnd) -> str:
    return f"{end.state}: {end.stop or 'no run.exit'}{_tally(end)}"


def _note(chosen: str | None, skipped: list[tuple[str, str]], *, verified: bool = True) -> str:
    """The one line naming the pick and every refusal, and whether the pick was verified.

    ``verified=False`` is the pruned-lake fallback: the pick is the stored ``ok`` bit alone, and
    on the shared lake that bit can be a hand-inserted fixture row. Printing ``(complete)`` there
    laundered a stored claim into a measurement, so it says what it is.
    """
    if chosen is None:
        parts = ["no complete coverage run"]
    else:
        word = "complete" if verified else "stored ok, not verified"
        parts = [f"run {chosen} ({word})"]
    parts.extend(f"skipped {run_id} ({why})" for run_id, why in skipped)
    return " · ".join(parts)


def latest_complete_coverage_run(conn: Any, *, root: Path | None = None) -> CoveragePick:
    """The newest coverage run whose own record says it finished, plus what was skipped.

    A run dir that is not on this machine cannot disagree, so a lake whose run dirs were
    pruned keeps working: there the stored ``ok`` is the only evidence and it is respected —
    and the line says ``stored ok, not verified``, because a stored bit is a claim, not a
    measurement, and on the shared lake it may be a hand-inserted fixture row.
    """
    runs_root = Path(root) if root is not None else run_root()
    skipped: list[tuple[str, str]] = []
    for run_id, collected_at, stored_ok in coverage_runs_by_recency(conn):
        if not (runs_root / run_id / "events.jsonl").is_file():
            if stored_ok:
                return CoveragePick(
                    run_id, collected_at, _note(run_id, skipped, verified=False), tuple(skipped)
                )
            skipped.append((run_id, "stored ok=false, no run dir to check"))
            continue
        end = run_end(runs_root / run_id)
        if end.measured:
            return CoveragePick(run_id, collected_at, _note(run_id, skipped), tuple(skipped))
        skipped.append((run_id, _why(end)))
    return CoveragePick(None, None, _note(None, skipped), tuple(skipped))


def stale_ok_runs(conn: Any, *, root: Path | None = None) -> list[tuple[str, RunEnd]]:
    """Rows whose stored ``ok`` disagrees with their run's recorded end. Counted, not fixed."""
    runs_root = Path(root) if root is not None else run_root()
    stale: list[tuple[str, RunEnd]] = []
    for (run_id,) in conn.execute(STALE_OK_QUERY).fetchall():
        if not (runs_root / str(run_id) / "events.jsonl").is_file():
            continue
        end = run_end(runs_root / str(run_id))
        if not end.measured:
            stale.append((str(run_id), end))
    return stale


def stale_ok_line(conn: Any, *, root: Path | None = None) -> str:
    """One line for the ingest: how many stored ``ok`` rows a run end contradicts, and how.

    It prints the coverage completeness too, which had no production reader: a report nobody
    calls is the same as no report. Imported here, not at module level, because the lake
    imports this module.
    """
    from .lake import coverage_completeness

    total = len(conn.execute(STALE_OK_QUERY).fetchall())
    stale = stale_ok_runs(conn, root=root)
    whole = coverage_completeness(conn)
    return (
        f"visibility: coverage — {len(stale)} stale ok run(s) of {total}: stored ok disagrees"
        f" with the run's recorded end · runs={whole['ok_runs']}/{whole['attempted_runs']} ok"
        f" · rows={whole['total_rows']} ({STALE_OK_QUERY})"
    )


def source_line(lake_path: Any, selection: Any) -> str:
    """The one honesty line a selection prints: which coverage run, and why that one.

    Owned here rather than in the printer: a line owned by two printers is how three copies
    of ``WHERE ok`` happened.
    """
    stats = selection.stats
    stale = "true" if stats.get("stale_coverage") else "false"
    usable = "true" if stats.get("coverage_usable") else "false"
    head = f"_Source: {lake_path} — mode={selection.mode} stale={stale} coverage_usable={usable}"
    note = str(stats.get("coverage_note") or "")
    return f"{head} · {note}." if note else f"{head}."
