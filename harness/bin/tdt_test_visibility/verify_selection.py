"""Record what `verify-changed` selected: the cost row and the nodeid-level shadow selection.

`selection_runs` is the lake's one log of selector decisions, and it held 0 rows while every
lane ran `make verify-changed` and the landing was the only place that called
`observe affected --record`. Every `verify-changed` run now records **two** rows, default on:

1. **the file-level cost row** (`verify-changed:selected` / `verify-changed:fallback`) —
   `selected_nodeids` carries the selected test **files** with their rule; `run_id` is the
   observed test-bearing run the gate performed (`observe run verify-changed`, or the inner
   `observe run verify-fast` on the fallback), never a guard receipt row — a receipt
   (`lake_receipts.STAGE = 'receipt'`) is one guarded command with **no** `test_results` by
   contract, so joining one measures nothing. `report selection-cost` reads these rows.
2. **the nodeid-level shadow row** (`coverage` / `fallback` / `all`) — the shadow selector's own
   answer (`selector.select_tests`), keyed by its own `sel-…` selection id. The escape loop's
   denominator is a nodeid-level row at `head_sha`; `observe affected --record` writes one at the
   landing and every `verify-changed` run writes one here, so the loop lights on every run.

How the join is made. The gate hands `observe run` a private file path in `TDTOBS_RUN_ID_OUT`;
`pointers.publish_run_id` writes `{"schema": 1, "run": <run_id>}` there when the run starts, and
the observed run auto-ingests itself (run row + `test_results`) when it finishes. The file is
private per invocation, so concurrent lanes sharing a `VISIBILITY_HOME` cannot race on a stage
pointer. **A published id is a join only when the lake holds its `runs` row** (pass-2 followup 2):
a run killed before auto-ingest, or an ingest that lost the write-lock race, records a `sel-…`
selection id instead, which `report selection-cost` shows as *not measured* — never a claimed
join. The selector's shadow row always carries a `sel-…` id: `selection_runs`'s PK is
`(run_id, pr)` and the observed run's key belongs to the file-level row, while escape scoring
joins on `created_at` alone (`head_sha` is recorded on the row, never compared), not `run_id`.

What the columns can honestly say:
- `selected_nodeids` / `reasons` — the file-level row: the selected test **files** and the rule
  that selected them; on a fallback the whole suite ran and nothing was selected, so the list is
  **empty** rather than the pre-fallback candidate files (pass-2 followup 4). `scripts/impact.py`
  selects at file granularity, so `mode` is ``verify-changed:selected`` or
  ``verify-changed:fallback``, and ``impact_numbers.escape_report`` scores only the shadow
  selector's modes (``coverage``/``fallback``/``all``). Escapes stay NULL on both.
- `changed_files` — the python files (changed and removed against the base) the selection was
  drawn for; for a fallback it is what could not be attributed.
- `base_sha` / `head_sha` — resolved commits (`git rev-parse`), falling back to the ref text for
  a base that does not resolve. `selection_runs` has no dirty column, so a dirty tree is not
  recorded on the row.
- `run_id` — the observed test-bearing run's `runs.run_id` when it exists in the lake, else a
  `sel-…` selection id (the shadow row is always a `sel-…` id).

Best-effort by contract: recording is telemetry and never the gate's exit code. A caller that
cannot record says so; nothing here raises out of `record` for a missing run-id file. Two lanes
sharing a `VISIBILITY_HOME` can hold DuckDB's single-writer lock at once, so a write is retried a
bounded time on that contest rather than losing the row (pass-2 followup 3).
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple
from uuid import uuid4

# The checkout root first: `harness/bin` on sys.path without it turns `harness.core` into
# `harness/bin/harness.py`, the same shadow `home.py` guards against.
_CHECKOUT = Path(__file__).resolve().parents[3]
if str(_CHECKOUT) not in sys.path:
    sys.path.insert(0, str(_CHECKOUT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

__all__ = [
    "MODES",
    "ShadowRow",
    "record",
    "record_shadow",
    "run_id_from_pointer",
    "run_id_in_lake",
    "selection_id",
]

#: The two file-level modes this gate writes; distinct from the shadow selector's modes on
#: purpose so `impact_numbers.escape_report` (nodeid-level scoring) never reads a file-level row.
MODES = ("verify-changed:selected", "verify-changed:fallback")

#: The fallback route: the whole suite ran, so no subset was selected (see `record`).
_FALLBACK_MODE = "verify-changed:fallback"

#: Bounded retry for DuckDB's single-writer lock. Two lanes sharing a `VISIBILITY_HOME` run
#: `verify-changed` at once (an `observe` auto-ingest can hold the lake too): the loser waits for
#: the winner to close rather than dropping its selection row. Worst case 4.2 s
#: (`LOCK_DELAY_S * (1 + … + 7)` — no sleep after the final attempt), then the error surfaces to
#: the caller's best-effort print — never to the gate's exit code.
LOCK_ATTEMPTS = 8
LOCK_DELAY_S = 0.15


class ShadowRow(NamedTuple):
    """What `record_shadow` wrote: its selection id, the selector's mode, and its nodeid count."""

    run_id: str
    mode: str
    nodeids: int


def run_id_from_pointer(path: Path) -> str | None:
    """The `runs.run_id` an observed run published at ``path``, or ``None`` when it is not one."""
    try:
        data: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    run = data.get("run")
    return run if isinstance(run, str) and run else None


def run_id_in_lake(conn: Any, run_id: str) -> bool:
    """Whether a `runs` row carries ``run_id``: a join is claimed only when it exists."""
    return conn.execute("SELECT 1 FROM runs WHERE run_id = ?", [run_id]).fetchone() is not None


def selection_id() -> str:
    """A selection id for a row whose observed run is unknown: no `runs` row carries it."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    return f"sel-{stamp}-{uuid4().hex[:8]}"


def _rev(root: Path, ref: str) -> str | None:
    """The commit ``ref`` resolves to in ``root``, or ``None`` (git missing / bad ref)."""
    done = proc.run(
        ("git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"), cwd=root, timeout=10
    )
    if not done.ok:
        return None
    text = done.stdout.decode() if isinstance(done.stdout, bytes) else done.stdout
    return text.strip() or None


def _is_lock_error(exc: BaseException) -> bool:
    """Whether ``exc`` is DuckDB's write-lock contest rather than a real lake failure."""
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(
        mark in text for mark in ("could not set lock", "conflicting lock", "write-write conflict")
    )


def _with_lake_write(write: Callable[[Any], None]) -> None:
    """Run ``write`` on a fresh writable connection, retrying a bounded time on the lake lock."""
    from . import lake

    last: BaseException | None = None
    for attempt in range(LOCK_ATTEMPTS):
        try:
            conn = lake.connect()
            try:
                write(conn)
            finally:
                conn.close()
            return
        except Exception as exc:
            if not _is_lock_error(exc):
                raise
            last = exc
            # No sleep after the final attempt: there is nothing left to wait for, and a 5.4 s
            # bound (8 delays) was 1.2 s of sleep spent after the retry budget was gone.
            if attempt + 1 < LOCK_ATTEMPTS:
                time.sleep(LOCK_DELAY_S * (attempt + 1))
    if last is not None:
        raise last
    raise RuntimeError("lake write failed without an error")  # pragma: no cover - unreachable


def record(
    selection: Any,
    run_pointer: Path,
    *,
    mode: str,
    root: Path | None = None,
    pr: str = "local",
) -> str:
    """Insert one file-level `selection_runs` row for ``selection`` joined to the run it performed.

    Returns the row's ``run_id`` — the observed test-bearing run's id **when the lake holds its
    `runs` row**, else a ``sel-…`` selection id (the report renders that row as *not measured*
    and no join is claimed). On a fallback the whole suite ran, so ``selected_nodeids`` is empty
    (the pre-fallback candidate files are not a selection). Idempotent on ``(run_id, pr)``: a
    rerun of the same guarded command cannot double-write the decision.
    """
    if mode not in MODES:
        raise ValueError(f"unknown verify-changed mode {mode!r}; expected one of {MODES}")
    repo = Path(root) if root is not None else Path.cwd()
    nodeids = list(selection.tests) if mode != _FALLBACK_MODE else []
    reasons = [selection.rule or "imports"] * len(nodeids)
    changed = sorted({*selection.changed, *selection.removed})
    base_sha = _rev(repo, selection.base) or selection.base or None
    head_sha = _rev(repo, "HEAD")
    created = datetime.now(UTC).replace(tzinfo=None)
    published = run_id_from_pointer(run_pointer)
    chosen: dict[str, str] = {}

    def write(conn: Any) -> None:
        run_id = published if published and run_id_in_lake(conn, published) else selection_id()
        chosen["run_id"] = run_id
        conn.execute(
            "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT DO NOTHING",
            [
                run_id,
                pr,
                base_sha,
                head_sha,
                nodeids,
                reasons,
                changed,
                mode,
                None,
                None,
                created,
            ],
        )

    _with_lake_write(write)
    return chosen["run_id"]


def record_shadow(base: str, *, root: Path | None = None, pr: str = "local") -> ShadowRow:
    """Record the shadow selector's nodeid-level selection for this diff — default on.

    The escape loop's denominator is a nodeid-level row at ``head_sha``. ``observe affected
    --record`` writes one at the landing; every ``verify-changed`` run writes one here too, from
    ``selector.select_tests`` — the selector's own answer, mode ``coverage``/``fallback``/``all``
    after its own fallback (never a pre-fallback file list). The row is keyed by its own
    ``sel-…`` selection id: the PK ``(run_id, pr)`` reserves the observed run's key for the
    file-level cost row, and escape scoring joins on ``created_at`` only — the row's ``head_sha``
    is recorded for the reader, not compared with any later run.

    Best-effort by contract: an exception propagates to the caller, which prints why and never
    changes the gate's exit code.
    """
    from . import selector

    repo = Path(root) if root is not None else Path.cwd()
    run_id = selection_id()
    created = datetime.now(UTC).replace(tzinfo=None)
    picked_row: dict[str, ShadowRow] = {}

    def write(conn: Any) -> None:
        picked = selector.select_tests(conn, base, head_sha=None, root=repo)
        nodeids = picked.nodeids()
        reasons = [";".join(picked.selected[nid]) for nid in nodeids]
        base_sha = _rev(repo, picked.base) or picked.base or None
        head_sha = _rev(repo, "HEAD") or picked.head or None
        conn.execute(
            "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT DO NOTHING",
            [
                run_id,
                pr,
                base_sha,
                head_sha,
                nodeids,
                reasons,
                list(picked.changed_files),
                picked.mode,
                None,
                None,
                created,
            ],
        )
        picked_row["row"] = ShadowRow(run_id, picked.mode, len(nodeids))

    _with_lake_write(write)
    return picked_row["row"]
