"""`scripts/escape_rate.py`: did the landing's shadow selection miss a test the truth run failed?

The loop the study (`records/studies/escape-evaluation-2026-12-16.md`) lit: `make land-suite`
runs the whole Python suite (`scripts/tests`, `backend/tests`, `harness/tests`) through
`observe run land-suite`, and the landing records its
nodeid-level shadow selection (`observe affected --record --base <integration tip> --pr <sha>`)
at the same clean tree. Both land in one lake at one sha, so this reader joins a recorded
selection to the truth run at its sha with no federation.

Three states, never a bare `0 %` (the wording is `impact_numbers.escape_line`'s, one printer):
**NOT MEASURED** when no recorded selection has a clean full `stage='land-suite'` truth run at its
sha; **judged -- 0 not-selected failure pairs** when a truth run judged it and every failure was
inside the selection; and **K of N not-selected failure pairs** otherwise, over *all* not-selected
pairs, with the excused / pre-existing split and the over-selection (selected nodeids that passed
over selected nodeids the truth run contained).

One scorer, one denominator: every number is `impact_numbers.escape_scores` / `escape_totals`
over `escape_scoring.compute_escapes`, the functions `observe affected`'s `escapes:` line prints.
A reader, not a gate: exit 0 on every answer, NOT MEASURED included; exit 2 only for an argument
this tool cannot honour.

    make escape-rate                  # the last 20 recorded selections
    make escape-rate ARGS="--last 5"  # a shorter window over the newest selections
    make escape-rate ARGS=--json      # the same facts as data
    make escape-rate ARGS="--from /path/visibility.duckdb"

**What it cannot see.** Federation cannot carry `selection_runs` (`schema.TABLES` leaves it
`travels=False`), so nightly's "Compute selector escapes (shadow)" step -- which reads the
accumulated `nightly-lake-*` chain -- is dead by construction: it prints "no recorded selections
yet" every night. The wiring stays; the landing's own lake is the only place the join exists.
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

from harness.bin.tdt_test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    lake as lake_mod,
)
from harness.bin.tdt_test_visibility.impact_numbers import (  # noqa: E402  # pyrefly: ignore[missing-import]
    ESCAPE_SCAN_LIMIT,
    escape_line,
    escape_scores,
    escape_totals,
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


def _landing_line(scored: dict[str, Any]) -> str:
    """One landing: what the truth run said about one recorded selection."""
    head = f" at {str(scored.get('head_sha') or '?')[:12]}" if scored.get("head_sha") else ""
    prefix = f"landing pr={scored['pr']} run={scored['run_id']}"
    if not scored["judged"]:
        return (
            f"{prefix} NOT MEASURED{head}: no clean full `land-suite` truth run"
            " (`git_snapshots.sha == head_sha`, dirty=false)"
        )
    return (
        f"{prefix} pairs={scored['failures']} escaped={scored['escaped']}"
        f" excused={scored['excused']} pre-existing={scored['pre_existing']}"
        f" over-selection {scored['selected_passed']}/{scored['selected_in_run']}"
        f" ({scored['truth_runs']} truth run(s){head})"
    )


def render(conn: Any, label: str, limit: int) -> tuple[str, dict[str, Any]]:
    """The page text and the same facts as data: ``escape_totals`` over ``escape_scores``."""
    rows = escape_scores(conn, limit=limit)
    report = escape_totals(rows)
    lines = [f"escape-rate: lake {label} · last {limit} selection(s)"]
    lines.extend(_landing_line(scored) for scored in rows)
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
