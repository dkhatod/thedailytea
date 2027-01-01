"""Read the guard's receipt and counts, and fold the run into the lake: `make tests`'s record half.

Split from `scripts/tests_cmd.py` (the same reason `scripts/tests_cap.py` was) so its pinned line
budget stays for the one-line summary and the guarded launch while the record has its own owner.
Nothing here decides what ran or changes the exit code: `counts_of` reads the runner's own buckets
file, `guard_of` the guard's verdict line, and `fold_receipt` moves an unread receipt row into the
lake -- a failure there is a warning, never the run's exit.
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for _path in (str(REPO / "scripts"), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import mem_profile  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script

__all__ = ["counts_of", "fold_receipt", "guard_of"]


def counts_of(receipt: Path) -> dict[str, int] | None:
    """The runner's counts, or ``None`` when it wrote none (killed, crashed, usage error)."""
    path = receipt.with_suffix(".counts.json")
    if not path.is_file():
        return None
    with contextlib.suppress(ValueError, OSError):
        got = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(got, dict):
            return {str(key): int(value) for key, value in got.items() if isinstance(value, int)}
    return None


def guard_of(receipt: Path) -> mem_profile.Receipt | None:
    """The guard's own verdict line: peak, seconds and the exit it saw. `None` = not measured."""
    if not receipt.is_file():
        return None
    with contextlib.suppress(ValueError):
        return mem_profile.parse_receipt(receipt.read_text(errors="replace"))
    return None


def fold_receipt() -> str:
    """Fold every unread receipt into the lake; a failure is a warning, never the run's exit.

    The lake is the merge question's input, so a receipt that never lands is a run `make verdict`
    calls UNKNOWN -- but the run itself already happened, and its exit code is the runner's.
    """
    try:
        sys.path.append(str(REPO / "harness" / "bin"))
        from tools.test_visibility import lake, lake_receipts

        conn = lake.connect()
        try:
            return f"   lake: {lake_receipts.ingest_receipts(conn)} receipt(s) folded in"
        finally:
            conn.close()
    except Exception as exc:  # the lake is a record, not the measurement
        return f"   lake: not folded ({type(exc).__name__}: {exc})"
