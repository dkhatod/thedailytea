"""The one read verb: `make view ARGS="<view> [--full|--json]"`, named views as data.

`docs/projection-layer-design.md` §5 is the design: one entry point, not a framework. A **view is
a row of data** in `VIEWS` -- its name, the stores it reads, its rows and its renderers -- and the
renderer is one function (`page`). The default is the brief (a screen, ≤ 512 B); `--full` is
today's long page, byte-identical while it exists; `--json` is the rows as data, one JSON object
per line. `--map` is accepted as an alias of `--full` and `--brief` as a no-op for callers that
spell it (the default *is* the brief; neither is a declared flag, so the flag survey's count of
declared brief flags stays zero and `--map` is the only alias a caller spelled before this verb).

Nothing here restates a count or a page: each row hands the verb the renderer that already owns
it (`explain_brief` for the census brief and map, `tip_audit` for the walls page, `escapes` for
the failures page and rows, `harness/bin/claims.py` for the claims page and rows), so the view
cannot drift from the page it stands in for. A view's
`full_budget_bytes` is its first measured size; `scripts/tests/test_view.py` pins brief (≤ 512 B),
full (== the budget and, for the
census, the live baseline in `evidence/projection/census.json`) and the JSON rows, and proves a
drifted answer reds.

**Refusal rules (design §5, the same shape every page tool has):**

- an unknown view, an unreadable flag or no view at all is a refusal with **exit 2**, naming what
  was asked and what exists -- never an empty table with exit 0;
- a **missing or empty store** is a refusal with **exit 2** ("nothing to read"), never a brief
  that reads clean because there was nothing behind it;
- the catalogue's own exit code is the census view's (3 when a gate cannot name its decision), the
  audit's is the walls view's (1 on a red or unchecked staleness), the escapes reading's is the
  failures view's (2 when a ledger cannot be read or nothing is measurable) and the claim
  register's is the claims view's (0 a register with predictions, 2 no register or none that
  parses), **in every mode** (brief, full, json, map), so a caller of the view gets the same
  verdict as a caller of the tool.

**What `claims` cannot see.** It folds the two orphans of design §4's `claims` view, but only the
register half is inside the tree: `scripts/lanes.py` reads the clone-shared lane ledger in
`<git-common-dir>/tea-lanes` (or `$TDTOBS_LANES_DIR`), which is mutable and per-clone, so this
verb does not read it -- `make lanes` stays that half's page. The register's retro-fit guard,
`--check` and `--score` need git and are not run here; a line that is not a prediction and not an
outcome is counted by the owner's own page, never repaired, and a register whose rows all fail to
parse has no prediction and exits 2.

**What `failures` cannot see.** It reads the two ledgers and git through `escapes.read`: a red no
suite has reported into `evidence/reds.jsonl` has no row, and today's live suite (the
untracked/regressed half `scripts/reds.py` runs pytest for) is not run here. A review finding with
no `at` date cannot be placed in any window; a reds row with no `introduced_at`, an unresolvable
entry sha or no named reporting guard is counted as a gap (`existed: null`), never as an escape.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import io
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

if TYPE_CHECKING:
    import escapes  # pyrefly: ignore[missing-import]
    import tip_audit  # pyrefly: ignore[missing-import]

#: A brief is one screen. The design's ceiling; a view whose brief outgrows it reds in its test.
BRIEF_BUDGET_BYTES = 512


class Page(NamedTuple):
    """One rendered answer: the exit code it carries and the exact bytes to write (newline in)."""

    code: int
    text: str


Row = dict[str, object]


class _AnsweredRows(tuple[Row, ...]):
    code: int

    def __new__(cls, rows: Sequence[Row], code: int) -> _AnsweredRows:
        self = super().__new__(cls, rows)
        self.code = code
        return self


@dataclass(frozen=True)
class View:
    """One named view: what it reads, its rows, its three renderings, its pinned full size."""

    name: str
    reads: tuple[str, ...]
    query: Callable[[Path], tuple[Row, ...]]
    verdict: Callable[[Path], int]
    brief: Callable[[Path], Page]
    full: Callable[[Path], Page]
    full_budget_bytes: int


# --- census: the explain catalogue ---------------------------------------------------------


def _census_rows(_root: Path = ROOT) -> tuple[Row, ...]:
    """One row per catalogued entry: the gates, the aliases and the declared non-gates."""
    import explain_gates  # pyrefly: ignore[missing-import]
    import explain_targets  # pyrefly: ignore[missing-import]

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


def _census_brief(_root: Path = ROOT) -> Page:
    """The explain brief, byte for byte: `explain_brief` owns the words, the census its code."""
    import explain  # pyrefly: ignore[missing-import]
    import explain_brief  # pyrefly: ignore[missing-import]

    code, census = explain.render_census()
    return Page(code, explain_brief.render_brief(census) + "\n")


def _census_full(_root: Path = ROOT) -> Page:
    """The whole explain map, byte for byte: the long page `--map` prints today."""
    import explain  # pyrefly: ignore[missing-import]
    import explain_brief  # pyrefly: ignore[missing-import]

    code, census = explain.render_census()
    return Page(code, explain_brief.render(explain.render_map(), census) + "\n")


def _census_verdict(_root: Path = ROOT) -> int:
    """The census's own exit code, for the modes (`json`) that print rows instead of the page."""
    import explain  # pyrefly: ignore[missing-import]

    return explain.render_census()[0]


# --- walls: tip-audit's page ---------------------------------------------------------------


def _audit() -> tip_audit.Audit:
    """The five checks and the staleness certificate, run the way `tip_audit.main` runs them."""
    import tip_audit  # pyrefly: ignore[missing-import]

    audit = tip_audit.run_checks()
    tip_audit.certs(audit)
    return audit


def _audit_code(audit: tip_audit.Audit) -> int:
    """The audit's own exit code: 1 on a red check or an unchecked staleness certificate."""
    return 1 if audit.failures or not audit.staleness_checked else 0


def _walls_page(_root: Path = ROOT) -> Page:
    """The tip-audit page, byte for byte, with tip-audit's own exit code."""
    import tip_audit  # pyrefly: ignore[missing-import]

    audit = _audit()
    return Page(_audit_code(audit), tip_audit.render(audit) + "\n")


def _walls_verdict(_root: Path = ROOT) -> int:
    """The audit's own exit code, for the modes (`json`) that print rows instead of the page."""
    return _audit_code(_audit())


def _walls_answer(_root: Path = ROOT) -> _AnsweredRows:
    """One audit with its wall rows and exit code together."""
    audit = _audit()
    rows = tuple(
        {"wall": name, "number": number, "sha": sha, "state": state, "read": read}
        for name, number, sha, state, read in audit.walls
    )
    return _AnsweredRows(rows, _audit_code(audit))


def _walls_rows(_root: Path = ROOT) -> tuple[Row, ...]:
    """One row per validation wall: the metrology line as data."""
    return _walls_answer()


# --- failures: the escapes page and the reds ledger rows ------------------------------------


def _failures_answer(root: Path = ROOT) -> escapes.Answer | None:
    """The escapes reading over both ledgers under `root`, or `None` when one cannot be read."""
    import escapes  # pyrefly: ignore[missing-import]

    return escapes.read(root)


def _failures_code(answer: escapes.Answer | None) -> int:
    """Escapes' own exit code: 0 when the ledgers support a reading, 2 when nothing is."""
    return 0 if answer is not None and answer.measured() else 2


def _failures_brief(root: Path = ROOT) -> Page:
    """The rate line alone -- the numerator, the denominator and the window's rate, one screen."""
    answer = _failures_answer(root)
    if answer is None:
        return Page(2, "")
    import escapes  # pyrefly: ignore[missing-import]

    return Page(_failures_code(answer), escapes.rate_line(answer) + "\n")


def _failures_full(root: Path = ROOT) -> Page:
    """`scripts/escapes.py`'s page, byte for byte, with escapes' own exit code."""
    answer = _failures_answer(root)
    if answer is None:
        return Page(2, "")
    import escapes  # pyrefly: ignore[missing-import]

    return Page(_failures_code(answer), escapes.render(answer) + "\n")


def _failures_verdict(root: Path = ROOT) -> int:
    """Escapes' exit code, for the modes (`json`) that print rows instead of the page."""
    return _failures_code(_failures_answer(root))


def _failures_rows(root: Path = ROOT) -> tuple[Row, ...]:
    """One row per reds defect in the window: the escape reading as data."""
    answer = _failures_answer(root)
    if answer is None:
        return ()
    rows = tuple(
        {
            "kind": "defect",
            "id": one.id,
            "source": one.source,
            "opened": one.opened,
            "introduced_at": one.entered,
            "guard": one.guard.label if one.guard else None,
            "existed": one.existed,
            "escape": one.escape,
            "gap": one.gap,
        }
        for one in answer.defects
    )
    return _AnsweredRows(rows, _failures_code(answer))


# --- claims: the claim register's page and rows (harness/bin/claims.py only) ---------------


def _claims_owner() -> ModuleType:
    """The register's owner, imported from `harness/bin`: what reads it does not vary by root."""
    path = str(ROOT / "harness" / "bin")
    if path not in sys.path:
        sys.path.append(path)
    import claims as owner  # pyrefly: ignore[missing-import]

    return owner


def _claims_tool(root: Path = ROOT) -> tuple[int, str]:
    """`harness/bin/claims.py --file <root>/claims.jsonl`'s own page and exit code, captured."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(io.StringIO()):
        code = _claims_owner().main(["--file", str(root / "claims.jsonl")])
    return code, buffer.getvalue()


def _claims_brief(root: Path = ROOT) -> Page:
    """The resolved line alone: how many predictions have an outcome, the denominator beside it."""
    code, text = _claims_tool(root)
    first = text.splitlines()[0] if text else ""
    return Page(code, first + "\n" if first else "")


def _claims_full(root: Path = ROOT) -> Page:
    """`harness/bin/claims.py`'s listing page, byte for byte, with claims' own exit code."""
    code, text = _claims_tool(root)
    return Page(code, text)


def _claims_verdict(root: Path = ROOT) -> int:
    """Claims' exit code in list mode, for the modes (`json`) that print rows instead of a page."""
    return _claims_tool(root)[0]


def _claims_rows(root: Path = ROOT) -> tuple[Row, ...]:
    """One row per prediction in the register, with the verdict its outcomes resolved to."""
    owner = _claims_owner()
    predictions, judgements, _broken = owner.load(root / "claims.jsonl")
    latest = owner._verdicts(judgements)
    today = datetime.datetime.now(datetime.UTC).date()
    resolved = {id(item["row"]) for item in owner._resolved(predictions, latest, today)}
    rows: list[Row] = []
    for row in predictions:
        ident = row.get("id")
        verdict = latest.get(ident) if isinstance(ident, str) else None
        rows.append(
            {
                "kind": "claim",
                "id": ident,
                "lane": row.get("lane"),
                "confidence": owner._confidence(row),
                "written": row.get("written"),
                "expires": row.get("expires"),
                "verdict": verdict.get("verdict") if isinstance(verdict, dict) else None,
                "resolved": id(row) in resolved,
            }
        )
    return tuple(rows)


# --- the table: one row per view -----------------------------------------------------------

VIEWS: tuple[View, ...] = (
    View(
        name="census",
        reads=("Makefile", "scripts/explain_targets.py", "harness/selftest.toml"),
        query=_census_rows,
        verdict=_census_verdict,
        brief=_census_brief,
        full=_census_full,
        full_budget_bytes=21809,
    ),
    View(
        name="walls",
        reads=("scripts/tip_stamps.json", "harness/parameter_proofs.toml", "harness/selftest.toml"),
        query=_walls_rows,
        verdict=_walls_verdict,
        brief=_walls_page,
        full=_walls_page,
        full_budget_bytes=413,
    ),
    View(
        name="failures",
        reads=("evidence/reds.jsonl", "evidence/reviews.jsonl"),
        query=_failures_rows,
        verdict=_failures_verdict,
        brief=_failures_brief,
        full=_failures_full,
        full_budget_bytes=7051,
    ),
    View(
        name="claims",
        reads=("claims.jsonl",),
        query=_claims_rows,
        verdict=_claims_verdict,
        brief=_claims_brief,
        full=_claims_full,
        full_budget_bytes=504,
    ),
)

BY_NAME: dict[str, View] = {view.name: view for view in VIEWS}


def json_lines(rows: Sequence[Row]) -> str:
    """The rows as JSONL: one object per line, keys sorted so two runs diff cleanly."""
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)


def page(view: View, mode: str, root: Path = ROOT) -> Page:
    """The one renderer: brief by default, `full` the long page, `json` the rows as data."""
    if mode == "json":
        rows = view.query(root)
        if not rows:
            return Page(2, "")
        code = rows.code if isinstance(rows, _AnsweredRows) else view.verdict(root)
        return Page(code, json_lines(rows))
    return view.full(root) if mode == "full" else view.brief(root)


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
    answer = page(view, mode, root)
    if answer.code == 2 and not answer.text:
        return _refuse(f"{view.name} has no rows to print")
    sys.stdout.write(answer.text)
    return answer.code


if __name__ == "__main__":
    raise SystemExit(main())
