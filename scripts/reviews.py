"""`make reviews` / `make crit`: the seventh artefact of the kit, and the only one that disagrees.

**Why a ledger and not a folder of essays.** Every other artefact measures; this one overrules the
author. On 14 Dec one review found seven checks running in no workflow, an `AGENTS.md` claim false
in three copies, six instruments invoked by nothing and a `capacity-report` printing `—` with exit
0 — and in each case the author's own summary was confident and wrong. A finding that lives in a
paragraph nobody tracks is a diary. So every review is **a row**, and three rules make the rows
outlive the prose that produced them:

* **A review is of a sha.** `subject_sha` names the bytes the reviewer read. `--check` reds when
  that object is not in this repository (a review of nothing certifies nothing) and `--due` marks
  the row `STALE` when the subject has moved past it — the same rule as `make cover` and the
  exhibit's links.
* **An unaddressed finding is a `reds` row, not a paragraph.** A finding names its `ref`; the
  finding is *tracked* when `evidence/reds.jsonl` holds a row with that `id`. `--check` reds on a
  finding that is untracked and not explicitly `addressed`.
* **`addressed` is legal only where the row is already quarantined** — `backfilled: true` (a
  review that predates the ledger) or `independence: not_applicable (author)` (a self-review,
  which the coverage count refuses to count anyway). An independent review may not discharge its
  own findings: that is exactly the move the ledger exists to make impossible.
* **Every finding says who caught it.** `caught_by` is `gate`, `review` or `owner` — the class of
  instrument that found it — or `null` where the row's own text proves none of the three. The
  ledger prints the tally **with its denominator** (`gate 2/6 (33%) · review 3/6 · owner
  1/6 · nm 1`) and names the largest `review` class, so the next instrument has a target rather
  than a hunch. `null` is not a fourth class: it is the record refusing to guess, and the `nm`
  count is printed beside the denominator so an author cannot hide behind it.

**The three exits, and what each one means.**

* `0` — every row is schema-valid, its `subject_sha` exists, and every finding is tracked or
  discharged. For `--due`: nothing expired. For `crit`: the critique was recorded.
* `1` — a row this reader cannot honour (`MISSING expires`, an invented verdict, `independence:
  self`, a finding nobody tracks) or, under `--due`, a review past its expiry. An expired review
  **is** an untrustworthy one, for the same reason an expired acceptance is an open red.
* `2` — it could not vouch for itself: the ledger is unreadable, the repository cannot answer a
  question asked of it, or `crit` was pointed at something that is not a rendered page.

**What it cannot see.** It cannot prove absence — a reviewer who missed a defect is not evidence
that there is none. It cannot tell whether a `trustworthy` verdict was earned, only that the
reviewer signed one on bytes that still exist. It cannot audit a `caught_by` claim: a reviewer who
writes `gate` may be wrong about which instrument red'd first, and the field counts the class that
*found* a defect, not the gate that could have. **The two questions live in two
commands**: `--check`
proves `subject_sha` exists and `--due` proves it is still current, so a `--check`-only run is green
on a review of a tree that has moved — ask both, which is what `make verify-docs` does in a review
lane. A `backfilled` row is bound by its expiry alone (`--due` does not ask whether its subject has
moved), because its sha names the tree it was reviewed on rather than a claim about today. And a
`crit` row is recorded when the questions are printed, before the reviewer writes a word: an
unanswered critique sits in the ledger as `not yet worth reading` until a human edits it or its
expiry passes, and nothing here can force that edit. The page critique is the one artefact that can
overrule a pixel count, and a row is not the looking.

Usage:

    make reviews                    # every row: verdict, expiry, findings, the sha it is of
    make reviews ARGS=--due         # stale or expiring rows; exit 1 when one is past its expiry
    make reviews ARGS=--check       # exit 1 on a missing sha, a broken row, an untracked finding,
                                    # or a finding that does not say who caught it
    make crit PAGE=<path>           # the five questions, on a real rendered page
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT))

from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]

#: The one record. Tracked, so a review has history and a reader can see who signed what.
LEDGER = ROOT / "evidence" / "reviews.jsonl"
#: The ledger a finding must reach to be tracked. A finding with no row here is a diary entry.
REDS = ROOT / "evidence" / "reds.jsonl"

#: The three verdicts `REVIEW.md` fixes. Anything else is an essay, and an essay cannot be counted.
VERDICTS = (
    "trustworthy",
    "trustworthy with the stated gap",
    "not yet worth reading",
)
#: `self` is not a value: a review of the reviewer's own work is a second opinion, never a review.
SELF = "self"
#: Who caught a finding: the closed set the row's own text can prove. `nm` is not a member — a
#: finding whose record proves none of these is `null`, which is excluded from every denominator.
CAUGHT = ("gate", "review", "owner")
#: What an unproven finding prints as: a count beside the denominator, never a part of it.
NOT_MEASURED = "nm"
#: A finding with no `caught_by` key at all, which is a red rather than a not-measured.
MISSING = object()
#: The key `--check` treats as load-bearing: a review with no expiry certifies a tree for ever.
REQUIRED = ("id", "subject", "subject_sha", "reviewer", "grid", "verdict", "expires")
#: Inside this window a review is "expiring", and `--due` names it before it reds.
EXPIRING_SOON = 14
#: What a page critique is allowed to point at: an artefact a browser or a viewer rendered.
PAGE_SUFFIXES = (".html", ".htm", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".pdf")
#: The art grid, verbatim from `REVIEW.md`. One line each; the reviewer looks and writes.
CRIT_QUESTIONS = (
    "what did you see first",
    "what did you skip",
    "what could you not tell",
    "what would you cut",
    "what would you keep",
)


@dataclass(frozen=True)
class Problem:
    """One thing wrong with one row, said the way `--check` prints it."""

    row: str
    code: str
    says: str

    def __str__(self) -> str:
        return f"{self.code}  {self.row} — {self.says}"


@dataclass
class Ledger:
    """What the ledger says today: rows, what is due, who caught what, and the exit."""

    rows: list[dict[str, Any]] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    due: list[str] = field(default_factory=list)
    expired: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    recall: dict[str, int] = field(default_factory=dict)
    measured: int = 0
    unproven: int = 0

    def __post_init__(self) -> None:
        """Tally who caught each finding, once, so no caller has to remember to."""
        self.recall = dict.fromkeys(CAUGHT, 0)
        for row in self.rows:
            for finding in _findings(row):
                caught = finding["caught_by"]
                if caught in CAUGHT:
                    self.recall[str(caught)] += 1
                    self.measured += 1
                elif caught is None:
                    self.unproven += 1

    def counted(self) -> list[dict[str, Any]]:
        """The rows a coverage total may use: a backfilled or author row is a record, not a
        claim."""
        return [row for row in self.rows if not _quarantined(row)]

    def recall_line(self) -> str:
        """`gate 2/6 (33%) · review 3/6 · owner 1/6 · nm 1` — never a percentage without its
        denominator, never a denominator without the count that was left out of it."""
        measured = self.measured
        percent = f" ({round(100 * self.recall.get('gate', 0) / measured)}%)" if measured else ""
        return " · ".join(
            [
                f"gate {self.recall.get('gate', 0)}/{measured}{percent}",
                f"review {self.recall.get('review', 0)}/{measured}",
                f"owner {self.recall.get('owner', 0)}/{measured}",
                f"{NOT_MEASURED} {self.unproven}",
            ]
        )

    def next_gate(self) -> str:
        """The largest `review` class: the one line that turns the ratio into a target."""
        counts: dict[str, int] = {}
        for row in self.rows:
            for finding in _findings(row):
                if finding["caught_by"] == "review":
                    counts[_class(row)] = counts.get(_class(row), 0) + 1
        if not counts:
            return "next gate: NOT MEASURED (no review-caught finding in the ledger)"
        most = max(counts.values())
        leaders = [name for name, count in counts.items() if count == most]
        tied = f" (tied with {', '.join(leaders[1:])})" if len(leaders) > 1 else ""
        return f"gate should own next: {leaders[0]} — {most} review-caught finding(s){tied}"

    def line(self) -> str:
        counted = self.counted()
        backfilled = len(self.rows) - len(counted)
        findings = sum(len(_findings(row)) for row in counted)
        return (
            f"Reviews: {len(self.rows)} row(s) · {len(counted)} counted ({backfilled} quarantined "
            f"as backfilled or author) · {findings} finding(s) in counted rows · "
            f"{len(self.due)} due · {len(self.expired)} expired · {len(self.problems)} problem(s)"
        )

    def text(self) -> str:
        lines = [
            f"  {'id':<38}{'verdict':<34}{'expires':<12}{'findings':<10}subject @ sha",
        ]
        for row in self.rows:
            mark = " (backfilled)" if row.get("backfilled") else ""
            lines.append(
                f"  {row.get('id')!s:<38}{row.get('verdict')!s:<34}"
                f"{row.get('expires')!s:<12}"
                f"{len(_findings(row)):<10}"
                f"{row.get('subject')} @ {str(row.get('subject_sha'))[:9]}{mark}"
            )
        for said in self.due:
            lines.append(f"DUE      {said}")
        for said in self.expired:
            lines.append(
                f"EXPIRED  {said} — a review past its expiry is not a review: re-run it at the "
                "subject's current sha, or record what changed"
            )
        for problem in self.problems:
            lines.append(f"PROBLEM  {problem}")
        return "\n".join(lines)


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


def _findings(row: dict[str, Any]) -> list[dict[str, Any]]:
    """The findings as `{ref, text, caught_by}`. A bare string is legal, can never be tracked by
    ref, and can never say who caught it."""
    out: list[dict[str, Any]] = []
    for one in row.get("findings") or []:
        if isinstance(one, dict):
            out.append(
                {
                    "ref": str(one.get("ref") or ""),
                    "text": str(one.get("text") or ""),
                    "caught_by": one.get("caught_by", MISSING),
                }
            )
        else:
            out.append({"ref": "", "text": str(one), "caught_by": MISSING})
    return out


def _class(row: dict[str, Any]) -> str:
    """The class a finding belongs to: the subject the row reviewed, cut at its first aside.

    The class is not invented here. The row already names the artefact it read, so a count over
    rows is a count over subjects rather than over a hunch: `scripts/facts.py` and `make selftest`
    are classes, and a gate can own one of them.
    """
    subject = str(row.get("subject") or row.get("id") or "unclassified")
    for aside in (" (", " — ", " @ "):
        subject = subject.split(aside)[0]
    return subject.strip() or "unclassified"


def _quarantined(row: dict[str, Any]) -> bool:
    """A row no coverage total may use: backfilled from before the ledger, or the author's own."""
    return bool(row.get("backfilled")) or str(row.get("independence") or "").startswith(
        "not_applicable (author)"
    )


def _date(value: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _git(root: Path, *args: str) -> tuple[int, str]:
    """`git` in `root`: its exit code and its first stderr/stdout line, never a traceback.

    `harness.core.proc.run` rather than `subprocess`, because `harness/tests/`
    `test_primitive_duplication` owns how many raw runners `scripts/` carries and its answer
    is "no new ones". A repository that is not there comes back as a nonzero code, which is
    exactly what the callers want to hear.
    """
    done = proc_run(("git", *args), cwd=root, timeout=60)
    said = str(done.stderr or done.stdout).strip().splitlines()
    return done.code, said[0] if said else ""


def exists(root: Path, sha: str) -> bool:
    """Whether `sha` is a commit here: the one fact that makes a review reproducible."""
    code, _ = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    return code == 0


def moved(root: Path, sha: str, subject: str) -> bool:
    """Whether the subject has a commit after `sha` — the `STALE` question `--due` asks."""
    code, out = _git(root, "log", "--oneline", f"{sha}..HEAD", "--", subject)
    if code != 0:
        return True
    return bool(out.strip())


def _tracked(reds: Iterable[dict[str, Any]]) -> set[str]:
    """The findings a `reds` row names, by `id`: the only way prose becomes tracked work."""
    return {str(row.get("id")) for row in reds if row.get("id")}


def check(
    rows: Sequence[dict[str, Any]],
    *,
    root: Path,
    tracked: set[str],
    today: dt.date,
) -> Ledger:
    """Every row against the three rules; the exit is `1` when any row cannot be honoured."""
    ledger = Ledger(rows=list(rows))
    for row in rows:
        rid = str(row.get("id") or row.get("_line"))
        missing = [key for key in REQUIRED if not row.get(key)]
        if missing:
            ledger.problems.append(
                Problem(
                    rid,
                    "MISSING",
                    f"no {', no '.join(missing)} — an incomplete row is an unaccountable one",
                )
            )
        verdict = row.get("verdict")
        if verdict and verdict not in VERDICTS:
            ledger.problems.append(
                Problem(rid, "VERDICT", f"{verdict!r} is not one of {list(VERDICTS)}")
            )
        independence = str(row.get("independence") or "")
        if independence == SELF:
            ledger.problems.append(
                Problem(
                    rid,
                    "INDEPENDENCE",
                    "`self` is illegal: a reviewer who built it is a second opinion, not a review",
                )
            )
        elif not independence:
            ledger.problems.append(Problem(rid, "MISSING", "no independence — say what it was"))
        expires = _date(row.get("expires"))
        if row.get("expires") and expires is None:
            ledger.problems.append(
                Problem(rid, "EXPIRY", f"{row.get('expires')!r} is not a YYYY-MM-DD date")
            )
        elif expires is not None and expires < today:
            ledger.expired.append(
                f"{rid} (expired {expires.isoformat()}) — re-run, or say what the gap now is"
            )
        sha = str(row.get("subject_sha") or "")
        if sha and not exists(root, sha):
            ledger.problems.append(
                Problem(
                    rid,
                    "MISSING SHA",
                    f"{sha!r} is not a commit in this repository — a review is of a sha, and "
                    "this row is of nothing",
                )
            )
        addressed = {int(one) for one in row.get("addressed") or [] if str(one).isdigit()}
        for index, finding in enumerate(_findings(row)):
            caught = finding["caught_by"]
            if caught is MISSING:
                ledger.problems.append(
                    Problem(
                        rid,
                        "NO CAUGHT_BY",
                        f"finding {index} says nothing about who caught it — `gate`, `review`, "
                        "`owner`, or null when this row's own text proves none of the three",
                    )
                )
            elif caught is not None and caught not in CAUGHT:
                ledger.problems.append(
                    Problem(
                        rid,
                        "CAUGHT_BY",
                        f"finding {index}: {caught!r} is not one of {list(CAUGHT)} — `sometimes` "
                        "is an essay; null is how the record says it does not prove one",
                    )
                )
            ref = finding["ref"]
            if ref and ref in tracked:
                continue
            if index in addressed:
                if not _quarantined(row):
                    ledger.problems.append(
                        Problem(
                            rid,
                            "SELF-DISCHARGE",
                            f"finding {index} is `addressed` on a row that is not quarantined "
                            "— an independent review cannot discharge its own finding; file it",
                        )
                    )
                continue
            ledger.problems.append(
                Problem(
                    rid,
                    "UNTRACKED FINDING",
                    f"{index}: {finding['text'][:70]!r} is in no `evidence/reds.jsonl` row "
                    f"(ref {ref!r}) — an unaddressed finding is a reds row, not a paragraph",
                )
            )
    ledger.counts = {
        "rows": len(rows),
        "findings": sum(len(_findings(row)) for row in rows),
        "problems": len(ledger.problems),
        "expired": len(ledger.expired),
    }
    return ledger


def due(rows: Sequence[dict[str, Any]], *, root: Path, today: dt.date) -> list[str]:
    """Rows past their expiry, close to it, or of a moved subject. Exit 1 only on expired."""
    out: list[str] = []
    for row in rows:
        rid = str(row.get("id") or row.get("_line"))
        expires = _date(row.get("expires"))
        subject = str(row.get("subject") or "")
        sha = str(row.get("subject_sha") or "")
        if expires is not None and expires >= today:
            left = (expires - today).days
            if left <= EXPIRING_SOON:
                out.append(f"{rid} — expires in {left} day(s), {expires.isoformat()}")
        if not row.get("backfilled") and subject and sha and moved(root, sha, subject):
            out.append(
                f"{rid} — STALE: {subject} has commits after {sha[:9]}, so this verdict is of a "
                "tree that has moved"
            )
    return out


def _slug(path: Path) -> str:
    return re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-") or "page"


def crit_row(page: Path, *, root: Path, today: dt.date, reviewer: str) -> dict[str, Any]:
    """The row a page critique records: the five questions, unanswered, and an expiry.

    It is written before the reviewer looks, on purpose. A critique that only exists once it is
    finished is a critique nobody can see is missing; this row is visible in `make reviews` from
    the first second, and it says `not yet worth reading` until a human says otherwise.
    """
    code, head = _git(root, "rev-parse", "--short=9", "HEAD")
    sha = head if code == 0 and head else ""
    rel = (
        page.resolve().relative_to(root.resolve()).as_posix() if _inside(page, root) else str(page)
    )
    return {
        "id": f"{today.isoformat()}-crit-{_slug(page)}",
        "subject": rel,
        "subject_sha": sha,
        "reviewer": reviewer,
        "independence": "blind-fresh",
        "grid": "crit",
        "findings": [],
        "verdict": "not yet worth reading",
        "tested": [rel],
        "answers": dict.fromkeys(CRIT_QUESTIONS),
        "at": f"{dt.datetime.now(dt.UTC).strftime('%Y-%m-%dT%H:%M')}Z",
        "expires": (today + dt.timedelta(days=EXPIRING_SOON)).isoformat(),
        "backfilled": False,
    }


def _inside(page: Path, root: Path) -> bool:
    try:
        page.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def refusal(page: Path) -> str:
    """Why this is not a page a reviewer can look at, or an empty string when it is.

    `NOT MEASURED (no page at <path>)` is the same refusal rule the rest of the kit uses: a
    critique of a path that holds no rendered artefact is a plausible number with nothing under it.
    """
    if not page.exists():
        return f"NOT MEASURED (no page at {page})"
    if not page.is_file():
        return f"NOT MEASURED (no page at {page} — it is not a file)"
    if page.stat().st_size == 0:
        return f"NOT MEASURED (no page at {page} — it is empty)"
    if page.suffix.lower() not in PAGE_SUFFIXES:
        return (
            f"NOT MEASURED (no page at {page} — {page.suffix or 'no suffix'} is not a rendered "
            f"artefact; expected one of {list(PAGE_SUFFIXES)})"
        )
    return ""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The review ledger: a review is of a sha, it expires, and a finding is a row."
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("list", "crit"),
        default="list",
        help="`list` (default) reads the ledger; `crit <page>` records a page critique",
    )
    parser.add_argument("page", nargs="?", type=Path, default=None, help="the page `crit` reads")
    parser.add_argument("--due", action="store_true", help="stale or expiring rows; 1 if expired")
    parser.add_argument(
        "--check",
        action="store_true",
        help="1 on a broken row, a missing sha or an untracked finding",
    )
    parser.add_argument("--json", action="store_true", help="the same facts as data")
    parser.add_argument("--ledger", type=Path, default=None, help=f"the record (default {LEDGER})")
    parser.add_argument(
        "--reds", type=Path, default=None, help=f"the discharged work (default {REDS})"
    )
    parser.add_argument("--root", type=Path, default=None, help="the repository to ask about shas")
    parser.add_argument("--reviewer", default="", help="who signs a `crit` row")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = (args.root or ROOT).resolve()
    ledger_path = args.ledger or LEDGER
    try:
        rows = read(ledger_path)
    except (OSError, json.JSONDecodeError) as error:
        print(f"reviews: exit 2 — the ledger could not be read: {error}", file=sys.stderr)
        return 2

    if args.command == "crit":
        return _crit(args, rows, ledger_path, root)

    try:
        reds = read(args.reds or REDS)
    except (OSError, json.JSONDecodeError) as error:
        print(f"reviews: exit 2 — the reds ledger could not be read: {error}", file=sys.stderr)
        return 2

    today = dt.date.today()
    if args.check:
        ledger = check(rows, root=root, tracked=_tracked(reds), today=today)
        if args.json:
            print(
                json.dumps(
                    {
                        "rows": ledger.counts["rows"],
                        "findings": ledger.counts["findings"],
                        "problems": [str(one) for one in ledger.problems],
                        "expired": ledger.expired,
                        "recall": {
                            **ledger.recall,
                            "measured": ledger.measured,
                            NOT_MEASURED: ledger.unproven,
                        },
                        "next_gate": ledger.next_gate(),
                        "code": 1 if (ledger.problems or ledger.expired) else 0,
                    },
                    indent=2,
                )
            )
        else:
            _report(ledger)
        return 1 if (ledger.problems or ledger.expired) else 0

    if args.due:
        ledger = check(rows, root=root, tracked=_tracked(reds), today=today)
        ledger.due = due(rows, root=root, today=today)
        if args.json:
            print(
                json.dumps(
                    {
                        "due": ledger.due,
                        "expired": ledger.expired,
                        "code": 1 if ledger.expired else 0,
                    },
                    indent=2,
                )
            )
        else:
            _report(ledger)
        return 1 if ledger.expired else 0

    ledger = Ledger(rows=rows)
    ledger.counts = {"rows": len(rows)}
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "id": row.get("id"),
                        "subject": row.get("subject"),
                        "subject_sha": row.get("subject_sha"),
                        "verdict": row.get("verdict"),
                        "expires": row.get("expires"),
                        "findings": len(_findings(row)),
                        "backfilled": bool(row.get("backfilled")),
                    }
                    for row in rows
                ],
                indent=2,
            )
        )
        return 0
    _report(ledger)
    return 0


def _report(ledger: Ledger) -> None:
    """The four lines every human-readable run shares: the total, who caught what, the target, the
    rows."""
    print(ledger.line())
    print(ledger.recall_line())
    print(ledger.next_gate())
    print(ledger.text())


def _crit(
    args: argparse.Namespace, rows: Sequence[dict[str, Any]], ledger_path: Path, root: Path
) -> int:
    """`make crit PAGE=<path>`: print the five questions, and record that somebody looked."""
    if args.page is None:
        print(
            f"usage: make crit PAGE=<path> — a rendered page, one of {list(PAGE_SUFFIXES)}",
            file=sys.stderr,
        )
        return 2
    said = refusal(args.page)
    if said:
        print(f"reviews: exit 2 — {said}", file=sys.stderr)
        return 2
    today = dt.date.today()
    row = crit_row(args.page, root=root, today=today, reviewer=args.reviewer or _who(root))
    same = [
        one
        for one in rows
        if one.get("grid") == "crit"
        and str(one.get("subject")) == str(row["subject"])
        and str(one.get("subject_sha")) == str(row["subject_sha"])
    ]
    if same:
        print(
            f"reviews: {row['subject']} at {str(row['subject_sha'])[:9]} already has a critique "
            f"row ({same[0].get('id')}, {same[0].get('_line', 'in the ledger')}) — answer it "
            "there, or re-run at a new sha. Nothing appended."
        )
    else:
        with ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"reviews: recorded {row['id']} in {ledger_path.name} ({row['subject']})")
    print(
        f"\nCritique — {row['subject']} @ {str(row['subject_sha'])[:9]}, at 100%, beside a "
        "world-class reference. Look, then answer in the row's `answers`:"
    )
    for number, question in enumerate(CRIT_QUESTIONS, start=1):
        print(f"  {number}. {question}")
    print(
        "\nA row with no answers is `not yet worth reading`, and that is the honest verdict for a "
        "page nobody has looked at. No screenshot was taken and no model was asked: the reviewer "
        "looks and writes."
    )
    return 0


def _who(root: Path) -> str:
    """The reviewer's name from git, or `unattributed` — never an invented one."""
    code, out = _git(root, "config", "user.name")
    return out.strip() if code == 0 and out.strip() else "unattributed"


if __name__ == "__main__":
    sys.exit(main())
