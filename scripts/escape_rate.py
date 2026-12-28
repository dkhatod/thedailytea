"""`scripts/escape_rate.py`: did the recorded selection miss a test the truth run failed?

The loop the study (`records/studies/escape-evaluation-2026-12-16.md`) lit: `make land-suite`
runs the whole Python suite through `observe run land-suite`, and the landing records its
nodeid-level shadow selection at the same clean tree; every `verify-changed` run also records
its file-level gate selection. Both policies score against the clean full `stage='land-suite'`
truth run at the selection's sha.

Honest states, never a bare `0 %` (the wording is `impact_numbers.escape_line`'s, one printer):
**NOT MEASURED** when no recorded selection has a truth run at its sha; **NOT PROVEN** when a
truth run joined but had zero failures, so recall has no failing case; **judged** otherwise,
with `failures_total`, the excused / pre-existing split and the over-selection reported.

    make escape-rate                  # the last 20 recorded selections
    make escape-rate ARGS="--last 5"  # a shorter window over the newest selections
    make escape-rate ARGS=--json      # the same facts as data
    make escape-rate ARGS="--from /path/visibility.duckdb"

**What it needs.** Both rows must be in the lake read: a recorded nodeid selection and a clean
full `land-suite` truth run at its `head_sha`. `selection_runs` travels across federation, so
an accumulated nightly lake carrying a truth run can judge selections from merged lakes; when
no truth run exists at the selection's sha the answer stays NOT MEASURED.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    lake as lake_mod,
)
from tools.test_visibility.escape_landing import (  # noqa: E402  # pyrefly: ignore[missing-import]
    landing_line,
)
from tools.test_visibility.impact_numbers import (  # noqa: E402  # pyrefly: ignore[missing-import]
    ESCAPE_SCAN_LIMIT,
    escape_line,
    escape_scores,
    report_totals,
)

USAGE = "usage: escape-rate [--last N] [--from <visibility.duckdb>] [--json]"


def _parse(argv: list[str]) -> tuple[int, Path | None, bool] | None:
    """(--last, --from, --json) or ``None`` after printing the usage refusal."""
    limit = ESCAPE_SCAN_LIMIT
    source: Path | None = None
    as_json = False
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--json":
            as_json = True
            index += 1
        elif arg in ("--last", "--from") and index + 1 < len(argv):
            if arg == "--last":
                raw = argv[index + 1]
                if not raw.isdigit() or int(raw) < 1:
                    print(f"escape-rate: --last takes a positive whole number, got {raw!r}")
                    print(USAGE)
                    return None
                limit = int(raw)
            else:
                source = Path(argv[index + 1])
            index += 2
        else:
            print(f"escape-rate: unknown argument {arg!r} — nothing measured")
            print(USAGE)
            return None
    return limit, source, as_json


def _connect(source: Path | None) -> tuple[Any | None, str]:
    """A read-only connection to the lake read, and the label the page prints for it."""
    if source is not None:
        if not source.is_file():
            return None, f"no lake file at {source}"
        import duckdb

        return duckdb.connect(str(source), read_only=True), str(source)
    return lake_mod.connect(read_only=True), f"{lake_mod.lake_path()}"


def render(conn: Any, label: str, limit: int) -> tuple[str, dict[str, Any]]:
    """The page text and the same facts as data: ``escape_totals`` over ``escape_scores``."""
    rows = escape_scores(conn, limit=limit)
    report = report_totals(rows)
    lines = [f"escape-rate: lake {label} · last {limit} selection(s)"]
    lines.extend(landing_line(scored) for scored in rows)
    lines.append(escape_line(report))
    data = {"lake": label, "last": limit, "report": report, "landings": rows}
    return "\n".join(lines), data


def main(argv: list[str] | None = None) -> int:
    parsed = _parse(list(argv if argv is not None else sys.argv[1:]))
    if parsed is None:
        return 2
    limit, source, as_json = parsed
    conn, label = _connect(source)
    if conn is None:
        data = {"lake": label, "last": limit, "report": None, "landings": []}
        print(json.dumps(data) if as_json else f"escape-rate: NOT MEASURED — {label}")
        return 0
    try:
        text, data = render(conn, label, limit)
    finally:
        conn.close()
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True, default=str))
    else:
        print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main())
