"""The lane's own provenance rows, spliced into `explain_provenance.py`'s table.

`explain_provenance.py` owns the provenance table and the convention in `Provenance`'s docstring;
this module owns the dataclass and the slice for the verbs a lane reaches for beside its editor
(the look-ups, the premise check, the escapes reading, the test taxonomy and the frozen obligations
spike). It exists for the same reason `explain_non_gates_lane.py` does: the owner table reached its
recorded 700-line budget at 699 lines, and a wall that recurs is a missing seam, not a licence to
raise a ceiling or compress a row.

Nothing here decides anything: `explain_provenance.py` re-exports `Provenance` and splices
`LANE_PROVENANCE` first so every importer of `.PROVENANCE` is unchanged.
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


#: The lane's own rows: moved here verbatim when the owner table hit its budget.
LANE_PROVENANCE: tuple[Provenance, ...] = (
    Provenance(
        "brief-check",
        "none",
        0,
        "manual",
        declared="`harness/selftest.toml` registers it under `[[registered]]`, not "
        "`[[instrument]]` - a row that ran it would prove the tool answers over one machine's "
        "private briefs - so nothing invokes it and no code reads the refusal; the reader is the "
        "lane that typed it as its second command",
    ),
    Provenance("briefs-lint", "none", 0, "manual"),
    Provenance("concepts", "docs/concepts.md", 2, "manual"),
    Provenance("config", "none", 1, "gate:selftest"),
    Provenance(
        "escapes",
        "none",
        1,
        "gate:selftest",
        declared="read by `harness/selftest.toml`'s `[[instrument]]` row, which runs "
        "`make escapes` and requires a line carrying the reading (valid) and an exit 2 on "
        "`ARGS=--since 2099-01-01` (invalid), so `make selftest` is the invoker and its grading "
        "is the code reader. It is no gate itself - it measures the ledgers and git rather than "
        "judging the product, and stays a declared non-gate in the census; exits 2 when nothing "
        "it read was decidable. No card row: the card is the day-one questions, and 'has a class "
        "of defect outrun its gate' is asked after the gates have landed, not before the first "
        "grep",
    ),
    Provenance(
        "find",
        "none",
        1,
        "gate:selftest",
        question="does this already exist?",
        call="TERM=capacity",
    ),
    Provenance(
        "measure",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row runs `make measure TERM=spreads` "
        "and needs a line of the table (valid) plus the exit 2 that names the topics for a noun "
        "nothing measures (invalid), so that row is both invoker and reader. Nothing else consumes "
        "the table: `scripts/tests/test_measure.py` reads it, which its own module and its own "
        "tests never count. The reader that matters is a lane asking what prints a number about "
        "a noun -- two blind lanes paid 25 and 38 minutes apiece for that answer -- and that "
        "reader is not code this tree can count",
    ),
    Provenance(
        "search",
        "none",
        1,
        "gate:selftest",
        declared="`harness/selftest.toml`'s `[[instrument]]` row is the invoker and the reader: it "
        "runs `TERM=single cost rule` for text and no `TERM` at all for the usage refusal. It "
        "records nothing - `scripts/repo_search.py` prints its hits and leaves no file behind - "
        "and it is deliberately **not** on `make card`: the card is capped at 15 lines and its 13 "
        "rows are other lanes', so the one line a lane needs lives in `AGENTS.md`'s search rule "
        "instead of evicting a row a second reader depends on",
    ),
    Provenance(
        "test-taxonomy",
        "harness/report/test-taxonomy-queue.json",
        0,
        "manual",
        declared="`ARGS=--queue` is the only writer and the committed file is read by "
        "`scripts/tests/test_taxonomy.py`, its own test, which this row's convention never "
        "counts; no workflow or `[[instrument]]` row runs the target, so its reader is the "
        "person who asked for the taxonomy instead of the ratchet the suite runs",
    ),
    Provenance(
        "obligations",
        "none",
        0,
        "manual",
        declared="the frozen obligations spike (`harness/obligations.toml` + its runner): a "
        "declared non-gate until a review decides whether it joins verify-static; no workflow "
        "or gate calls it, and the reader is the lane that typed `make obligations`",
    ),
)
