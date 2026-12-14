#!/usr/bin/env python
"""The four answers a claim prints, so a lane never has to remember the discovery commands.

Two of two reinstated lanes never ran `make find` or `make who` before designing, and one found
the merge gate by `grep -rln` after twelve minutes of reading. The instruments worked; they were
not on screen at the moment of need. A tool that must be remembered is a habit, and habits are
the first thing lost under deadline. So the answers ride on the one command every lane types
before its first edit — `make lanes CLAIM="<paths>"` — one header per claimed path:

    discover  backend/app/curated/contracts/facts.py
      who     293 importer(s) of 2189 text(s) surveyed (python imports only) — a.py, b.py …
      tests   41 test file(s) of 671 test file(s) scanned (that name it) — …
      gate    1 check of 5 [seam_checks] keys (merge-gate/auto) — uv run pytest …
      near    2 concept(s) of 2430 concept(s) indexed — Facts · …/facts.py::Facts (this file)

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
`concepts.cached_index()` + `rank()` (what `make find` reads). This module joins and renders; it
parses nothing of its own, so the four answers cannot drift from their owners.

Standalone: `uv run python scripts/claim_kit.py <path>…` prints the same block.

Exit codes: 0 = a block printed (including one that measured nothing); 2 = usage.
"""

from __future__ import annotations

import dataclasses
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
            self._concepts = concepts.cached_index()
        return self._concepts

    @property
    def tests(self) -> list[str]:
        if self._tests is None:
            self._tests = verify_tally.test_files()
        return self._tests


# --- the four answers -------------------------------------------------------


def who(indexes: Indexes, paths: list[str]) -> dict[str, Answer]:
    """Who imports it: the import graph `make who` reads, Python and component imports only."""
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
    """The nearest existing thing by concept: the ledger `make find` ranks."""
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
            f'ranked for "{term}"; `make find TERM=<word>` lists them',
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


if __name__ == "__main__":
    sys.exit(main())
