"""The deletion queue: which rows the bar may retire, derived from the tree and not declared.

`make explain` printed `DELETION QUEUE (33): manual + readers 0 - retire with a one-line
replacement, or name the reader and the invoker that keep it` on a tree where `make selftest`
*executes* `make denominator` (`harness/selftest.toml`'s `[[instrument]]` row). Action advice that
offers to delete what a gate runs is worse than no queue, and the cause was structural: membership
was a predicate over two declared cells, so a stale cell could queue a live target.

This module owns the derivation and only the derivation. Two facts a tree can be asked about
(`derived_invokers`): the `[[instrument]]` commands `make selftest` runs, and a non-comment `run:`
line in `.github/workflows/`. A row whose target either names is kept out (`deletion_queue`), and
the disagreement between the declaration and the tree is reported rather than buried
(`kept_by_tree`, printed as `KEPT BY THE TREE (n)` by the census).

The rows themselves and the convention that decides what an invoker *is* stay in
`scripts/explain_targets.py`: `Provenance`'s docstring is the one owner of that rule.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]


class Declared(Protocol):
    """The three cells this module reads: anything shaped like `explain_targets.Provenance`."""

    target: str
    readers: int
    invoker: str


def derived_invokers(root: Path | None = None) -> frozenset[str]:
    """The make targets the tree itself runs, read from the two files that say so.

    `harness/selftest.toml`'s `[[instrument]]` rows (`make selftest` executes every one of them,
    `harness/core/selftest.py:540`) and a non-comment `run:` line in `.github/workflows/`. This is
    the mechanical half of `Provenance`'s convention, and it is what keeps the queue honest: a
    declaration can be stale, the tree cannot.
    """
    base = root if root is not None else ROOT
    targets: set[str] = set()
    registry = base / "harness/selftest.toml"
    if registry.is_file():
        for row in tomllib.loads(registry.read_text()).get("instrument", []):
            targets |= make_target(str(row.get("command", "")))
    workflows = base / ".github" / "workflows"
    for path in sorted(workflows.glob("*.y*ml")) if workflows.is_dir() else ():
        for line in path.read_text().splitlines():
            # A comment is prose about a command, never a command: nightly.yml says "`make
            # verify-full` is the proof" five lines above the step that runs something else.
            if not line.lstrip().startswith("#"):
                targets |= make_target(line)
    return frozenset(targets)


def make_target(text: str) -> set[str]:
    """The target of each `make <target>` in one line or command string; links and paths dropped."""
    found: set[str] = set()
    for match in re.finditer(r"(?i)\bmake\s+([a-z][a-z0-9-]*)", text):
        word = match.group(1)
        if word.isascii() and word.replace("-", "").isalnum():
            found.add(word)
    return found


def _uninvoked[T: Declared](rows: Sequence[T]) -> list[T]:
    """The declared half of the queue: nobody is claimed to run it and no code reads it."""
    return [row for row in rows if row.invoker == "manual" and row.readers == 0]


def deletion_queue[T: Declared](
    rows: Sequence[T], derived: frozenset[str] | None = None
) -> tuple[T, ...]:
    """The rows the bar retires: nothing invokes it and nothing reads it (MANAGER.md, 14 Dec).

    Membership is **derived, not declared**. A row declares `manual`/0 and the tree may still run
    the target - through an `[[instrument]]` row or a workflow - so the two mechanical facts are
    re-read here and any target they name is kept out. `kept_by_tree` reports the disagreement
    instead of burying it.
    """
    tree = derived_invokers() if derived is None else derived
    return tuple(row for row in _uninvoked(rows) if row.target not in tree)


def kept_by_tree[T: Declared](
    rows: Sequence[T], derived: frozenset[str] | None = None
) -> tuple[T, ...]:
    """Rows whose declaration queues them while the tree runs them: a stale cell, printed."""
    tree = derived_invokers() if derived is None else derived
    return tuple(row for row in _uninvoked(rows) if row.target in tree)


def deletion_queue_lines(rows: Sequence[Declared]) -> list[str]:
    """The queue as census lines: a list nobody prints is a list nobody retires."""
    queue = deletion_queue(rows)
    return [
        f"# DELETION QUEUE ({len(queue)}): manual + readers 0 — retire with a one-line "
        "replacement, or name the reader and the invoker that keep it:",
        "#   " + (", ".join(row.target for row in queue) or "none"),
    ]


def kept_by_tree_lines(rows: Sequence[Declared]) -> list[str]:
    """The rows a declaration queues and the tree runs: 0 is the only quiet value."""
    kept = kept_by_tree(rows)
    if not kept:
        return []
    return [
        f"# KEPT BY THE TREE ({len(kept)}): declared manual + readers 0, and the tree runs it - "
        "correct the row, never the derivation:",
        "#   " + ", ".join(row.target for row in kept),
    ]


__all__ = [
    "ROOT",
    "Declared",
    "deletion_queue",
    "deletion_queue_lines",
    "derived_invokers",
    "kept_by_tree",
    "kept_by_tree_lines",
    "make_target",
]
