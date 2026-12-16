"""The census mechanism: classify one universe of `make` targets, with the table supplied.

`make explain` answers "what turns red, and what do I do about it" for every target a person can
type. That needs three things, and only the first two are generic: a **parser** for make's own
grammar (`makefile_targets`), a **rule** that every target is classified as exactly one of a gate,
an alias or a declared non-gate, and a **table** of which target is which.

This module is the first two. `scripts/explain_targets.py` is the third: it owns this
repository's rows and passes them in, which is also why the census can be pointed at a scratch
Makefile in a test without dragging the real table into the answer. The split is not cosmetic: the
table file sat exactly at its recorded line budget, so the next classified target could not be
added without either raising a ceiling or moving the mechanism out.

**A target is a gate when its exit code is the answer.** It is an oracle -- a declared non-gate --
when the answer is in the table it prints and the exit code only reports that the tool could
measure. That rule, and the marginals that settled it, are documented next to the table.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

ALIAS = "alias"
NON_GATE = "non-gate"

#: Shell programs that run the file named as their argument.
RUNNER = re.compile(r"^(python[\d.]*|uv|pytest|bash|sh)$")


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


def _rules(
    text: str,
) -> tuple[dict[str, list[str]], dict[str, list[str]], set[str]]:
    """The Makefile's grammar, read once: recipes, prerequisites and assignments, per target."""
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
    return recipe, prereqs, assignment


def makefile_targets(text: str) -> tuple[str, ...]:
    """Every target in this Makefile, in file order: something you can type after `make`.

    A target is a rule with a recipe or with prerequisites. `.PHONY` is make's own bookkeeping
    and a `NAME := value` line is a variable the rule regex reads as a colon, so both are out.
    """
    recipe, prereqs, assignment = _rules(text)
    return tuple(
        name
        for name in recipe
        if not name.startswith(".") and name not in assignment and (recipe[name] or prereqs[name])
    )


def recipe_lines(text: str, target: str) -> tuple[str, ...]:
    """The recipe lines of one target: what typing `make <target>` runs, in the Makefile's order.

    One owner of the grammar above, so a reader asking what a gate runs cannot parse a Makefile
    differently from the census that lists it.
    """
    recipe, _prereqs, _assignment = _rules(text)
    return tuple(recipe.get(target, ()))


def reads_only(words: Sequence[str]) -> bool:
    """Whether a runner's words up to a file only read it: `bash -n`, `pytest --collect-only`,
    `python -c'x'` and `uv run cat` all name the file without executing it.

    A runner that does execute the file (`bash x.py`, `python x.py`, `uv run python x.py`) is
    not read-only; `uv run <tool>` is judged by the tool, and an unknown tool only reads it.
    """
    head, args = Path(words[0]).name, list(words[1:])
    flags = [one for one in args if one.startswith("-") and not one.startswith("--")]
    if head.startswith("python"):
        return any("c" in one or "m" in one for one in flags)
    if head in ("bash", "sh"):
        return any("c" in one or "n" in one for one in flags)
    if head == "pytest":
        return "--collect-only" in args or "--co" in args
    if head != "uv" or "run" not in args:
        return False
    rest = args[args.index("run") + 1 :]
    while rest and rest[0].startswith("-"):
        rest = rest.pop(0)
    return bool(rest) and (not RUNNER.match(Path(rest[0]).name) or reads_only(rest))


def census(
    targets: Iterable[str],
    catalogued: Iterable[str],
    *,
    aliases: Iterable[Alias],
    non_gates: Iterable[NonGate],
) -> Census:
    """Classify one universe of target names: what has an entry, what was declared, what is left.

    `targets` is the universe to judge (the Makefile, or a scratch one in a test), `catalogued` is
    the gate ids that exist, and the two row lists are the caller's table: this function never
    reads a module-level list, so the caller owns that fact and a test can hand it a target nobody
    declared.
    """
    every = tuple(targets)
    entries = frozenset(catalogued)
    alias_rows = tuple(aliases)
    non_gate_rows = tuple(non_gates)
    alias_names = frozenset(row.target for row in alias_rows)
    non_gate_names = frozenset(row.target for row in non_gate_rows)
    present_aliases = tuple(name for name in every if name in alias_names)
    present_non_gates = tuple(name for name in every if name in non_gate_names)
    present_entries = tuple(name for name in every if name in entries)
    unclassified = tuple(
        name
        for name in every
        if name not in alias_names and name not in non_gate_names and name not in entries
    )
    duplicated = tuple(
        name
        for name in every
        if (name in alias_names) + (name in non_gate_names) + (name in entries) > 1
        or sum(row.target == name for row in non_gate_rows) > 1
        or sum(row.target == name for row in alias_rows) > 1
    )
    return Census(
        targets=every,
        catalogued=present_entries,
        aliases=present_aliases,
        non_gates=present_non_gates,
        unclassified=unclassified,
        duplicated=duplicated,
    )


def named(rows: Iterable[NonGate | Alias], target: str) -> NonGate | Alias | None:
    """The one row for a target, if the table has one."""
    return next((row for row in rows if row.target == target), None)
