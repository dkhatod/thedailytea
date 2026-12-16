"""The one read verb: `make view ARGS="<view> [--full|--json]"`, named views as data.

`docs/projection-layer-design.md` §5 is the design: one entry point, not a framework. A **view is
a row of data** in `VIEWS` -- its name, the stores it reads, its rows and its renderers -- and the
renderer is one function (`page`). The default is the brief (a screen, ≤ 512 B); `--full` is
today's long page, byte-identical while it exists; `--json` is the rows as data, one JSON object
per line. `--map` is accepted as an alias of `--full` and `--brief` as a no-op for callers that
spell it (the default *is* the brief; neither is a declared flag, so the flag survey's count of
declared brief flags stays zero and `--map` is the only alias a caller spelled before this verb).

Nothing here restates a count or a page: each row hands the verb the renderer that already owns
it (`explain_brief` for the census brief and map, `tip_audit` for the walls page), so the view
cannot drift from the page it stands in for. A view's `full_budget_bytes` is its first measured
size; `scripts/tests/test_view.py` pins brief (≤ 512 B), full (== the budget and, for the
census, the live baseline in `evidence/projection/census.json`) and the JSON rows, and proves a
drifted answer reds.

**Refusal rules (design §5, the same shape every page tool has):**

- an unknown view, an unreadable flag or no view at all is a refusal with **exit 2**, naming what
  was asked and what exists -- never an empty table with exit 0;
- a **missing or empty store** is a refusal with **exit 2** ("nothing to read"), never a brief
  that reads clean because there was nothing behind it;
- the catalogue's own exit code is the census view's (3 when a gate cannot name its decision) and
  the audit's is the walls view's (1 on a red or unchecked staleness), **in every mode** (brief,
  full, json, map), so a caller of the view gets the same verdict as a caller of the tool.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import explain  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_brief  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_gates  # noqa: E402  # pyrefly: ignore[missing-import]
import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]

#: A brief is one screen. The design's ceiling; a view whose brief outgrows it reds in its test.
BRIEF_BUDGET_BYTES = 512


class Page(NamedTuple):
    """One rendered answer: the exit code it carries and the exact bytes to write (newline in)."""

    code: int
    text: str


Row = dict[str, object]


@dataclass(frozen=True)
class View:
    """One named view: what it reads, its rows, its three renderings, its pinned full size."""

    name: str
    reads: tuple[str, ...]
    query: Callable[[], tuple[Row, ...]]
    verdict: Callable[[], int]
    brief: Callable[[], Page]
    full: Callable[[], Page]
    full_budget_bytes: int


# --- census: the explain catalogue ---------------------------------------------------------


def _census_rows() -> tuple[Row, ...]:
    """One row per catalogued entry: the gates, the aliases and the declared non-gates."""
    rows: list[Row] = [
        {"kind": "gate", "id": gate.id, "type": gate.kind, "proves": gate.proves}
        for gate in explain_gates.GATES
    ]
    rows += [
        {"kind": "alias", "id": alias.target, "composes": list(alias.composes)}
        for alias in explain_targets.ALIASES
    ]
    rows += [
        {"kind": "non-gate", "id": non_gate.target, "does": non_gate.does}
        for non_gate in explain_targets.NON_GATES
    ]
    return tuple(sorted(rows, key=lambda row: (str(row["kind"]), str(row["id"]))))


def _census_brief() -> Page:
    """The explain brief, byte for byte: `explain_brief` owns the words, the census its code."""
    code, census = explain.render_census()
    return Page(code, explain_brief.render_brief(census) + "\n")


def _census_full() -> Page:
    """The whole explain map, byte for byte: the long page `--map` prints today."""
    code, census = explain.render_census()
    return Page(code, explain_brief.render(explain.render_map(), census) + "\n")


def _census_verdict() -> int:
    """The census's own exit code, for the modes (`json`) that print rows instead of the page."""
    return explain.render_census()[0]


# --- walls: tip-audit's page ---------------------------------------------------------------


def _audit() -> tip_audit.Audit:
    """The five checks and the staleness certificate, run the way `tip_audit.main` runs them."""
    audit = tip_audit.Audit()
    tip_audit.anchors(audit)
    tip_audit.census(audit)
    tip_audit.agree(audit)
    tip_audit.shared(audit)
    tip_audit.reachability(audit)
    tip_audit.certs(audit)
    return audit


def _audit_code(audit: tip_audit.Audit) -> int:
    """The audit's own exit code: 1 on a red check or an unchecked staleness certificate."""
    return 1 if audit.failures or not audit.staleness_checked else 0


def _walls_page() -> Page:
    """The tip-audit page, byte for byte, with tip-audit's own exit code."""
    audit = _audit()
    return Page(_audit_code(audit), tip_audit.render(audit) + "\n")


def _walls_verdict() -> int:
    """The audit's own exit code, for the modes (`json`) that print rows instead of the page."""
    return _audit_code(_audit())


def _walls_rows() -> tuple[Row, ...]:
    """One row per validation wall: the metrology line as data."""
    return tuple(
        {"wall": name, "number": number, "sha": sha, "state": state, "read": read}
        for name, number, sha, state, read in _audit().walls
    )


# --- the table: one row per view -----------------------------------------------------------

VIEWS: tuple[View, ...] = (
    View(
        name="census",
        reads=("Makefile", "scripts/explain_targets.py", "harness/selftest.toml"),
        query=_census_rows,
        verdict=_census_verdict,
        brief=_census_brief,
        full=_census_full,
        full_budget_bytes=18243,
    ),
    View(
        name="walls",
        reads=("scripts/tip_stamps.json", "harness/knob_proofs.toml", "harness/selftest.toml"),
        query=_walls_rows,
        verdict=_walls_verdict,
        brief=_walls_page,
        full=_walls_page,
        full_budget_bytes=409,
    ),
)

BY_NAME: dict[str, View] = {view.name: view for view in VIEWS}


def json_lines(rows: Sequence[Row]) -> str:
    """The rows as JSONL: one object per line, keys sorted so two runs diff cleanly."""
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)


def page(view: View, mode: str) -> Page:
    """The one renderer: brief by default, `full` the long page, `json` the rows as data."""
    if mode == "json":
        rows = view.query()
        if not rows:
            return Page(2, "")
        return Page(view.verdict(), json_lines(rows))
    return view.full() if mode == "full" else view.brief()


def store_problem(view: View, root: Path = ROOT) -> str | None:
    """The refusal for a missing or empty store, or `None` when every store holds something."""
    for rel in view.reads:
        path = root / rel
        if not path.is_file() or path.stat().st_size == 0:
            state = "missing" if not path.is_file() else "empty"
            return (
                f"view {view.name}: store {rel} is {state} under {root} - nothing to read, "
                "refusing to answer empty"
            )
    return None


def _refuse(message: str) -> int:
    print(f"view: {message}", file=sys.stderr)
    return 2


def main(argv: Sequence[str] | None = None, root: Path = ROOT) -> int:
    """`make view ARGS="<view> [--full|--json]"`: the page on stdout, refusals on stderr (2)."""
    words = list(sys.argv[1:] if argv is None else argv)
    words = ["--full" if word == "--map" else word for word in words if word != "--brief"]
    parser = argparse.ArgumentParser(
        prog="view",
        description="One read verb: brief by default, --full the long page, --json the rows.",
    )
    parser.add_argument("name", nargs="?", metavar="VIEW", help=", ".join(BY_NAME))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--full", action="store_true", help="today's long page, byte for byte")
    group.add_argument("--json", action="store_true", help="the rows as data, one object per line")
    args = parser.parse_args(words)

    if args.name is None:
        return _refuse(f"no view named - views: {', '.join(BY_NAME)}")
    view = BY_NAME.get(args.name)
    if view is None:
        return _refuse(f"no such view {args.name!r} - views: {', '.join(BY_NAME)}")
    problem = store_problem(view, root)
    if problem:
        return _refuse(problem)
    mode = "json" if args.json else "full" if args.full else "brief"
    answer = page(view, mode)
    if answer.code == 2 and not answer.text:
        return _refuse(f"{view.name} has no rows to print")
    sys.stdout.write(answer.text)
    return answer.code


if __name__ == "__main__":
    raise SystemExit(main())
