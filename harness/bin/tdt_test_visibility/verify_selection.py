"""Record what `verify-changed` selected, joined to the run row the run wrote.

`selection_runs` is the lake's one log of selector decisions, and it held 0 rows while every
lane ran `make verify-changed`: only `observe affected --record` wrote it. This module owns the
row the gate writes — and the row is only evidence if it **joins**: `run_id` is the run row the
gate's child just recorded in the lake (`runs.run_id`), never a fresh `sel-…` id.

How the join is made. The gate's child runs under `scripts/memguard.sh`, which appends one
JSON row per guarded command to `receipts.jsonl`. The gate passes `MEMGUARD_ROW_COPY=<path>`
through the child's environment and the guard writes its exact row to that private copy, so
there is no race with other lanes appending to the shared file. `lake_receipts.receipt_run_id`
— the one owner of receipt identity — turns that row into the `run_id`, and
`lake_receipts.ingest_receipts` folds it into the lake if nothing else has yet (`make tests`
folds its own; a recorded fallback suite run folds on the next `observe ingest`, so this does
it first, or the join would be impossible at write time).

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

Best-effort by contract: recording is telemetry and never the gate's exit code. A caller that
cannot record says so; nothing here raises out of `record` for a missing row copy.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# The checkout root first: `harness/bin` on sys.path without it turns `harness.core` into
# `harness/bin/harness.py`, the same shadow `home.py` guards against.
_CHECKOUT = Path(__file__).resolve().parents[3]
if str(_CHECKOUT) not in sys.path:
    sys.path.insert(0, str(_CHECKOUT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

__all__ = ["MODES", "record", "run_id_from_row_copy"]

#: The two modes this gate writes; distinct from the shadow selector's modes on purpose so
#: `impact_numbers.escape_report` (nodeid-level scoring) never reads a file-level row.
MODES = ("verify-changed:selected", "verify-changed:fallback")


def run_id_from_row_copy(path: Path) -> str | None:
    """The `runs.run_id` of the guard row at ``path``, or ``None`` when it is not a row."""
    from . import lake_receipts

    try:
        row: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(row, dict):
        return None
    return lake_receipts.receipt_run_id(row)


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
    row_copy: Path,
    *,
    mode: str,
    root: Path | None = None,
    pr: str = "local",
) -> str | None:
    """Insert one `selection_runs` row for ``selection`` joined to the run in ``row_copy``.

    Returns the joined ``run_id``; ``None`` when no row copy exists or its run row is not in
    the lake (nothing was recorded). Idempotent on ``(run_id, pr)``: a rerun of the same
    guarded command cannot double-write the decision.
    """
    if mode not in MODES:
        raise ValueError(f"unknown verify-changed mode {mode!r}; expected one of {MODES}")
    path = Path(row_copy)
    if not path.is_file():
        return None
    run_id = run_id_from_row_copy(path)
    if run_id is None:
        return None
    from . import lake, lake_receipts

    repo = Path(root) if root is not None else Path.cwd()
    conn = lake.connect()
    try:
        # Fold any pending receipt rows so the join target exists even when the child did not
        # fold its own row (the verify-fast fallback). Idempotent; never lowers the row count.
        lake_receipts.ingest_receipts(conn, lake_receipts.receipts_path())
        present = conn.execute("SELECT 1 FROM runs WHERE run_id = ?", [run_id]).fetchone()
        if present is None:
            return None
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
