"""Every `make` target, classified exactly once: a gate, an alias, or a decided non-gate.

`make explain` is the page a stranger reads to learn what turns red and what to do about it. It
held 27 entries and only 16 of the Makefile's 46 targets, so 28 targets a person can type were in
no document at all - `mttc`, `verdict`, `cost`, `lanes`, `mutation-score`, the whole `reel-*`
family - and nothing said whether each was a gate somebody forgot or a recipe that decides
nothing. That gap is the failure this module and its test exist to close:

- a **gate** (one thing that can turn red) has a `Gate` entry in `scripts/explain_gates.py`: what
  it proves, what it costs, the failure it prevents, the smallest honest fix;
- an **alias** composes gates and has no verdict of its own; its one line names the parts, and
  each part's own entry is the answer;
- a **non-gate** is a declared decision, not an omission: a dev server, a setup step, a render, a
  report, or an oracle whose exit code is not the answer. Its line says what it does instead and
  the fact that settled it, so the census can tell "classified" from "forgotten".

The census is data, never a red gate: `make explain` prints
`46 make targets · 23 with an entry · 1 alias · 22 declared non-gate · 0 unclassified` and the
number that must stay 0 is the last one. `scripts/tests/test_explain_targets.py` keeps it there,
in both directions: an unclassified target is red, and a classification for a target somebody
deleted is red too.

The rule that draws that line, and every row that keeps a recipe out of `GATES`, are in
`scripts/explain_non_gates.py`; this module owns the mechanism and the aliases.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import makefile_census  # pyrefly: ignore[missing-import]
from explain_non_gates import NON_GATES  # pyrefly: ignore[missing-import]
from makefile_census import (  # pyrefly: ignore[missing-import]
    ALIAS,
    NON_GATE,
    Alias,
    Census,
    NonGate,
    makefile_targets,
)

MAKEFILE = Path(__file__).resolve().parents[1] / "Makefile"


def census(targets: Iterable[str], catalogued: Iterable[str]) -> Census:
    """`makefile_census.census` with this repository's table: the only thing this module adds."""
    return makefile_census.census(targets, catalogued, aliases=ALIASES, non_gates=NON_GATES)


def tree_census(catalogued: Iterable[str]) -> Census:
    """The census of this repository's Makefile, for the line `make explain` prints."""
    return census(makefile_targets(MAKEFILE.read_text()), catalogued)


def alias(target: str) -> Alias | None:
    """The alias row for a target, if it has one."""
    row = makefile_census.named(ALIASES, target)
    return row if isinstance(row, Alias) else None


def non_gate(target: str) -> NonGate | None:
    """The declared non-gate row for a target, if it has one."""
    row = makefile_census.named(NON_GATES, target)
    return row if isinstance(row, NonGate) else None


#: Every name a consumer already imports from here keeps its address: `makefile_census` supplies
#: the mechanism, and `NON_GATES` is bound here from `explain_non_gates` because the rows moved and
#: their readers did not. The rows' owner, and the rule that decides one, are in that module - this
#: is a binding, not a second table.
__all__ = [
    "ALIAS",
    "NON_GATE",
    "NON_GATES",
    "Alias",
    "Census",
    "NonGate",
    "alias",
    "census",
    "makefile_targets",
    "non_gate",
    "tree_census",
]


# One line each: what it runs, in order, and each part's own entry is the answer to "what does a
# green prove". A composition with a verdict of its own is a gate and belongs in GATES instead.
ALIASES: tuple[Alias, ...] = (
    Alias(
        target="docs",
        composes=("docs-openapi", "docs-validate"),
        proves=(
            "nothing of its own: it regenerates openapi.json and the TypeScript client, then "
            "runs the two preset tests - each part's entry says what its green means"
        ),
        cost="the npx download of openapi-typescript on a cold cache, then about a second of tests",
        when=(
            "after a route or a paper preset changes; `make docs-drift` is the gate that checks "
            "the regenerated files were committed"
        ),
    ),
)
