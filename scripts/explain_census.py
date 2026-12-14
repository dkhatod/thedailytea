"""The census's shape: the row types a target entry takes, and the counts over them.

Split out of `explain_targets.py` on 14 Dec, when that file sat exactly at its 521-line budget and
one declared non-gate (`reds`) had nowhere to go: the rows are data a lane adds, the shape is
machinery that changes when the census's question changes, and the two were growing at the same
rate for no reason. `explain_targets.py` owns the rows and re-exports every name here, so a
consumer still writes `explain_targets.alias(...)` and `explain_targets.Census`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

MAKEFILE = Path(__file__).resolve().parents[1] / "Makefile"

ALIAS = "alias"
NON_GATE = "non-gate"


@dataclass(frozen=True)
class Alias:
    """A target that runs other entries: its green is theirs, stated in one line."""

    target: str
    composes: tuple[str, ...]  # entry ids it runs, in order
    proves: str  # one line: nothing of its own, and what it does instead
    cost: str  # one line: roughly how long
    when: str  # one line: when a person types it


@dataclass(frozen=True)
class NonGate:
    """A target that decides nothing: what it does, and the fact that settled it."""

    target: str
    does: str  # one line: what running it actually does
    because: str  # one line: why that is not a verdict on the tree


@dataclass(frozen=True)
class Census:
    """The drift, as data: how many targets, how many classified, and what is left over."""

    targets: tuple[str, ...]
    catalogued: tuple[str, ...]  # targets with a Gate entry
    aliases: tuple[str, ...]
    non_gates: tuple[str, ...]
    unclassified: tuple[str, ...]  # the drift: must be empty, printed either way
    duplicated: tuple[str, ...]  # classified twice: an answer with two owners

    def line(self) -> str:
        """The one line `make explain` prints; the last number is the drift."""
        return (
            f"{len(self.targets)} make targets · {len(self.catalogued)} with an entry · "
            f"{len(self.aliases)} alias · {len(self.non_gates)} declared non-gate · "
            f"{len(self.unclassified)} unclassified"
        )


# `make`'s own grammar: a conditional directive, a comment or a blank line may sit between
# recipe lines without ending the recipe. Without this, `verify-static` - a recipe in both
# branches of an ifeq - reads as "no recipe" and a real target disappears from the census.
_DIRECTIVE = re.compile(r"^(?:ifeq|ifneq|ifdef|ifndef|else|endif)\b|^\s*(?:#|$)")
_RULE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$")


def makefile_targets(text: str) -> tuple[str, ...]:
    """Every target in this Makefile, in file order: something you can type after `make`.

    A target is a rule with a recipe or with prerequisites. `.PHONY` is make's own bookkeeping
    and a `NAME := value` line is a variable the rule regex reads as a colon, so both are out.
    """
    recipe: dict[str, list[str]] = {}
    prereqs: dict[str, list[str]] = {}
    assignment: set[str] = set()
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("\t") and current:
            recipe[current].append(line.strip())
            continue
        if current and _DIRECTIVE.match(line):
            continue
        current = None
        match = _RULE.match(line)
        if not match:
            continue
        name, rest = match.group(1), match.group(2)
        current = name
        recipe.setdefault(name, [])
        if rest.startswith("=") or rest.startswith(":="):
            assignment.add(name)
            continue
        prereqs.setdefault(
            name, [w for w in rest.split() if "=" not in w and not w.startswith("$")]
        )
    return tuple(
        name
        for name in recipe
        if not name.startswith(".") and name not in assignment and (recipe[name] or prereqs[name])
    )


def census(
    targets: Iterable[str],
    catalogued: Iterable[str],
    *,
    aliases: Iterable[str] = (),
    non_gates: Iterable[str] = (),
) -> Census:
    """Classify one universe of target names: what has an entry, what was declared, what is left.

    `targets` is the universe to judge (the Makefile, or a scratch one in a test) and
    `catalogued` is the gate ids that exist, so this function never reads the catalogue itself:
    the caller owns that fact and the test can hand it a target nobody declared. `aliases` and
    `non_gates` are the declared names, passed in for the same reason: this module holds the shape
    of an entry, `explain_targets` holds the entries.
    """
    every = tuple(targets)
    entries = frozenset(catalogued)
    declared_aliases = frozenset(aliases)
    declared_non_gates = frozenset(non_gates)
    present_aliases = tuple(name for name in every if name in declared_aliases)
    present_non_gates = tuple(name for name in every if name in declared_non_gates)
    present_entries = tuple(name for name in every if name in entries)
    unclassified = tuple(
        name
        for name in every
        if name not in declared_aliases and name not in declared_non_gates and name not in entries
    )
    duplicated = tuple(
        name
        for name in every
        if (name in declared_aliases) + (name in declared_non_gates) + (name in entries) > 1
        or sum(one == name for one in non_gates) > 1
        or sum(one == name for one in aliases) > 1
    )
    return Census(
        targets=every,
        catalogued=present_entries,
        aliases=present_aliases,
        non_gates=present_non_gates,
        unclassified=unclassified,
        duplicated=duplicated,
    )


def tree_census(
    catalogued: Iterable[str], *, aliases: Iterable[str] = (), non_gates: Iterable[str] = ()
) -> Census:
    """The census of this repository's Makefile, for the line `make explain` prints."""
    return census(
        makefile_targets(MAKEFILE.read_text()),
        catalogued,
        aliases=aliases,
        non_gates=non_gates,
    )


