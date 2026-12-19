#!/usr/bin/env python
"""What a claim prints: the four answers per path, and up to three verbs for what it claimed.

Two of two reinstated lanes never ran the concept lookup before designing, and one found
the merge gate by `grep -rln` after twelve minutes of reading. The instruments worked; they were
not on screen at the moment of need. A tool that must be remembered is a habit, and habits are
the first thing lost under deadline. So the answers ride on the one command every lane types
before its first edit — `make lanes CLAIM="<paths>"` — one header per claimed path:

    discover  backend/app/curated/contracts/facts.py
      who     293 importer(s) of 2189 text(s) surveyed (python imports only) — a.py, b.py …
      tests   41 test file(s) of 671 test file(s) scanned (that name it) — …
      gate    1 check of 5 [seam_checks] keys (merge-gate/auto) — uv run pytest …
      near    2 concept(s) of 2430 concept(s) indexed — Facts · …/facts.py::Facts (this file)

**And the verbs, which is the part the record says was missing.** The claim kit is run by **4 of
4** lanes and named none of the verbs they then needed (`ADOPTION.md`: the concept lookup 4
`not_known`, `make explain` 3, `make cost` 4) — presence was never the problem. So the same
command ends with up to three commands chosen by the class of path the lane claimed, each with the
question it answers:

      next    make explain ARGS=<gate> — scripts/harness: what does the gate that owns this prove?

Three at most: a wall of verbs is the failure this exists to fix, not the fix. The verbs are
`scripts/claim_kit.py`'s `VERBS` table — **data, one row per class of path** — and the guard is
that table's other half: a verb is printed only if the claimed checkout's `Makefile` declares the
target, because a hint that names a missing target is worse than no hint. Two refusals ride on
the same guard: a target this base does not have yet (`UNLANDED`, retired by `git show
<base>:Makefile`) prints nothing, and a claimed path this tree does not hold gets
`no hint: <path> is not in this tree` instead of the verbs its extension would ask for.

Every line is an answer **with its population**, because the three ways this block could lie are
the three ways the instruments it joins already lie:

1. **An empty answer is not an absence.** `0 importer(s) of 2189 text(s) surveyed` says the graph
   was read and holds no edge. A missing line reads as "nothing there" — the defect a vacuous
   gate has, in words.
2. **An unmeasured answer says so.** A missing index, an unreadable source or a checkout the
   indexes were not built for prints `NOT MEASURED (<reason>)`, never a zero.
3. **One pass per index.** All four answers for all five paths share one load of the import
   graph, one of the concept index and one walk of the test tree: 0.41 s for a 5-path claim, best
   of 3 (14 Dec). A rebuild per path would cost more than the reading it replaces.

The four sources are the ones that already own each partition — `concepts.survey()` (what
`scripts/who.py` reads), `verify_tally.owners_of()` (what the evidence gate reads),
`seams.touched_seams()` (the typed `harness.toml` API `who.gates` reads) and
`concepts.cached_index()` + `rank()` (the concept ledger). This module joins and renders; it
parses nothing of its own, so the four answers cannot drift from their owners.

Standalone: `uv run python scripts/claim_kit.py <path>…` prints the same block.

Exit codes: 0 = a block printed (including one that measured nothing); 2 = usage.
"""

from __future__ import annotations

import dataclasses
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _one in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness" / "bin")):
    sys.path.insert(0, _one)

import concepts  # noqa: E402  # pyrefly: ignore[missing-import]
import seams  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: Names printed per answer. Five paths x four answers x three names is already more than a lane
#: reads in one glance; the count, never the list, is the thing that must stay whole.
SHOW = 3
#: This tool and its test name paths in order to measure them. A test census that counted them
#: would report every path they name as "reached", the same self-measurement `who.py` excludes.
SELF_TEST = f"scripts/tests/test_{Path(__file__).stem}.py"
#: The label each answer prints under, so a source that returns nothing still has a name.
NOUNS = {
    "who": "importer(s)",
    "tests": "test file(s)",
    "gate": "check(s)",
    "near": "concept(s)",
}


@dataclass(frozen=True)
class Answer:
    """One of the four: what was found, and the population it was found in.

    `found` is the files behind the number (never a bare count: a number a reader cannot expand
    is why lanes grep). `unmeasured` is set only when the question could not be asked at all —
    then the answer is unknown, not zero, and it says so.
    """

    noun: str
    found: tuple[str, ...] = ()
    population: int | None = None
    source: str = ""
    note: str = ""
    unmeasured: str = ""
    #: The real number found, when `found` was cut short before it was handed over.
    total: int | None = None

    @property
    def count(self) -> int:
        return len(self.found) if self.total is None else self.total

    def line(self) -> str:
        if self.unmeasured:
            return f"NOT MEASURED ({self.unmeasured})"
        said = f"{self.count} {self.noun}"
        if self.population is not None:
            said += f" of {self.population}"
        if self.source:
            said += f" {self.source}"
        if self.note:
            said += f" ({self.note})"
        shown = self.found[:SHOW]
        if not shown:
            return said
        tail = f" — {', '.join(shown)}"
        rest = self.count - len(shown)
        return f"{said}{tail}" + (f" (+{rest} more)" if rest > 0 else "")


@dataclass(frozen=True)
class Providers:
    """The four sources, one call each for **every** path: the signature is the one-pass rule."""

    who: Callable[[list[str]], dict[str, Answer]]
    tests: Callable[[list[str]], dict[str, Answer]]
    gate: Callable[[list[str]], dict[str, Answer]]
    near: Callable[[list[str]], dict[str, Answer]]


class Indexes:
    """The three indexes, opened on first ask, so one broken index cannot blind the other three."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._surveyed: Any = None
        self._components: dict[str, set[str]] | None = None
        self._concepts: list[Any] | None = None
        self._tests: list[str] | None = None

    @property
    def surveyed(self) -> Any:
        if self._surveyed is None:
            self._surveyed = concepts.survey()
        return self._surveyed

    @property
    def components(self) -> dict[str, set[str]]:
        if self._components is None:
            self._components = concepts.component_importers(self.surveyed)
        return self._components

    @property
    def concepts(self) -> list[Any]:
        if self._concepts is None:
            # Hand over the survey this block already ran, so a cold cache rebuild surveys once.
            self._concepts = concepts.cached_index(self.surveyed)
        return self._concepts

    @property
    def tests(self) -> list[str]:
        if self._tests is None:
            self._tests = verify_tally.test_files()
        return self._tests


# --- the four answers -------------------------------------------------------


def who(indexes: Indexes, paths: list[str]) -> dict[str, Answer]:
    """Who imports it: the import graph, Python and component imports only."""
    surveyed = indexes.surveyed
    components = indexes.components if any(one.endswith(".svelte") for one in paths) else {}
    out: dict[str, Answer] = {}
    for path in paths:
        if path.endswith(".svelte"):
            out[path] = Answer(
                NOUNS["who"],
                tuple(sorted(components.get(path, ()))),
                len(surveyed.texts),
                "text(s) surveyed",
                "a .svelte import is in this graph, a .ts one is not",
            )
        elif path.endswith((".py", ".pyi")):
            out[path] = Answer(
                NOUNS["who"],
                tuple(sorted(surveyed.imported_by.get(path, ()))),
                len(surveyed.texts),
                "text(s) surveyed",
                "python imports only",
            )
        else:
            suffix = Path(path).suffix or "a suffixless path"
            why = f"the import graph covers Python and .svelte; {suffix} has no edge in it"
            out[path] = Answer(NOUNS["who"], unmeasured=why)
    return out


def tests(indexes: Indexes, paths: list[str]) -> dict[str, Answer]:
    """Which tests reach it: the union `owners_of` the evidence gate uses, naming not execution."""
    files = [one for one in indexes.tests if one != SELF_TEST]
    owners = verify_tally.owners_of(list(paths), files)
    return {
        path: Answer(
            NOUNS["tests"],
            owners[path],
            len(files),
            "test file(s) scanned",
            "that name it; `make verdict` measures which ran",
        )
        for path in paths
    }


def gate(indexes: Indexes, paths: list[str]) -> dict[str, Answer]:
    """The check that owns it: `harness.toml [seam_checks]`, read through the typed API.

    The population is the table itself (`seam_checks_for`'s longest-prefix rule), so the zero
    case names what was searched rather than counting keys this module would have to re-parse.
    """
    touches = {touch.path: touch for touch in seams.touched_seams(list(paths), root=indexes.root)}
    out: dict[str, Answer] = {}
    for path in paths:
        touch = touches.get(path)
        if touch is None:  # it returns one per input path; a missing row is unmeasured, not free
            out[path] = Answer(
                NOUNS["gate"], unmeasured="seams.touched_seams returned no row for this path"
            )
            continue
        place = f"{touch.domain or 'no domain'}/{touch.tier or 'no tier'} doc trigger"
        out[path] = Answer(
            NOUNS["gate"],
            tuple(touch.checks),
            None,
            "in harness/harness.toml [seam_checks]",
            place if touch.checks else f"{place}; no prefix in that table matches this path",
        )
    return out


def near(indexes: Indexes, paths: list[str]) -> dict[str, Answer]:
    """The nearest existing thing by concept: the ledger `concepts.rank()` reads."""
    found = indexes.concepts
    out: dict[str, Answer] = {}
    for path in paths:
        term = Path(path).stem
        hits = concepts.rank(term, found)
        if not hits and any(mark in term for mark in "_-"):
            hits = concepts.rank(term.replace("_", " ").replace("-", " "), found)
        named = tuple(
            f"{one.name} · {one.path}" + (" (this file)" if one.path == path else "")
            for one in hits[:SHOW]
        )
        out[path] = Answer(
            NOUNS["near"],
            named,
            len(found),
            "concept(s) indexed",
            f'ranked for "{term}"; `make search TERM=<word>` finds its spellings',
            total=len(hits),
        )
    return out


def sources(root: Path = ROOT) -> Providers:
    """The four answers for one tree, every index opened at most once per block.

    A cache is built for one checkout. Asked about another tree — a scratch repository in the
    ledger's own tests — every answer is `NOT MEASURED` rather than this tree's numbers under
    that tree's file names.
    """
    tree = Path(root).resolve()
    if tree != concepts.ROOT.resolve():
        reason = f"the indexes are built for {concepts.ROOT}, and this claim is about {tree}"
        return Providers(
            *(
                (
                    lambda paths, why=reason, label=label: {
                        one: Answer(NOUNS[label], unmeasured=why) for one in paths
                    }
                )
                for label in NOUNS
            )
        )
    indexes = Indexes(tree)
    return Providers(
        who=lambda paths: who(indexes, paths),
        tests=lambda paths: tests(indexes, paths),
        gate=lambda paths: gate(indexes, paths),
        near=lambda paths: near(indexes, paths),
    )


# --- the verbs: what to run next, chosen by what was claimed ----------------


@dataclass(frozen=True)
class Verb:
    """One command a claim may name, and the question it answers for this class of path."""

    #: The Makefile target, exactly as the Makefile spells it — the guard greps that file.
    target: str
    #: What to type after `make <target>`.
    usage: str
    #: The question, in the lane's words, not the tool's.
    reason: str


@dataclass(frozen=True)
class Row:
    """One class of claimed path and the verbs that fit it. The mapping is this data."""

    #: Printed in the line, so a lane can see which of its paths asked for this verb.
    label: str
    #: A path matches the row by prefix or by suffix, and `skip` names exempt a basename.
    prefixes: tuple[str, ...] = ()
    suffixes: tuple[str, ...] = ()
    skip: tuple[str, ...] = ()
    verbs: tuple[Verb, ...] = ()

    def takes(self, path: str) -> bool:
        if Path(path).stem.upper() in self.skip:
            return False
        return path.startswith(self.prefixes) or path.endswith(self.suffixes)


#: The table. **Order is priority**, because three lines is the ceiling and something must be
#: cut: what costs most if the lane does not know it comes first — a merge that cannot be undone,
#: then the machine, then the gate that owns the file, then the page you are about to write twice.
#: One row per class of path; a path matching no row prints nothing rather than a guess.
VERBS: tuple[Row, ...] = (
    Row(
        "product",
        prefixes=("backend/", "frontend/", "plugins/"),
        verbs=(
            Verb("verdict", "ARGS='--base <ref>'", "is anything red that is not yours?"),
            Verb("cost", "CMD=<command>", "will the suite you run kill the machine?"),
        ),
    ),
    Row(
        "harness",
        prefixes=("scripts/", "harness/"),
        verbs=(
            Verb("explain", "ARGS=<gate>", "what does the gate that owns this prove?"),
            Verb("fact", "ID=<id>", "what was ruled about this file, and still holds?"),
        ),
    ),
    Row(
        "doc",
        prefixes=("docs/",),
        suffixes=(".md",),
        # A README is the map these two verbs would send the lane to read: it already answers
        # *does this exist, and is it current*, so naming them beside it is a duplicate of the
        # page in the lane's hands. Silent, per the standard's *silence is legal*.
        skip=("README",),
        verbs=(
            Verb("fact", "ID=<id>", "does the path or number you cite still hold?"),
            Verb("search", "TERM=<term>", "has this page already been written?"),
        ),
    ),
)

#: Verbs the mapping names that **the base** does not have — a declaration, and it is believed
#: only until the base carries the target. `next_lines` reads it: a target declared here prints
#: **no line**, even when the claimed checkout declares it, until `git show <base>:Makefile`
#: proves the base has it (`LAW-QUEUE.md` §38: prove "not present" against the base, never the
#: worktree, where a lane may have added the target itself). When the base does carry it the
#: line appears by itself and the row is **stale** — `test_the_unlanded_list_only_holds_targets_
#: this_tree_lacks` reds, because a declaration that outlives its truth is how a live verb gets
#: hidden for a month.
#:
#: Empty since 15 Dec: it held `fact` (`make fact` was on the unlanded `facts` branch, so a `.md`
#: claim printed `make find` alone), and `Makefile` has declared `fact:` on every landing base —
#: which is the clause above firing, not a defect. `evidence/trial/CONTROL.md` found the same row
#: red before it was load-bearing; the mechanism stays, proved by injection, so the next
#: unlanded verb is honoured instead of printed.
UNLANDED: dict[str, str] = {}

#: The ref a hint must be true of. `make` exports a command-line variable into the recipe, so
#: `make lanes BASE=origin/land/ready` reaches this; otherwise the same default the Makefile's
#: `$(BASE)` uses: the remote's default branch, which is what a reader of this work has.
BASE_ENV = "BASE"

#: Three at most. Past three a lane reads none of them, which is the state this replaces.
MAX_NEXT = 3
#: A `git show` that has not answered in this long is not going to: the claim is not a place to
#: wait on a filesystem (§59 - no single command over 300 s, and this is one line of a hint).
SUBPROCESS_S = 10
#: A Makefile target: a name at column zero, then a colon that is not `:=` (an assignment).
_TARGET = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.\- ]*):(?!=)", re.MULTILINE)


def targets(text: str) -> frozenset[str]:
    """Every target a Makefile declares. The source of truth a hint is measured against."""
    return frozenset(name for match in _TARGET.finditer(text) for name in match.group(1).split())


def declaring_makefile(root: Path) -> frozenset[str]:
    """The targets of the Makefile in the checkout the claim is about; empty when there is none."""
    try:
        text = (Path(root) / "Makefile").read_text(encoding="utf-8")
    except OSError:
        return frozenset()
    return targets(text)


def base_makefile(root: Path, *, base: str | None = None) -> frozenset[str]:
    """The targets the **base** declares: `git show <base>:Makefile`, never the worktree.

    `LAW-QUEUE.md` §38 — "not present" is a claim like any other, and a worktree is the wrong
    tree to measure one in: a lane that added the target itself would print a verb its readers
    cannot run, and a lane whose base has it would hide one they can. No git, an unreadable ref
    or no Makefile there is **no targets**, which keeps a declared-unlanded verb dropped: a
    conservative silence rather than a hint nothing backs.
    """
    ref = base or os.environ.get(BASE_ENV) or "origin/HEAD"
    # A fixed argv, never a shell, and `git` taken from `PATH` — the same two guarantees the
    # S603 and S607 noqas carried here when the call was `subprocess.run`'s own.
    shown = proc.run(["git", "-C", str(root), "show", f"{ref}:Makefile"], timeout=SUBPROCESS_S)
    # `check=True` before: a bad ref, a host without `git` and our own expired budget all reached
    # the same `except` and printed nothing. `proc.run` raises none of them, so the code is the one
    # test — zero prints the targets, and `TIMEOUT`, `MISSING` or a child's own status print none.
    return targets(str(shown.stdout)) if shown.ok else frozenset()


def next_verbs(
    paths: list[str], *, available: frozenset[str], base: frozenset[str] = frozenset()
) -> list[tuple[Row, Verb]]:
    """The verbs a claim routes to, in priority order, at most three: `(class row, verb)`.

    The table and its guards live here once, because two callers ask the same question in two
    shapes: `next_lines` prints them, `routed` stores them with the claim. A second copy of this
    loop is how the line a lane reads and the set a scoreboard checks would drift apart.
    """
    if not paths:
        return []
    out: list[tuple[Row, Verb]] = []
    named: set[str] = set()
    for row in VERBS:
        if not any(row.takes(path) for path in paths):
            continue
        for verb in row.verbs:
            if verb.target in UNLANDED and verb.target not in base:
                continue  # declared unlanded and the base agrees: the row prints nothing
            if verb.target in available and verb.target not in named:
                named.add(verb.target)
                out.append((row, verb))
            if len(out) == MAX_NEXT:
                return out
    return out


def next_lines(
    paths: list[str], *, available: frozenset[str], base: frozenset[str] = frozenset()
) -> list[str]:
    """The lines a claim adds: the table's first verbs for the classes it claimed, at most three.

    Nothing matches, nothing it names exists, or the target is declared unlanded and the base
    agrees: an empty list, never a placeholder. `available` is the claimed checkout's Makefile —
    the commands a lane can run here — and `base` is the base's, which is the **only** thing that
    retires a declaration in `UNLANDED`. Both are needed: a lane's worktree can carry a target
    the base does not, and that is exactly the verb that must not be printed.
    """
    return [
        f"  {'next':<7} make {verb.target} {verb.usage} — {row.label}: {verb.reason}"
        for row, verb in next_verbs(paths, available=available, base=base)
    ]


def routed(paths: list[str], *, root: Path = ROOT, base: str | None = None) -> list[str]:
    """The verbs a claim routes a lane to, bare, as the claim record stores them.

    `["make explain", "make fact"]` -- the same table, the same availability guard and the same
    three-verb ceiling as the lines the claim prints, because it is the same call. Stored at the
    moment of the claim because that is the only moment the routing is known: a reader who
    recomputes it later gets today's table, and the lane was routed to the table it saw.
    """
    tree = Path(root)
    present = [path for path in paths if (tree / path).exists()]
    return [
        f"make {verb.target}"
        for _, verb in next_verbs(
            present,
            available=declaring_makefile(root),
            base=base_makefile(root, base=base),
        )
    ]


def next_hints(paths: list[str], *, root: Path = ROOT, base: str | None = None) -> list[str]:
    """`next_lines` against the Makefile of the claimed checkout, refusing paths it lacks.

    A class comes from the path's **name** (a prefix or an extension), so `scripts/nope.py` is
    classed `harness` whether or not anything is there — and a hint for a file that does not
    exist is advice about something the lane cannot run yet. So a path this tree does not hold
    gets **no verbs and one line**: `no hint: <path> is not in this tree`. A refusal, not
    silence (§48): the four answers above it are about nothing yet, and a lane that claimed a
    page it is about to write must be told that, not left to infer it from a count of zero. The
    other paths keep their hints, and the claim itself is unaffected — claiming a file you are
    about to create is the normal case, so this is an answer, not an error.
    """
    tree = Path(root)
    present = [path for path in paths if (tree / path).exists()]
    refused = [
        f"no hint: {path} is not in this tree" for path in paths if not (tree / path).exists()
    ]
    return refused + next_lines(
        present, available=declaring_makefile(root), base=base_makefile(root, base=base)
    )


# --- the block --------------------------------------------------------------


def block(paths: list[str], *, providers: Providers | None = None, root: Path = ROOT) -> list[str]:
    """One header per claimed path and its four answers: the whole of what a claim prints."""
    given = list(paths)
    sources_ = providers or sources(root)
    measured: dict[str, dict[str, Answer]] = {}
    for field in dataclasses.fields(Providers):
        try:
            measured[field.name] = getattr(sources_, field.name)(given)
        except Exception as error:  # a broken index is an answer, never a failed claim
            measured[field.name] = {
                path: Answer(NOUNS[field.name], unmeasured=f"{type(error).__name__}: {error}")
                for path in given
            }
    out: list[str] = []
    for path in given:
        out.append(f"discover  {path}")
        for field in dataclasses.fields(Providers):
            answer = measured[field.name].get(path) or Answer(
                NOUNS[field.name],
                unmeasured=f"the {field.name} source returned no answer for this path",
            )
            out.append(f"  {field.name:<7} {answer.line()}")
    return out


def main(argv: list[str] | None = None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths or any(one.startswith("-") for one in paths):
        print(
            "usage: uv run python scripts/claim_kit.py <path>… (or: make lanes CLAIM=<paths>)",
            file=sys.stderr,
        )
        return 2
    print("\n".join(block(paths)))
    return 0


def next_main(argv: list[str] | None = None) -> int:
    """`--dry-run`: the verbs a claim of these paths would print, and nothing else.

    Silence is a legal answer here and prints no line, so a lane reads the same block the claim
    would print instead of a placeholder that spends one of the three lines saying nothing.
    `--makefile PATH` points the guard at another tree, which is how the missing-target test
    proves a hint disappears without editing this checkout's Makefile.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    root = ROOT
    while args and args[0].startswith("--"):
        flag = args.pop(0)
        if flag == "--makefile" and args:
            given = Path(args.pop(0)).resolve()
            root = given if given.is_dir() else given.parent
        elif flag != "--dry-run":
            print("usage: claim_kit --dry-run [--makefile PATH] <path>…", file=sys.stderr)
            return 2
    if not args:
        print("usage: claim_kit --dry-run [--makefile PATH] <path>…", file=sys.stderr)
        return 2
    print("\n".join(next_hints(args, root=root)))
    return 0


if __name__ == "__main__":
    # `--dry-run` is the same lines the claim prints, with no ledger row written — and the one
    # path that lets a test point the target guard at a copy of another tree's Makefile.
    sys.exit(next_main() if "--dry-run" in sys.argv else main())
