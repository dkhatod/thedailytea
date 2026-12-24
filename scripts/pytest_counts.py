"""pytest with its own counts written down: the runner behind `make tests`.

Usage:
    uv run python scripts/pytest_counts.py backend/tests/test_x.py -q --deselect <nodeid>
    (any pytest argument works; this file adds one observer and changes nothing else)

It runs pytest in-process normally and in memory-bounded batches (`scripts/tests_batches.py`)
for wide explicit selections, then writes pytest's own counts and exit code, merged.

Why a wrapper and not a grep
----------------------------
The lane command this replaces ended in `grep -E "passed|failed" | tail -5`, so a **collection
error printed nothing at all** (measured 14 Dec: `Interrupted: 1 error during collection` matches
neither word). The obvious fix -- scrape the terminal summary -- is a second parser of prose that
pytest rewords between releases. Hence: read `terminalreporter.stats`, which is pytest's own
arithmetic, so `error` is a collection or setup error because pytest said `error`.

Why the deselected count cannot come from `--junitxml`, or from the flags
----------------------------------------------------------------------------
The alternative fails on the one number this line exists to report: **junitxml has no
deselected count at all** (measured on pytest 8.4, a matching deselect: `tests="3"`, three
`<testcase>` entries, the deselected test simply absent), so a caller using it would have to count
its own flags -- and a `--deselect` whose nodeid matches nothing is **silently a no-op**: pytest
ignores it, the test runs, and a flag-counter prints `1 deselected` beside `2 passed` (measured).
`pytest_deselected(items)` is the *effect*, so this file reports what pytest really took out, and
`deselect_flags` beside it lets a caller name the flag that did nothing.

Without `TDTOBS_PYTEST_COUNTS` this is `pytest` with one no-op plugin, which is what makes it safe
to name as the canonical command.
"""

from __future__ import annotations

import json
import os
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any


class _Counts:
    """pytest's own buckets, written once at session finish; never raises into the run."""

    def __init__(self) -> None:
        self.deselected = 0

    def pytest_deselected(self, items: list[Any]) -> None:
        """The tests pytest actually took out -- not the flags that asked for it.

        `-k`, a marker and `--deselect` all arrive here; a `--deselect` whose nodeid matches
        nothing arrives nowhere, which is exactly the difference this counter records.
        """
        self.deselected += len(items)

    def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
        target = os.environ.get("TDTOBS_PYTEST_COUNTS")
        if not target:
            return
        # An observer must never turn a green run into a crash: no counts is reported as
        # "counts not recorded" by the caller, which is honest and costs nothing here.
        with suppress(Exception):
            counts = _counts(session, self.deselected)
            counts["exit"] = int(exitstatus)
            Path(target).write_text(json.dumps(counts, sort_keys=True) + "\n", encoding="utf-8")


def _counts(session: Any, deselected: int) -> dict[str, int]:
    """`session`'s counts by pytest's bucket names, with xfail split out of skipped."""
    reporter = session.config.pluginmanager.getplugin("terminalreporter")
    stats = getattr(reporter, "stats", {}) if reporter is not None else {}
    # pytest's own bucket names, read verbatim (`xfailed` is a bucket of its own, so an xfail is
    # never summed into `skipped`: measured on pytest 8.4, `pytest.xfail()` lands in `xfailed`).
    reports = {
        name: list(stats.get(name, ()))
        for name in ("passed", "failed", "error", "skipped", "xfailed")
    }
    return {
        "collected": int(session.testscollected),
        "passed": len(reports["passed"]),
        "failed": len(reports["failed"]),
        "error": len(reports["error"]),
        "skipped": len(reports["skipped"]),
        "xfail": len(reports["xfailed"]),
        # What pytest really took out (`pytest_deselected`), and how many flags asked for it.
        "deselected": deselected,
        "deselect_flags": len(session.config.option.deselect or ()),
    }


def main(argv: list[str] | None = None) -> int:
    from tests_batches import run  # pyrefly: ignore[missing-import]

    return run(argv if argv is not None else sys.argv[1:], _Counts)


if __name__ == "__main__":
    sys.exit(main())
