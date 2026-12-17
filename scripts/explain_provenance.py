"""The provenance table: every `make` target's three facts, in one place a lane can read.

`scripts/explain_targets.py` owns the *census* - which target is a gate, an alias or a declared
non-gate - and this module owns the **rows** that answer what each one records, who reads it, and
what runs it. The split is the 700-line ceiling, and it is the honest shape: the census is code
(one function per rule) and this is data (one row per target), and a reader looking for "who reads
`make card`" should not have to scroll past a census.

Nothing here decides anything. `scripts/explain_targets.py` re-exports both names, so a caller that
imported `explain_targets.Provenance` or `.PROVENANCE` before this file existed is unchanged.
The rows are data (`scripts/explain_provenance_rows.json`), one JSON object per target, loaded into
`PROVENANCE`; the 700-line ceiling was reached when a second lane added its row, and data beside
the code is the split the docstring above already names.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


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


#: The bar, one row per target; the three cells and the invoker/reader convention are in
#: `Provenance`'s docstring. The rows are data in `explain_provenance_rows.json` (one object per
#: target, same field names), so adding a target is a JSON row and never a line-budget argument.
#: Two renderings read this one tuple, so the short one cannot disagree with the long one: `make
#: explain` prints every row, and `make card` prints the rows whose `question` is filled in - one
#: line per row, the lane's own words and the command that answers it, generated into
#: `docs/harness/HEAD.md` and kept current by `scripts/tests/test_toolbelt_card.py`. An empty
#: `question` means "not on the card", which is the default: the card is a selection, never a copy.
#:
#: A row that nobody has audited yet carries `unaudited="<why>"` and is legal: a target other lanes
#: land after this table was cut is "not audited yet", not "the tree is wrong" (STANDARD-CHANGELOG
#: 19), and `make explain` prints the count. What is never legal is a target with no row at all -
#: that is a target nobody decided about, which is the defect this table exists to name.
ROWS = Path(__file__).with_name("explain_provenance_rows.json")
PROVENANCE: tuple[Provenance, ...] = tuple(
    Provenance(**row) for row in json.loads(ROWS.read_text(encoding="utf-8"))
)
