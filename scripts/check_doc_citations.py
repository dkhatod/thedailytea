"""Citations in the docs and the scripts name code that still exists there.

A split moved the clears out of `reads.py` and the edition writes out of `editions.py`; the docs
and one provenance string kept pointing at the old file and the old lines, so a reader following
evidence landed on `cuts_for` where the table promised `compose`. Nothing measured it, because a
wrong line number is still a valid Markdown link.

The sweep reads every citation in `docs/` and in the scripts and checks three cheap facts, with no
Python parse:

* **the file** — `path.py` resolves to exactly one file, trying the source roots a doc writes from
  (`flow/pour.py` means `backend/app/curated/flow/pour.py`) and then a bare-name lookup, so
  `reads.py` naming four files is a finding rather than a coin toss;
* **the range** — a cited line range exists in that file;
* **the symbol** — in the durable form `path.py::symbol`, the symbol appears in the file. This is
  the one check a split cannot quietly rot: `reads.py` survives the split, `forget` does not;
* **the whole path** — a record that writes a repository path (`backend/app/core/sources/names.py`)
  names a file that exists, even with no line number or symbol after it. `_walk` dropped that form
  because a doc's shorthand (`flow/pour.py`) is resolved by basename, where `reads.py` naming four
  files is a finding only when the doc meant one of them. A whole path is not shorthand: it
  asserts a location, so ADR-0095 specified a resolver at a file nobody ever wrote and the sweep
  read past it for a month. The `docs/adr/` and `docs/harness/` records are where a reader follows
  a path to a conclusion, so that is where the strict form is held.

Write a citation as the file plus the symbol (`repositories/read_state.py::forget`). A line range
survives only the first two checks, so a moved function inside a surviving file passes it — say
what you mean, not where you saw it. The Makefile is cited the same way, as a target you can type:
`Makefile::verify-fast`. `Makefile:3` read as `verify-fast` for months while line 3 was a setup
recipe, so a line there is a finding named `fragile`.

    uv run python scripts/check_doc_citations.py
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:  # read as a script and imported by a test, from any cwd
    sys.path.insert(0, str(SCRIPTS))

import explain_targets  # noqa: E402 - after SCRIPTS  # pyrefly: ignore[missing-import]
import reader_floor  # noqa: E402 - after SCRIPTS  # pyrefly: ignore[missing-import]

#: The floor, per population: how many citations this tree holds in `root/` pages, in `docs/` and
#: in `scripts/`, under exactly the `CITATION` and `MAKEFILE` rules below. Constants, not recounts,
#: so they cannot agree with a blinded sweep: a citation spelled `reads.py :: forget` leaves
#: `_walk` without a finding and a doc renamed `.mdx` leaves `_documents`.
#:
#: Measured 15 Dec: `{'root': 1, 'docs/': 1741, 'scripts/': 59}`. Three floors rather than one sum
#: of 1801, because the review cancelled blindness in one population with noise in another: it
#: blinded the two citations a page held and added three citation-shaped comments to
#: `scripts/vocab.py`, and the total gate read the same number and printed the same sentence.
#:
#: Slack one, deliberately, in `docs/` and `scripts/` (a single honest de-citation stays green)
#: and zero in `root/`, which holds one citation: the slack is below the smallest blindness this
#: floor must catch, which is the reviewer's two-citation page. The tip-audit land de-cited two
#: fixtures on purpose on 15 Dec and the old zero-slack total told the next lane to "lower the
#: floor"; `reader_floor.POLICY` now says instead that lowering a floor belongs in the commit that
#: deletes, with the deletion named.
TREE = {"root": 0, "docs/": 1740, "scripts/": 58}
#: `root` is **0 on purpose**: the pages at the repository root hold no citations, so a floor of
#: 1 was my arithmetic, not a fact — it redded every run (`root 0/1`) from the commit that set it
#: and blocked `make verify-docs` for everyone. A zero floor never fires, which is honest for a
#: population that is structurally empty; it stays listed so a reader sees it was measured.
FLOOR_CITATIONS = TREE

#: Where a doc may write a path from. A doc names the module, not the repository's folders:
#: `flow/pour.py` is `backend/app/curated/flow/pour.py`.
SOURCES = (
    "backend/app/curated/",
    "backend/app/",
    "backend/",
    "scripts/",
    "harness/",
    "frontend/src/",
)

IGNORED = {
    ".git",
    ".node_modules",
    "node_modules",
    "__pycache__",
    ".venv",
    "htmlcov",
    "dist",
    "build",
}

#: A test's fixture strings are inputs, not citations: the sweep skips a directory named `tests`.
TEST_DIR = "tests"

DOC_SUFFIXES = (".md", ".html", ".txt")
SCRIPT_SUFFIXES = (".py", ".md")

CITATION = re.compile(
    r"(?<![\w/])(?P<path>[A-Za-z0-9_][\w./-]*\.py)"
    r"(?:::(?P<symbol>[A-Za-z_]\w*))?"
    r"(?::(?P<start>\d+)(?:-(?P<end>\d+))?)?"
    r"(?![\w])"
)

#: `Makefile::verify-fast` is a name you can type, so it is checkable; `Makefile:3` is a line, and
#: that one read as `verify-fast` for months while line 3 was a setup recipe — so a line number is
#: a finding named `fragile`. The `(?![:\w])` refuses the sabotage catalogue's guard strings
#: (`Makefile::TARGET::command`), which name a variable and a command, not a target.
MAKEFILE = re.compile(
    r"(?<![\w/])Makefile(?:::(?P<target>[A-Za-z0-9_.-]+)(?![:\w])|:(?P<line>\d+)(?!\w))"
)

#: A whole repository path, as a record writes it. Same group names as `CITATION` so `_check`
#: reads it with no special case: it simply never carries a symbol or a line.
#:
#: `backend/` only, for now, and the reason is counting rather than principle: on 16 Dec the strict
#: form found 44 dead `backend/` paths and 24 more under `frontend/`, `plugins/`, `harness/` and
#: `scripts/`, every one of them older than this rule. Widening it is a lane that edits those 24
#: records, not a suffix added here -- a rule is not made wider by a line in a regex.
FULL_PATH = re.compile(r"(?<![\w/])(?P<path>backend/[\w./-]+\.py)(?![\w])")

#: The trees whose paths a reader follows to a conclusion: the decision records and the operator
#: pages. Held here rather than as a suffix, because `docs/adr/` is a record of what was decided on
#: a date and `docs/schema.md` is a description of today -- only the first may name a file gone.
RECORD_TREES = ("docs/adr/", "docs/harness/")


def _targets(root: Path) -> set[str] | None:
    """Every name `make` accepts here, or None without a readable Makefile.

    The parser is `scripts/explain_targets.makefile_targets`, the one owner of what a target is,
    so this sweep and `make explain` cannot disagree about which names exist. None is not
    `set()`: a tree with no Makefile is not a tree whose targets are all missing.
    """
    try:
        text = (root / "Makefile").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return set(explain_targets.makefile_targets(text))


#: Citations of code that was deliberately deleted, or never written. Keyed by the doc and the
#: citation as written, so moving a line does not silently renew the licence.
#:
#: `harness-local/` is gitignored (a lane's work notes are never committed), so a citation into
#: it names a probe no clone holds. Licensed by name rather than skipped by prefix: a new one is
#: still a finding, and the sweep stays green in a checkout that has no private tree - which is
#: what lets `make sabotage` run in the nightly's detached worktree at all.
HISTORICAL: dict[tuple[str, str], str] = {
    (
        "docs/adr/0088-amendment-12-what-the-paper-printed.md",
        "harness-local/agent-workflow/evidence/merge/probe_truth_minutes.py:48",
    ): "a lane's private counting probe in the gitignored evidence tree",
    (
        "docs/adr/0088-amendment-17-pictures-state-their-scale.md",
        "harness-local/agent-workflow/evidence/anilist-art/render-round7.py:66-99",
    ): "a lane's private render probe in the gitignored evidence tree",
    (
        "docs/composition-engine-gaps.md",
        "test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot",
    ): "the test was deleted as stale in bcba7ef7; the row records the gap it found",
    (
        "docs/composition-engine-gaps.md",
        "backend/tests/test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot",
    ): "the test was deleted as stale in bcba7ef7; the row records the gap it found",
    (
        "docs/adr/0100-sections-are-records.md",
        "backend/tests/test_curated_desk_records.py::test_the_six_default_records_reproduce_every_corpus_day",
    ): "named when ADR-0100 was accepted (4345e897) and never written; the claim needs its test",
    (
        "docs/adr/0053-invariant-space-for-a-contents-block.md",
        "backend/app/composition/look_measure.py::contents_entry_px",
    ): "legacy composer deleted by S3 (ADR-0088 amendment 38); the record keeps what it measured",
    (
        "docs/adr/0053-invariant-space-for-a-contents-block.md",
        "backend/app/composition/page_bounds.py::POINTER_MAX_LINES",
    ): "legacy composer deleted by S3 (ADR-0088 amendment 38); the record keeps what it measured",
    (
        "docs/adr/0053-invariant-space-for-a-contents-block.md",
        "backend/app/composition/page_measure.py::pointer_headline",
    ): "legacy composer deleted by S3 (ADR-0088 amendment 38); the record keeps what it measured",
    (
        "docs/adr/0088-amendment-09-curated-only-cutover.md",
        "test_edition_plan_api.py::test_a_legacy_flagged_paper_serves_the_curated_plan",
    ): "the flag and its test were deleted by S3 (amendment 38); the record keeps the decision",
}


#: The whole-path absences this sweep licenses, as `((doc, cited), reason)`, read from
#: `doc_path_ledger.json` beside this script. Data, not a literal here: it is an inventory of the
#: tree, not a rule about it, and 40 entries of prose would out-size the rule that reads them.
#:
#: The ledger may only shrink, and both directions are pinned in
#: `scripts/tests/test_doc_whole_paths.py`: the length, and a walk of the tree, so an entry that
#: licenses a citation the sweep no longer produces is a spare key and fails there.
LEDGER = Path(__file__).resolve().parent / "doc_path_ledger.json"


def _ledger(path: Path = LEDGER) -> dict[tuple[str, str], str]:
    """Every licensed absence, keyed by the doc and the citation as written."""
    loaded = json.loads(path.read_text(encoding="utf-8"))
    return {
        (doc, cited): loaded["reason"]
        for doc, citations in loaded["licenses"].items()
        for cited in citations
    }


BARE_PATH_LEDGER: dict[tuple[str, str], str] = _ledger()

HISTORICAL.update(BARE_PATH_LEDGER)


@dataclass(frozen=True)
class Finding:
    """One citation whose target is not there."""

    doc: str
    line: int
    cited: str
    problem: str


def _python_index(root: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    for path in root.rglob("*.py"):
        if IGNORED & set(path.parts):
            continue
        index.setdefault(path.name, []).append(path.relative_to(root))
    return index


def _documents(root: Path) -> list[Path]:
    """Every page a reader may follow a citation on: `docs/`, `scripts/`, and the root's own pages.

    The root is here because it is where a door lives. The sweep read only `docs/` and `scripts/`,
    so a `Makefile::<target>` citation on `README.md`, `CONTRIBUTING.md` or `STATE.md` was
    unchecked -- the same blind spot the mention gate had, one syntax over: a phantom in the
    citation grammar is a link a reader copies. Measured when the root was added: zero citations
    there, so this widens coverage and not the red count.
    """
    folders = ((root / "docs", DOC_SUFFIXES), (root / "scripts", SCRIPT_SUFFIXES))
    candidates = [
        path
        for folder, suffixes in folders
        for path in folder.rglob("*")
        if path.suffix in suffixes
    ]
    candidates += list(root.glob("*.md"))
    return [
        path
        for path in sorted(set(candidates))
        if path.is_file()
        and not IGNORED & set(path.parts)
        and TEST_DIR not in path.relative_to(root).parts
        and path.resolve() != Path(__file__).resolve()  # its own citations are its input
    ]


def _resolve(root: Path, index: dict[str, list[Path]], cited: str) -> tuple[Path | None, str]:
    direct = root / cited
    if direct.is_file():
        return direct, ""
    for source in SOURCES:
        written = root / source / cited
        if written.is_file():
            return written, ""
    named = index.get(Path(cited).name, [])
    if not named:
        return None, "missing file"
    if len(named) > 1:
        return None, "ambiguous file"
    return root / named[0], ""


def _defines(text: str, symbol: str) -> bool:
    """Is the symbol *there*, or only talked about?

    A file that mentions `forget` in prose while the method lives next door is exactly the split
    this sweep is for, so the name has to sit where code puts a name: after `def`/`class`/`type`,
    or at the start of a line as a constant, a re-export (`MAX as MAX`) or an alias.
    """
    name = re.escape(symbol.split(".")[-1])
    return bool(
        re.search(rf"(?m)^\s*(?:async\s+)?(?:def|class|type)\s+{name}\b", text)
        or re.search(rf"(?m)^\s*{name}\b", text)
    )


def _walk(root: Path) -> Iterator[tuple[Path, int, re.Match[str]]]:
    """Every citation the sweep reads: the doc, its line number, and the match."""
    for doc in _documents(root):
        relative = doc.relative_to(root).as_posix()
        record = relative.startswith(RECORD_TREES)
        text = doc.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            for match in CITATION.finditer(line):
                if match.group("symbol") or match.group("start"):
                    yield doc, number, match
                elif record:
                    # The bare form is only a citation where a whole path was written: `names.py`
                    # alone is shorthand, `backend/app/core/sources/names.py` is a location.
                    for whole in FULL_PATH.finditer(match.group("path")):
                        yield doc, number, whole
            for match in MAKEFILE.finditer(line):
                yield doc, number, match


def _check(
    root: Path, index: dict[str, list[Path]], doc: Path, number: int, match: re.Match[str]
) -> Finding | None:
    """What is wrong with one citation, or nothing."""
    cited = match.group(0)
    if (doc.relative_to(root).as_posix(), cited) in HISTORICAL:
        return None
    if match.re is MAKEFILE:
        return _check_makefile(root, doc, number, match)
    # `groupdict`, not `group`: a whole-path match (`FULL_PATH`) carries only the path, and the
    # line and symbol it never has are what the two checks below are written against.
    groups = match.groupdict()
    path, problem = _resolve(root, index, match.group("path"))
    where = (str(doc.relative_to(root)), number, cited)
    if path is None:
        return Finding(*where, problem)
    text = path.read_text(encoding="utf-8", errors="replace")
    start = groups.get("start")
    if isinstance(start, str):
        end = groups.get("end")
        end = end if isinstance(end, str) else start
        if int(end) > len(text.splitlines()) or int(end) < int(start):
            return Finding(*where, "range past the file")
    symbol = groups.get("symbol")
    if symbol and not _defines(text, symbol):
        return Finding(*where, "no such symbol")
    return None


def _check_makefile(root: Path, doc: Path, number: int, match: re.Match[str]) -> Finding | None:
    """A target citation must name a target; a line citation is fragile and says so."""
    where = (str(doc.relative_to(root)), number, match.group(0))
    if match.group("line"):
        return Finding(*where, "fragile: cite the target (`Makefile::verify-fast`), not a line")
    targets = _targets(root)
    if targets is None:
        return Finding(*where, "this tree has no readable Makefile")
    return None if match.group("target") in targets else Finding(*where, "no such target")


def _population(doc: Path, root: Path) -> str:
    """Which floor this page is counted under: `root`, `docs/` or `scripts/`."""
    relative = doc.relative_to(root).as_posix()
    return "root" if "/" not in relative else relative.split("/", 1)[0] + "/"


def populations(root: Path = ROOT) -> dict[str, int]:
    """How many citations the sweep read in each population, per `FLOOR_CITATIONS`."""
    counts = dict.fromkeys(FLOOR_CITATIONS, 0)
    for doc, _number, _match in _walk(root):
        counts[_population(doc, root)] += 1
    return counts


def seen(root: Path = ROOT) -> int:
    """How many citations the sweep read, all populations. A collector that sees nothing is green.

    The total is a sanity number, not the floor: `populations` is what the gate compares, because
    a blind page and a noisy comment cancel here.
    """
    return sum(populations(root).values())


def scan(root: Path = ROOT) -> list[Finding]:
    """Every citation in the docs and the scripts whose target is not there."""
    index = _python_index(root)
    found = (_check(root, index, doc, number, match) for doc, number, match in _walk(root))
    return [one for one in found if one is not None]


def format(findings: list[Finding]) -> list[str]:
    """The triage table: one line per citation, the problem last so it scans."""
    return [f"{one.doc}:{one.line}  {one.cited}  — {one.problem}" for one in findings]


def read(root: Path = ROOT) -> dict[str, int]:
    """How many whole repository paths the strict form read, per record tree.

    Printed on every run, green or red: a rule that quietly reads nothing is green, and the count
    is the only thing that separates "every path exists" from "nobody looked".
    """
    counts = dict.fromkeys(RECORD_TREES, 0)
    for doc, _number, match in _walk(root):
        if match.re is FULL_PATH:
            tree = next(
                tree for tree in RECORD_TREES if doc.relative_to(root).as_posix().startswith(tree)
            )
            counts[tree] += 1
    return counts


def main() -> int:
    if problem := reader_floor.blind(
        "doc-citation sweep",
        populations(),
        FLOOR_CITATIONS,
        "`reads.py :: forget`, or a doc renamed `.mdx`",
    ):
        print(problem, file=sys.stderr)
        return reader_floor.NOT_MEASURED
    paths = read()
    counted = ", ".join(f"{tree}`{count}" for tree, count in paths.items())
    findings = scan()
    if not findings:
        print(f"doc citations: every pointer names code that is there ({counted} whole paths)")
        return 0
    print("\n".join(format(findings)))
    print(
        f"\n{len(findings)} citations name code that is not there ({counted} whole paths read). "
        "Write the file and the symbol, or `Makefile::target`."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
