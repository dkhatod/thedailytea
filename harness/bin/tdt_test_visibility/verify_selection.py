"""Record what `verify-changed` selected, joined to the **test-bearing** run it performed.

`selection_runs` is the lake's one log of selector decisions, and it held 0 rows while every
lane ran `make verify-changed`: only `observe affected --record` wrote it. This module owns the
row the gate writes — and the row is only evidence if it **joins a run that carries per-test
rows**: `run_id` is the observed pytest run the gate performed (`observe run verify-changed --
uv run python scripts/pytest_counts.py …`, or the inner `observe run verify-fast` on the
fallback), never a guard receipt row. A receipt (`lake_receipts.STAGE = 'receipt'`) is one
guarded command with **no** `test_results` by contract: joining one measures nothing.

How the join is made. The gate hands `observe run` a private file path in `TDTOBS_RUN_ID_OUT`;
`pointers.publish_run_id` writes `{"schema": 1, "run": <run_id>}` there when the run starts, and
the observed run auto-ingests itself (run row + `test_results`) when it finishes. The file is
private per invocation, so concurrent lanes sharing a `VISIBILITY_HOME` cannot race on a stage
pointer.

What the columns can honestly say:
- `selected_nodeids` / `reasons` — the selected test **files** and the rule that selected them.
  `scripts/impact.py` selects at file granularity, so a nodeid-level escape score against this
  row would be meaningless: `mode` is ``verify-changed:selected`` or
  ``verify-changed:fallback``, and ``impact_numbers.escape_report`` scores only the shadow
  selector's modes (``coverage``/``fallback``/``all``). Escapes stay NULL.
- `changed_files` — the python files (changed and removed against the base) the selection was
  drawn for; for a fallback it is what could not be attributed.
- `base_sha` / `head_sha` — resolved commits (`git rev-parse`), falling back to the ref text
  for a base that does not resolve.
- `run_id` — the observed test-bearing run's `runs.run_id`; when no observed run started (the
  frontend floor has no observer, a fake runner in a unit test, or a child killed before the
  observer began), the row carries a `sel-…` selection id instead: no `runs` row has that id, so
  `report selection-cost` shows the row as *not measured* and never invents a join.

Best-effort by contract: recording is telemetry and never the gate's exit code. A caller that
cannot record says so; nothing here raises out of `record` for a missing run-id file.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

# The checkout root first: `harness/bin` on sys.path without it turns `harness.core` into
# `harness/bin/harness.py`, the same shadow `home.py` guards against.
_CHECKOUT = Path(__file__).resolve().parents[3]
if str(_CHECKOUT) not in sys.path:
    sys.path.insert(0, str(_CHECKOUT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

__all__ = ["MODES", "record", "run_id_from_pointer", "selection_id"]

#: The two modes this gate writes; distinct from the shadow selector's modes on purpose so
#: `impact_numbers.escape_report` (nodeid-level scoring) never reads a file-level row.
MODES = ("verify-changed:selected", "verify-changed:fallback")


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


def record(
    selection: Any,
    run_pointer: Path,
    *,
    mode: str,
    root: Path | None = None,
    pr: str = "local",
) -> str | None:
    """Insert one `selection_runs` row for ``selection`` joined to the run at ``run_pointer``.

    Returns the row's ``run_id`` — the observed test-bearing run's id, or a ``sel-…`` selection
    id when no observed run published one (the report renders that row as *not measured*).
    Idempotent on ``(run_id, pr)``: a rerun of the same guarded command cannot double-write the
    decision.
    """
    if mode not in MODES:
        raise ValueError(f"unknown verify-changed mode {mode!r}; expected one of {MODES}")
    run_id = run_id_from_pointer(run_pointer) or selection_id()
    from . import lake

    repo = Path(root) if root is not None else Path.cwd()
    conn = lake.connect()
    try:
        nodeids = list(selection.tests)
        reasons = [selection.rule or "imports"] * len(nodeids)
        changed = sorted({*selection.changed, *selection.removed})
        base_sha = _rev(repo, selection.base) or selection.base or None
        head_sha = _rev(repo, "HEAD")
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
                datetime.now(UTC).replace(tzinfo=None),
            ],
        )
    finally:
        conn.close()
    return run_id
