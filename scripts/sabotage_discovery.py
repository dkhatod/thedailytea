"""What counts as a guard, read out of the tree instead of a list.

The catalogue cannot be the only inventory: a new `def test_` in a guard file, or a fifth command
on `SCOPED_STATIC`, is a new gate that nobody has asked whether it bites. Discovery turns that
silence into `UNCOVERED` on the next run. It reads three things -- pytest function names, the
Makefile's own linter line, and the selftest manifest's instrument count -- and decides nothing;
the engine owns the verdict.

Split out of `scripts/sabotage.py` in the same lane that grew it: the file was at its size budget.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from collections.abc import Iterable, Sequence
from pathlib import Path

import reader_floor  # pyrefly: ignore[missing-import]

#: The floor: how many guards the live inventory holds on this tree, measured through `guard_ids`
#: itself. A constant, not a recount, so a spelling that empties `discover` reds here instead of a
#: catalogue that looks complete because nothing was found to be uncovered.
FLOOR_GUARDS = 17


# ------------------------------------------------------------------- discovery
def _tests_in(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.startswith("test_")
    ]


def discover(root: Path, patterns: Iterable[str]) -> list[str]:
    """Every pytest guard in the files the catalogue names (plus any glob).

    The catalogue cannot be the only list: a new `def test_` in a guard file is
    a new guard, and an unproven guard is a hole. Discovery is what makes that
    hole loud (`UNCOVERED`) instead of invisible.
    """
    found: list[str] = []
    for pattern in sorted(set(patterns)):
        path = root / pattern
        for one in sorted([path] if path.is_file() else list(root.glob(pattern))):
            for name in _tests_in(one):
                found.append(f"{one.relative_to(root).as_posix()}::{name}")
    return found


def makefile_guards(root: Path) -> list[str]:
    """The checks `verify-static-changed` runs, read out of the Makefile.

    `SCOPED_STATIC` is the one owner of the lane's linters (ruff check, ruff
    format, pyrefly); the target then runs the scoped size gate. Parsing them
    means a *fifth* command added to that line arrives here as an `UNCOVERED`
    guard instead of passing unproven.
    """
    makefile = root / "Makefile"
    if not makefile.is_file():
        return []
    text = makefile.read_text(encoding="utf-8")
    guards: list[str] = []
    scoped = re.search(r"^SCOPED_STATIC = (.+)$", text, re.MULTILINE)
    if scoped:
        for part in scoped.group(1).split("&&"):
            command = part.strip().split("$(")[0].strip()
            if command:
                guards.append(f"Makefile::SCOPED_STATIC::{command}")
    if re.search(r"^verify-static-changed:", text, re.MULTILINE) and re.search(
        r"check_sizes\.py --changed", text
    ):
        guards.append("Makefile::verify-static-changed::scripts/check_sizes.py --changed")
    return guards


def _instruments(root: Path) -> int:
    """How many `[[instrument]]` rows the selftest manifest carries: the fourth number's floor.

    Read with `tomllib` rather than by importing `harness.core.selftest`: this is a count,
    not a decision, and a tool that mutates `harness/selftest.toml` must not hold the
    registry's validating loader open while it does. A missing or unreadable manifest is
    `0` -- the line then reads `0/0`, which is true, rather than a traceback.
    """
    manifest = root / "harness" / "selftest.toml"
    try:
        raw = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return 0
    return len(raw.get("instrument", []))


def guard_ids(root: Path, guard_globs: Sequence[str] = ()) -> list[str]:
    """The live inventory: pytest guards plus the Makefile's disclosed checks.

    The floor is this tree's guard count, from the same `discover` and `makefile_guards` the engine
    reads: a `def test_` moved inside a `class Test...` is invisible to `_tests_in` (module-level
    functions only), and a guard glob rewritten under `SCOPED_STATIC` empties `discover` -- either
    way discovery would report `UNCOVERED` for nothing and look like a clean catalogue.
    """
    ids = discover(root, guard_globs) + makefile_guards(root)
    if problem := reader_floor.blind(
        "sabotage discovery",
        len(ids),
        FLOOR_GUARDS,
        "a `def test_` moved into a `class`, or a guard glob that no longer matches",
    ):
        print(problem, file=sys.stderr)
        raise SystemExit(reader_floor.NOT_MEASURED)
    return ids
