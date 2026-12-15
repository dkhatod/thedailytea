"""`make reds`: every red this base carries, either fixed or accepted with an expiry.

**The rule, and why it is a rule.** Three lanes in one night each spent a turn proving a red was
"pre-existing, not mine" -- and each was right, and each was still standing on a broken floor. The
tax lands on every measurement after it, and the exception becomes permanent by being named. So a
red is **green-base debt**: it is `fixed`, or it is `accepted` with a reason, an owner and an
expiry, in the one file a reader looks at (`evidence/reds.jsonl`). "Pre-existing" is not a status.

**The three exits, and what each one means.**

* `0` -- nothing open, every acceptance is valid and in the future, and every red the suite reports
  has a row. The floor is clean *as recorded*.
* `1` -- an `untracked` red (in the suite, in no row: `UNTRACKED (new)`), an `open` row, an
  acceptance past its expiry (an expired acceptance **is** an open red), a row this reader cannot
  honour (no reason, no owner, no usable date, a `source` that is neither `red` nor `review`, a
  `red` row with no test, a `review` row that names one), or a row marked `fixed` whose test is red
  in this run (`STILL RED`: the row lied, or the fix was reverted). Each is the same fact: the
  floor has a red with no living answer.
* `2` -- it could not vouch for itself: the tree is dirty (its numbers are a lane's, not the
  branch's, the rule `report --check` and `scorecard --check` already follow), or there was no
  report to read. A run whose report says nothing is a measurement that did not happen, never
  `0 reds`.

**What it cannot see.** A red that no suite reports -- a hanging render killed by CI, a broken
deploy -- has no row here and is not counted; a row may also carry a `source: review` finding that
no test reports yet, which this reader counts as tracked but does not measure. That is the
inventory's job and this is the record.
A row fixed with no `closed` date is dated by `opened`, which is the honest reading of a row that
does not say when it closed; the week series is therefore a floor on the floor's cleanliness, not
a claim about it.

**What a row must say: `source`.** Every row declares `source: red` or `source: review`, and the
field has no default, because defaulting it is how the ambiguity it ends comes back.
* `source: red` -- a test in a suite reports this. The row names `test`, `suite` and `cause`.
* `source: review` -- nothing in a suite reports it: a reader, a review or a gate found it. The row
  names **no test** (a name for a test nobody runs is the invented data this ledger exists to
  record) and carries `found_by`: the date, which review found it, and what reports it -- a gate
  where a gate does, and "no test reports it" where nothing will.

Why a field rather than a non-empty check: seven rows carried `test: ""` on 15 Dec, thirteen more
carried `test: "review code-2: <id>"` with `suite: "static"`, and eight hid the same absence behind
a word (`test: "none"`, `test: "make verdict"`). Every one of them passed "test and suite and cause
are non-empty", because absence with a fig leaf is still absence. Naming a plausible test would
have been a lie the schema could not detect; the field states the kind instead, and an unknown or
missing `source` is refused (exit 1), never assumed -- the same rule coverage applies to `UNKNOWN`.
`scripts/tests/test_reds.py` reads the shipped ledger through `shape()` and asserts it carries both
kinds, so the review branch is proved by a green run rather than being the branch nobody took.

Usage:

    make reds                       # runs scripts/tests and harness/tests, then reads the ledger
    make reds ARGS=--json           # counts per ISO week, for a trend line
    make reds ARGS="--from <junit.xml>"   # reuse a report instead of running the suites
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT))

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The one record. Tracked, so an acceptance has history and a reviewer can see who promised what.
LEDGER = ROOT / "evidence" / "reds.jsonl"

#: The trees a red can be reported from: the same two the inventory was measured on.
SUITES = ("scripts/tests", "harness/tests")

#: What a `make reds` run costs at the outer bound; a suite that overruns is a red of its own.
RUN_TIMEOUT = 1800.0

#: The two provenances a row may declare, and the only two. There is **no default**: a missing
#: or unknown `source` is refused, because defaulting it is how the ambiguity it ends comes back.
SOURCES = ("red", "review")
STATES = frozenset({"open", "fixed", "accepted"})

#: An acceptance expires `EXPIRING_SOON` days from today; inside that window it is "this week".
EXPIRING_SOON = 7


@dataclass(frozen=True, order=True)
class Red:
    """One failing test, by the suite it ran in and its function name (params stripped)."""

    suite: str
    test: str

    def __str__(self) -> str:
        return f"{self.suite}::{self.test}"


#: The summary's id column, in characters: the widest id in the run wins, so no two columns
#: run together, and one space always follows it.
ID_WIDTH = 26


@dataclass
class Verdict:
    """What the ledger says today: the counts, the rows that need a reader, and the exit."""

    code: int
    today: dt.date = field(default_factory=dt.date.today)
    open: list[dict[str, Any]] = field(default_factory=list)
    accepted: list[dict[str, Any]] = field(default_factory=list)
    expired: list[dict[str, Any]] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    untracked: list[Red] = field(default_factory=list)
    regressed: list[dict[str, Any]] = field(default_factory=list)
    fixed_this_month: int = 0
    weeks: list[dict[str, Any]] = field(default_factory=list)

    def expiring_this_week(self) -> list[dict[str, Any]]:
        return [
            row for row in self.accepted if _expiry(row) - self.today <= dt.timedelta(EXPIRING_SOON)
        ]

    def text(self) -> str:
        soon = len(self.expiring_this_week())
        rows = (*self.open, *self.accepted)
        # The id column is the widest id, never the header's guess: a 33-char id printed
        # against `{'id':<26}` ran into its state (`…plain-check-trueaccepted`). A space follows
        # every cell, so an owner longer than its column floods rather than gluing.
        width = max([ID_WIDTH, *(len(str(row.get("id") or "-")) for row in rows)])
        lines = [
            f"Reds: {len(self.open)} open · {len(self.accepted)} accepted "
            f"({soon} expire{'s' if soon == 1 else ''} this week) · "
            f"{self.fixed_this_month} fixed this month"
        ]
        if self.accepted or self.open:
            lines.append(
                f"  {'id':<{width}} {'state':<11}{'expires':<12}{'owner':<22} {'source':<7} test"
            )
        for row in (*self.open, *self.accepted):
            lines.append(
                f"  {row.get('id') or '-'!s:<{width}} {row.get('state') or '-'!s:<11}"
                f"{_expiry_text(row):<12}{row.get('owner') or '-'!s:<22} "
                f"{row.get('source') or '-'!s:<7} "
                f"{row.get('suite') or '-'}::{row.get('test') or '-'}"
            )
        for said in self.refused:
            lines.append(f"REFUSED  {said}")
        for row in self.expired:
            lines.append(
                f"EXPIRED  {row['id']} — an acceptance past its expiry is an open red: "
                f"{_expiry(row).isoformat()} ({_reason(row)})"
            )
        for row in self.regressed:
            lines.append(
                f"STILL RED  {row.get('id') or '-'} — marked fixed, but "
                f"{row.get('suite') or '-'}::{row.get('test') or '-'} is red "
                "in this run: the row lied or the fix was reverted"
            )
        if self.untracked:
            lines.append("UNTRACKED (new) — reported by the suite and in no ledger row:")
            lines.extend(f"  {red}" for red in self.untracked)
            lines.append(
                "  fix it, or record it: evidence/reds.jsonl with a cause, an owner and an expiry"
            )
        return "\n".join(lines)

    def as_json(self) -> dict[str, Any]:
        return {
            "date": self.today.isoformat(),
            "open": len(self.open) + len(self.expired) + len(self.refused),
            "accepted": len(self.accepted),
            "fixed_this_month": self.fixed_this_month,
            "untracked": [str(red) for red in self.untracked],
            "regressed": [str(row["id"]) for row in self.regressed],
            "refused": self.refused,
            "expired": [str(row["id"]) for row in self.expired],
            "weeks": self.weeks,
            "trend": (
                f"{len(self.weeks)} data points"
                if len(self.weeks) > 1
                else "1 data point (no series yet)"
            ),
            "code": self.code,
        }


@dataclass
class Job:
    """Everything `main` needs that is not an argument: the ledger, a report, now, and the tree."""

    ledger: Path = LEDGER
    report: Path | None = None
    today: str | None = None
    dirty: bool = False


def read(path: Path) -> list[dict[str, Any]]:
    """Every row, in file order. A line the reader cannot parse refuses the run (exit 2)."""
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        said = line.strip()
        if not said or said.startswith("#"):
            continue
        row = json.loads(said)
        row.setdefault("_line", f"{path.name}:{number}")
        rows.append(row)
    return rows


def _bare(name: str) -> str:
    """`test_x[arm-1]` -> `test_x`: a cause belongs to the test, not to one parametrised arm."""
    return name.split("[", 1)[0]


def _red_of(case: ET.Element) -> Red:
    """The red one testcase names, from whichever of the three shapes pytest wrote.

    1. `file="scripts/tests/test_x.py"` -- a test that ran; the suite is the file's directory.
    2. `classname="scripts.tests.test_x"` -- the same, from the dotted name (pytest here writes
       `classname` and `name` and **no** `file` attribute at all: measured on this repo's report).
    3. `classname="" name="harness.tests.test_capacity"` -- a module that could not even be
       imported (`--continue-on-collection-errors`), named by *file*: a whole tree's red, and the
       one shape a ledger must not have a hole where the worst red is.
    """
    name = case.get("name") or "unknown"
    classname = case.get("classname") or ""
    file = case.get("file") or ""
    if classname and "." in classname:
        return Red(suite=classname.rsplit(".", 1)[0].replace(".", "/"), test=_bare(name))
    if not classname and "." in name:
        suite, module = name.rsplit(".", 1)
        return Red(suite=suite.replace(".", "/"), test=f"{module}.py")
    if "/" in file:
        return Red(suite=str(Path(file).parent.as_posix()), test=_bare(name))
    return Red(suite=file or classname or "unknown", test=_bare(name))


def discover(report: Path) -> set[Red]:
    """The reds in one pytest JUnit report: a `failure`, an `error` or a collection error."""
    # The report is pytest's own output from this tree, never a file from elsewhere: S314's
    # vulnerable-parser warning is about untrusted XML, and this reader is handed our own run.
    tree = ET.parse(report).getroot()  # noqa: S314 - our own run's report, not untrusted input
    found: set[Red] = set()
    for case in tree.iter("testcase"):
        if not any(case.find(tag) is not None for tag in ("failure", "error")):
            continue
        found.add(_red_of(case))
    return found


def _date(value: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _expiry(row: dict[str, Any]) -> dt.date:
    accepted = row.get("accepted") or {}
    return _date(accepted.get("expiry")) or dt.date.min


def _expiry_text(row: dict[str, Any]) -> str:
    return _expiry(row).isoformat() if row.get("state") == "accepted" else "-"


def _reason(row: dict[str, Any]) -> str:
    return str((row.get("accepted") or {}).get("reason") or "no reason recorded")


def _week_start(one: dt.date) -> dt.date:
    return one - dt.timedelta(one.weekday())


def _week_end(one: dt.date) -> dt.date:
    return _week_start(one) + dt.timedelta(6)


def _history(
    rows: Iterable[dict[str, Any]], today: dt.date, verdict: Verdict
) -> list[dict[str, Any]]:
    """`open` and `accepted` at each ISO week from the first row to this one, so it is a series.

    A row is live in a week when it opened on or before that week's last day and has not closed
    by it (a row with no `closed` date never closes). Its *current* state decides which column:
    today's ledger is the only state this file knows, so the series is the floor's record read
    backwards, not a reconstruction of what a reader saw that week. Said here, not implied.
    """
    dated: list[tuple[dict[str, Any], dt.date]] = []
    for row in rows:
        opened = _date(row.get("opened"))
        if opened is not None:
            dated.append((row, opened))
    if not dated:
        return []
    weeks: list[dict[str, Any]] = []
    week = min(_week_start(opened) for _, opened in dated)
    while week <= _week_start(today):
        end = _week_end(week)
        live = [
            row
            for row, opened in dated
            if opened <= end and (not row.get("closed") or (_date(row["closed"]) or end) > end)
        ]
        open_ids = {str(row.get("id")) for row in (*verdict.open, *verdict.expired)}
        accepted_ids = {str(row.get("id")) for row in verdict.accepted}
        weeks.append(
            {
                "week": week.isoformat(),
                "open": sum(1 for row in live if str(row.get("id")) in open_ids),
                "accepted": sum(1 for row in live if str(row.get("id")) in accepted_ids),
            }
        )
        week += dt.timedelta(7)
    return weeks


def evaluate(
    rows: Sequence[dict[str, Any]], live: set[Red], *, today: dt.date | None = None
) -> Verdict:
    """The ledger against the suite: which rows need a reader, which reds need a row."""
    today = today or dt.date.today()
    month = (today.year, today.month)
    verdict = Verdict(code=0, today=today)
    tracked = {_bare(str(row["test"])) for row in rows if str(row.get("test") or "").strip()}

    for row in rows:
        problem = shape(row)
        if problem:
            # A row this reader cannot honour is refused, whatever its state: the run is exit 1
            # and the row is named. It is not also counted as open or accepted -- an unreadable
            # row is not a measured one.
            verdict.refused.append(f"{row.get('id')} ({row.get('_line')}): {problem}")
            continue
        state = row.get("state")
        if state not in STATES:
            verdict.refused.append(
                f"{row.get('id')} ({row.get('_line')}): state {state!r} is not one of"
                f" {sorted(STATES)}"
            )
        elif state == "open":
            verdict.open.append(row)
        elif state == "accepted":
            problem = _refusal(row)
            if problem:
                verdict.refused.append(f"{row.get('id')} ({row.get('_line')}): {problem}")
            elif _expiry(row) < today:
                verdict.expired.append(row)
            else:
                verdict.accepted.append(row)
        else:
            when = _date(row.get("closed")) or _date(row.get("opened"))
            if when and (when.year, when.month) == month:
                verdict.fixed_this_month += 1

    verdict.untracked = sorted(red for red in live if red.test not in tracked)
    fixed = {
        _bare(str(row["test"])): row
        for row in rows
        if row.get("state") == "fixed" and str(row.get("test") or "").strip()
    }
    verdict.regressed = sorted(
        (fixed[red.test] for red in live if red.test in fixed), key=lambda row: str(row.get("id"))
    )
    verdict.weeks = _history(rows, today, verdict)
    problem = bool(
        verdict.untracked or verdict.open or verdict.expired or verdict.refused or verdict.regressed
    )
    verdict.code = 1 if problem else 0
    return verdict


def shape(row: dict[str, Any]) -> str:
    """Why this row is not well formed, or `""` when it is: the ledger's own rule, in one place.

    A `red` is reported by a test in a suite, so its row names the test, the suite and the cause.
    A `review` is reported by nothing in a suite -- a reader, a review or a gate found it -- so its
    row names no test (a name for a test nobody runs is the invented data this ledger exists to
    record) and carries `found_by`: the date and which review found it.

    `source` itself has no default. A row that does not say which kind it is gets refused, because
    a default is exactly how a review row's empty `test` became indistinguishable from a field
    nobody filled in: absence is not a statement.
    """
    source = row.get("source")
    if source not in SOURCES:
        return (
            f"source {source!r} is not one of {list(SOURCES)}: every row says which it is, "
            "and nothing is assumed -- absence is not a statement"
        )
    if source == "red":
        missing = [one for one in ("test", "suite", "cause") if not str(row.get(one) or "").strip()]
        if missing:
            return f"red row with no {', no '.join(missing)}: a test reports a red, so it is named"
        return ""
    named = [one for one in ("test", "suite") if str(row.get(one) or "").strip()]
    if named:
        return (
            f"review row names a {' and a '.join(named)}: nothing reports a review, and a name "
            "for a test nobody runs is the invented data this ledger exists to record"
        )
    found_by = str(row.get("found_by") or "").strip()
    if not found_by:
        return "review row with no found_by: say the date and which review found it"
    if _date(found_by[:10]) is None or len(found_by) < 13:
        return f"review row whose found_by {found_by!r} is not 'YYYY-MM-DD <which review>'"
    return ""


def _refusal(row: dict[str, Any]) -> str:
    """Why an accepted row cannot be honoured, or an empty string when it can."""
    accepted = row.get("accepted") or {}
    missing = [one for one in ("reason", "expiry") if not accepted.get(one)]
    if missing:
        return f"accepted row with no {', no '.join(missing)}"
    if not row.get("owner"):
        return "accepted row with no owner"
    if _date(accepted.get("expiry")) is None:
        return f"accepted row whose expiry {accepted.get('expiry')!r} is not a YYYY-MM-DD date"
    return ""


def report_of(suites: Sequence[str] = SUITES) -> Path | None:
    """Run the suites once and return the JUnit report; `None` when the run wrote none."""
    name = Path(tempfile.mkdtemp(prefix="reds-")) / "junit.xml"
    done = proc_run(
        [
            sys.executable,
            "-m",
            "pytest",
            *suites,
            "-q",
            "--no-header",
            "-p",
            "no:randomly",
            # A module that cannot import is *a red*, not an unreadable run: without this pytest
            # exits 2 and writes no report at all, so the worst red a tree can carry (a suite that
            # collects nothing) would be the one this tool cannot see.
            "--continue-on-collection-errors",
            f"--junitxml={name}",
        ],
        cwd=ROOT,
        timeout=RUN_TIMEOUT,
    )
    # pytest's own 1 means "there were reds", which is this tool's subject, not its failure;
    # 2 (interrupted, a collection error) and proc.TIMEOUT mean no report can be trusted.
    if done.code in (0, 1) and name.is_file():
        return name
    last = done.output.strip().splitlines()[-1] if done.output.strip() else "no output"
    print(
        f"reds: the suite did not produce a report to read (exit {done.code}); {last}",
        file=sys.stderr,
    )
    return None


def dirty(root: Path = ROOT) -> bool:
    """Whether this tree has uncommitted work: its reds are a lane's, not the branch's."""
    done = proc_run(("git", "status", "--porcelain"), cwd=root, timeout=60)
    return bool(done.stdout.strip())


def main(argv: Sequence[str] | None = None, job: Job | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Every red this base carries: fixed, or accepted with a reason and an expiry."
    )
    parser.add_argument("--json", action="store_true", help="counts per ISO week, for a trend line")
    parser.add_argument("--ledger", type=Path, default=None, help=f"the record (default {LEDGER})")
    parser.add_argument(
        "--from",
        dest="report",
        type=Path,
        default=None,
        help="a JUnit report to read instead of running",
    )
    parser.add_argument(
        "--suites",
        nargs="+",
        default=list(SUITES),
        help=f"the trees to run (default {' '.join(SUITES)})",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    job = job or Job(dirty=dirty())
    if job.dirty:
        print(
            "reds: exit 2 — this tree has uncommitted work, so its reds are a lane's, not the "
            "branch's: commit or stash first",
            file=sys.stderr,
        )
        return 2

    ledger = args.ledger or job.ledger
    try:
        rows = read(ledger)
    except (OSError, json.JSONDecodeError) as error:
        print(f"reds: exit 2 — the ledger could not be read: {error}", file=sys.stderr)
        return 2

    report = args.report or job.report or report_of(args.suites)
    if report is None or not Path(report).is_file():
        print(f"reds: exit 2 — no report to read at {report}", file=sys.stderr)
        return 2
    try:
        live = discover(Path(report))
    except ET.ParseError as error:
        print(f"reds: exit 2 — {report} is not a JUnit report: {error}", file=sys.stderr)
        return 2

    verdict = evaluate(rows, live, today=_date(job.today) or dt.date.today())
    if args.json:
        print(json.dumps(verdict.as_json(), indent=2, sort_keys=False))
    else:
        print(verdict.text())
    return verdict.code


if __name__ == "__main__":
    sys.exit(main())
