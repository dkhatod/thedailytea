"""pytest with its own counts written down: the runner behind `make tests`.

Usage:
    uv run python scripts/pytest_counts.py backend/tests/test_x.py -q --deselect <nodeid>
    (any pytest argument works; this file adds one observer and changes nothing else)

It runs `pytest.main(argv)` and, at session finish, writes the counts pytest itself keeps to the
file `TDT_PYTEST_COUNTS` names. Exit code: pytest's own, unchanged.

Why a wrapper and not a grep
----------------------------
The lane command this replaces ended in `grep -E "passed|failed" | tail -5`, so a **collection
error printed nothing at all** (measured 14 Dec: `Interrupted: 1 error during collection` matches
neither word). The obvious fix -- scrape the terminal summary -- is a second parser of prose that
pytest rewords between releases. The obvious alternative, `--junitxml`, is worse than it looks:
a deselected test still gets an empty `<testcase>` in that file, indentical to a passing one, so
`tests - failures - errors - skipped` counts the deselected test as **passed** (measured on
pytest 8.4: 1 deselected, 0 passed, and the arithmetic said 1).

`terminalreporter.stats` is pytest's own arithmetic, and a deselected test never enters it. So
the counts here are what pytest decided, in its own buckets: `error` is a collection or setup
error because pytest said `error`, not because a word appeared in a log.

Without `TDT_PYTEST_COUNTS` this is `pytest` with one no-op plugin, which is what makes it safe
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

    def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
        target = os.environ.get("TDT_PYTEST_COUNTS")
        if not target:
            return
        # An observer must never turn a green run into a crash: no counts is reported as
        # "counts not recorded" by the caller, which is honest and costs nothing here.
        with suppress(Exception):
            counts = _counts(session)
            counts["exit"] = int(exitstatus)
            Path(target).write_text(json.dumps(counts, sort_keys=True) + "\n", encoding="utf-8")


def _counts(session: Any) -> dict[str, int]:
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
        # The flag, not the effect: one node id per `--deselect`, which is the number the
        # summary line reports and the number the reader can check against the command.
        "deselected": len(session.config.option.deselect or ()),
    }


def main(argv: list[str] | None = None) -> int:
    import pytest

    return int(pytest.main(argv if argv is not None else sys.argv[1:], plugins=[_Counts()]))


if __name__ == "__main__":
    sys.exit(main())
