"""A page is worth reading only while the code under it still says the same thing.

On 14 Dec 2026 a section documenting a live `make verdict` target was deleted from a document and
**no doc mentioned it for hours**: the only reason anyone noticed is that a heading guard had a
second copy to diff against. `scripts/check_doc_headings.py` now stops a page *losing a section*.
Neither guard stops the quieter failure — a page that keeps every section and every working link
while describing behaviour that changed last week, because a Markdown claim has no schema.

So a page declares its evidence in a block above its first heading::

    ---
    governs: scripts/verdict.py backend/app/repositories/
    verified: 2026-12-14
    ---

`governs` names the paths the page makes claims about — the module whose *contract* it states, not
every file it mentions in passing (a page governing a directory it merely names is stale the next
day, and a check that is red every day is switched off within the week). `verified` is the calendar
day a human last confirmed the page against that code.

The sweep asks git one question per governed path — the last commit that touched it — and compares
the **date only**: a commit later the same day the page was verified does not count against it.
A move *after* `verified` makes the page **STALE**; a page still unverified `EXPIRY_DAYS` after its
code moved is **EXPIRED**, where keeping it costs more than deleting it, and only the owner may
choose between the two options the report prints. Nothing is regenerated here: a regenerate inherits
rows from whoever last ran it (`docs/concepts.md` proved that), so the two answers a person has are
"read it and set a new `verified:`" and "delete it".

**A moved file is "look here", not "you are wrong".** Measured on this tree: the median gap between
commits touching a governed path is 1-2.5 days, so a date alone reds the gate most mornings and a
gate that is red most mornings is switched off inside a week — and then the page that really has
gone quiet is invisible too. So the worst case of an ordinary finding is a printed pointer with the
one line that clears it, and the gate fails only on facts that cannot be a false alarm: a page past
its window, and a governed path this tree no longer has. A governed path that has no commit yet is
the same rule — it is a lane that has not committed, not a page that is wrong.

    uv run python scripts/check_doc_freshness.py            # what it measures, exit 0 unless fatal
    uv run python scripts/check_doc_freshness.py --add docs/thing.md --governs backend/app/thing.py
                                                           # write the block; refuses to overwrite

| exit | means |
| ---- | ----- |
| 0 | every declared page was compared; findings are pointers, none past its window |
| 1 | a page is **expired**, or governs a path this tree does not have — a fact, not a date |
| 2 | **nothing was compared**: not a git repo, no tracked `*.md`, no page declares evidence |

A page with no block is **unverified**, printed and counted — never silently fresh — but not fatal,
because the dozen pages a lane actually reads are the ones this gate is for and the other 340 have
not been read against today's code. Exit 2 is the case where the corpus itself measured nothing.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

#: The repository this script lives in, so `harness.core.proc` imports as a package whatever
#: directory the sweep is measured in.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: Days a page may stay unverified after the code it governs moved, before keeping it costs more
#: than deleting it. Measured on 14 Dec 2026 over this page set: the median gap between commits
#: touching a governed path is 1-2.5 days (nine of twelve pages) and the longest quiet stretch in
#: the last 120 days is 15 (`git log --since=120.days`), so fourteen days is two full excursions of
#: the quietest governed path — past it the page has missed the code's own rhythm, which is the
#: point where a reader is trusting a page nobody has read since the last time the code was young.
EXPIRY_DAYS = 14

#: `---` on its own line, a block, `---`, at the very top of the file. Text before it means the
#: block is not front matter, and a page that opens with a horizontal rule is not a governed page.
FRONT_MATTER = re.compile(r"\A---\r?\n(?P<body>.*?)\r?\n---[ \t]*\r?\n", re.DOTALL)
FIELD = re.compile(r"^(?P<key>governs|verified):[ \t]*(?P<value>.*?\S)[ \t]*$", re.MULTILINE)
#: `governs:` takes paths separated by spaces or commas; a git path may hold neither.
SEPARATOR = re.compile(r"[,\s]+")

#: Unverified pages named one per line up to here, then counted: this corpus has hundreds, and a
#: gate that prints hundreds of lines teaches a lane to scroll to the summary.
LISTED_UNVERIFIED = 5

#: The tool's own one-line summary: the first thing `--help` says, and the promise the exit codes
#: keep. A finding against a page is a place to look, because the worst case of a moved file is a
#: page to re-read — the failure mode a gate must not have is accusing a page a commit touched.
SUMMARY = (
    "A page's evidence has a date: a moved file is look here, not you-are-wrong; only a page past "
    "its window fails."
)

#: The two ways a governed path cannot be compared, kept apart because the answer differs: a path
#: the tree no longer has is a page describing something gone; a path with no commit yet is a lane
#: that wrote the module and its page in one edit, and `git log` cannot see it until it commits.
GONE = "is no longer in this tree"
NEW = "has no commit in this history"


class Unmeasurable(Exception):
    """Nothing could be compared: no history, no tracked doc, or no page declares evidence."""


@dataclass(frozen=True)
class Page:
    """One doc that declares what it describes and when a human last confirmed it."""

    doc: str
    governs: tuple[str, ...]
    verified: date


@dataclass(frozen=True)
class Drift:
    """One governed path that moved after its page was verified, or that cannot be compared."""

    doc: str
    verified: date
    path: str
    #: The governed path's last commit date; None when there is no commit to compare.
    moved: date | None = None
    #: Why the path cannot be compared at all (empty for ordinary staleness).
    problem: str = ""

    def behind(self) -> int:
        """How many days the page has been describing code that had already moved."""
        return (date.today() - self.moved).days if self.moved else 0

    @property
    def expired(self) -> bool:
        return self.moved is not None and self.behind() > EXPIRY_DAYS


@dataclass(frozen=True)
class Scope:
    """What one run measured, so a green can say what it was bought with."""

    today: date
    pages: tuple[Page, ...]
    unverified: tuple[str, ...]
    drift: tuple[Drift, ...]


def front_matter(text: str) -> dict[str, str]:
    """The `governs:`/`verified:` fields of a page's opening block, or nothing."""
    block = FRONT_MATTER.match(text)
    if block is None:
        return {}
    return {hit.group("key"): hit.group("value") for hit in FIELD.finditer(block.group("body"))}


def _day(value: str | None) -> date | None:
    """A `verified:` date, or None when the field is missing or is not an ISO day."""
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _tracked(root: Path) -> list[str]:
    """Every `*.md` git tracks here: a path this tree has no history for cannot be compared."""
    done = proc.run(["git", "ls-files", "-z", "--", "*.md"], cwd=root, text=False)
    return [one.decode("utf-8", "replace") for one in done.stdout.split(b"\0") if one]


def _moved(root: Path, path: str) -> date | None:
    """The day of the last commit touching `path`, or None when nothing has ever touched it."""
    done = proc.run(["git", "log", "-1", "--format=%cs", "--", path], cwd=root)
    return _day(done.stdout.strip()) if done.code == 0 else None


def _declared(root: Path, docs: Sequence[str]) -> tuple[list[Page], list[str]]:
    """The pages that declare evidence, and the docs that declare nothing usable."""
    pages: list[Page] = []
    unverified: list[str] = []
    for doc in docs:
        target = root / doc
        if not target.is_file():
            unverified.append(doc)
            continue
        fields = front_matter(target.read_text(encoding="utf-8", errors="replace"))
        verified = _day(fields.get("verified"))
        governs = tuple(one for one in SEPARATOR.split(fields.get("governs", "")) if one)
        if verified is None or not governs:
            unverified.append(doc)
            continue
        pages.append(Page(doc, governs, verified))
    return pages, unverified


def _drift(root: Path, page: Page) -> list[Drift]:
    """What moved under one page. One finding for the path that moved last, and one per gone path.

    The newest move is the one that decided the page's verdict, and it is the file a reader has to
    open; naming all four would bury it. A governed path that is *gone* is a different fact — the
    page describes something this tree does not have — so it gets its own line.
    """
    moved: list[tuple[date, str]] = []
    found: list[Drift] = []
    for path in page.governs:
        if not (root / path).exists():
            found.append(Drift(page.doc, page.verified, path, None, GONE))
            continue
        when = _moved(root, path)
        if when is None:
            found.append(Drift(page.doc, page.verified, path, None, NEW))
        else:
            moved.append((when, path))
    latest = max(moved) if moved else None
    if latest and latest[0] > page.verified:
        found.append(Drift(page.doc, page.verified, latest[1], latest[0]))
    return found


def scan(root: Path = ROOT) -> Scope:
    """Every page that declares evidence, compared against the code it governs."""
    if proc.run(["git", "rev-parse", "--git-dir"], cwd=root).code != 0:
        raise Unmeasurable(f"{root} is not a git repository, so no page has a comparable date")
    docs = _tracked(root)
    if not docs:
        raise Unmeasurable(f"no tracked *.md in {root}")
    pages, unverified = _declared(root, docs)
    if not pages:
        raise Unmeasurable(
            "no page declares `governs:` and `verified:` (the block goes above the first heading)"
        )
    drift = [one for page in pages for one in _drift(root, page)]
    return Scope(date.today(), tuple(pages), tuple(unverified), tuple(drift))


def add(root: Path, docs: Sequence[str], governs: str | None, verified: str | None) -> int:
    """Write the block above named pages' first heading, and refuse anything that is not the claim.

    `governs:` is the one field a machine cannot derive: it is a judgement about which paths the
    page states a *contract* for, and the wrong answer is a page that goes stale the next day. So
    the writer takes it as an argument, checks every path is in this tree, and never overwrites a
    block a human already dated — a writer that silently moves a `verified:` back to today would
    destroy the only evidence the page has.
    """
    paths = [one for one in SEPARATOR.split(governs or "") if one]
    if not paths:
        print(
            "doc-freshness: --add needs --governs with at least one path — the claim is not "
            "derivable from the page's text, and a guessed path is stale tomorrow"
        )
        return 1
    day = _day(verified) if verified else date.today()
    if day is None:
        print(f"doc-freshness: --verified {verified} is not a calendar day (YYYY-MM-DD)")
        return 1
    missing = [one for one in paths if not (root / one).exists()]
    if missing:
        print(
            f"doc-freshness: {' '.join(missing)} not in this tree — record the path that holds "
            "the contract, not the one you will create"
        )
        return 1
    block = f"---\ngoverns: {' '.join(paths)}\nverified: {day.isoformat()}\n---\n\n"
    written: list[str] = []
    refused: list[tuple[str, str]] = []
    for doc in docs:
        target = root / doc
        if not target.is_file():
            refused.append((doc, "no such page"))
        elif FRONT_MATTER.match(target.read_text(encoding="utf-8", errors="replace")):
            refused.append((doc, "already declares governs:/verified:, and its date is evidence"))
        else:
            text = target.read_text(encoding="utf-8", errors="replace")
            target.write_text(block + text, encoding="utf-8")
            written.append(doc)
    for doc in written:
        print(f"{doc}: governs {' '.join(paths)}, verified {day}")
    for doc, why in refused:
        print(f"{doc}: not written — {why}")
    return 1 if refused else 0


def _advice(one: Drift, today: date) -> str:
    """The one line that clears this finding, printed with it so a red is answerable in one edit."""
    if one.problem == NEW:
        return "commit that path, or govern the path that already holds the contract"
    if one.problem:
        return "the owner's two options: rewrite the page without that path, or delete the page"
    if one.expired:
        return (
            f"past the {EXPIRY_DAYS}-day window: the owner's two options — rewrite it with a new "
            "`verified:`, or delete it"
        )
    return f"re-read the page against that file, then set `verified: {today}`; or delete the page"


def format(scope: Scope) -> list[str]:
    """The report: every finding with its one-line fix, then what was measured. Summary last."""
    lines: list[str] = []
    for one in scope.drift:
        if one.problem:
            lines.append(f"{one.doc}: governs {one.path}, which {one.problem}")
        else:
            outcome = "EXPIRED" if one.expired else "STALE"
            lines.append(
                f"{one.doc}: {outcome} — verified {one.verified}, {one.path} moved "
                f"{one.moved} ({one.behind()} d ago)"
            )
        lines.append(f"  {_advice(one, scope.today)}")
    for name in scope.unverified[:LISTED_UNVERIFIED]:
        lines.append(
            f"{name}: unverified — no usable governs:/verified: block, never counted fresh"
        )
    if (rest := len(scope.unverified) - LISTED_UNVERIFIED) > 0:
        lines.append(f"... and {rest} more unverified doc(s)")
    expired = sum(1 for one in scope.drift if one.expired)
    measured = (
        f"{len(scope.pages)} doc(s) verified, {expired} expired, {len(scope.unverified)} unverified"
    )
    if not scope.drift:
        return [*lines, f"doc-freshness: no page moved — {measured}"]
    if expired:
        head = f"doc-freshness: {expired} page(s) past the {EXPIRY_DAYS}-day window"
    elif any(one.problem == GONE for one in scope.drift):
        head = "doc-freshness: a governed path is gone from this tree"
    else:
        head = f"doc-freshness: look here, {len(scope.drift)} page(s) to re-read"
    return [*lines, f"{head} — {measured}, measured {scope.today}"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check_doc_freshness", description=SUMMARY)
    parser.add_argument(
        "--add", metavar="PAGE", nargs="+", help="write the block above these pages' first heading"
    )
    parser.add_argument(
        "--governs", metavar="PATH", help="the paths the added pages state a contract for"
    )
    parser.add_argument(
        "--verified", metavar="YYYY-MM-DD", help="the day a human last confirmed them (today)"
    )
    args = parser.parse_args(argv)
    if args.add:
        return add(Path.cwd(), args.add, args.governs, args.verified)
    if args.governs or args.verified:
        parser.error("--governs and --verified only mean something with --add")
    try:
        scope = scan(Path.cwd())
    except Unmeasurable as why:
        print(f"doc-freshness: nothing to compare — {why}")
        print("doc-freshness: exit 2, which is not a pass")
        return 2
    for line in format(scope):
        print(line)
    # A date is churn and the tree cannot be wrong about it; expiry and a path that is gone are
    # facts that stay broken until a person acts. Only those fail the gate.
    fatal = [one for one in scope.drift if one.expired or one.problem == GONE]
    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main())
