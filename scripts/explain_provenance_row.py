"""`Provenance`: the bar's three facts about one `make` target, and nothing else.

Split out of `explain_provenance.py` when that table reached its 700-line ceiling and its tail
moved to `explain_provenance_lane.py`: both halves need the dataclass, and a module that only
holds the row type can be imported by each without a cycle. `explain_provenance.py` re-exports
`Provenance`, so every importer of `explain_provenance.Provenance` is unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Provenance:
    """The bar's three facts about one target: what it records, who reads it, what runs it.

    `record` is what a run leaves behind, `readers` counts the code that consumes that record or
    answer (its own module and its own tests never count), and `invoker` names what runs it --
    `ci:<workflow>`, `gate:<target>`, `alias:<targets>`, or `manual`. A row where `invoker` is
    `manual` and `readers` is 0 is the deletion queue: nothing runs it and nothing reads it, so
    tomorrow's maintainer pays for it and no decision is improved. The numbers are declared here
    and re-derived by `scripts/tests/test_explain_provenance.py`, because a declared 6 that the
    tree cannot show is the same lie as a gate nobody runs.

    **What counts as an invoker, and as a reader: one convention, and it is this.** An
    `[[instrument]]` row in `harness/selftest.toml` is **both**, and that row's own
    `invoker = "manual: ..."` does not overrule it. That field says nobody is *claimed* as an
    invoker to grep for (`harness/core/selftest.py:189-191`; the registry's header says it cannot
    see whether an invoker matters). It never says nothing executes the command: `make selftest`
    runs every registered row unconditionally (`harness/core/selftest.py:540`), and the row's
    `valid`/`invalid` grading reads a value out of the answer. So an instrument row makes the
    target `gate:selftest` with `readers` at least 1. `gate:<target>` means "another make target
    runs it", gate or not: `capacity-report` and `explain` are `gate:selftest` and `reap` is
    `gate:ops`, though `selftest` and `ops` are declared non-gates. A non-comment `run:` line in
    `.github/workflows/` makes it `ci:<workflow>`. Five rows predate this convention and still
    disagree with it -- `impact-base`, `card`, `find`, `impact`, `vocabulary` -- listed rather than
    rewritten, because they belong to other lanes. The queue does not trust any of this alone: it
    re-derives the two mechanical halves (`derived_invokers`) and refuses to print a row the tree
    runs, so a stale declaration cannot offer to delete something a gate executes.
    """

    target: str
    record: str  # the file, ledger or run row a run leaves behind, or "none"
    readers: int  # code that consumes its record or answer; its own module and tests never count
    invoker: str  # "ci:<workflow>" | "gate:<target>" | "alias:<targets>" | "manual"
    declared: str = ""  # why a cell here is declared and not re-derivable from the tree
    unaudited: str = ""  # why nobody has filled this row in yet; empty means the row was audited
    question: str = ""  # the row's line on `make card`; empty = not on the card
    call: str = ""  # the words after `make <target>` on the card, placeholders in <angle>s
