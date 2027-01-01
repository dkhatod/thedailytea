"""What counts as a guard, read out of the tree instead of a list.

The catalogue cannot be the only inventory: a new `def test_` in a guard file, or a fifth command
on `SCOPED_STATIC`, is a new gate that nobody has asked whether it bites. Discovery turns that
silence into `UNCOVERED` on the next run. It reads three things -- pytest function names, the
Makefile's own linter line, and the selftest manifest's instrument count -- and decides nothing;
the engine owns the verdict.

What it *returns* is data: `Unproved` carries `kind`, `code` and its params (`path`, `guard`,
`count`, `pin`), and `Unproved.sentence()` is the single place those facts become a line of
prose. Returning the message was two owners of one fact -- a renderer and a test -- and named the
file's first unproved test rather than the new one (16 Dec review).

Split out of `scripts/sabotage.py` in the same lane that grew it: the file was at its size budget.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

#: This checkout: the tree the floor was measured on; the tests pass a sandbox.
import reader_floor  # pyrefly: ignore[missing-import]

#: This checkout: the tree the floor was measured on; the tests pass a sandbox.
ROOT = Path(__file__).resolve().parents[1]

#: The floor, per source: how many guards the catalogue's own files hold and how many checks the
#: Makefile discloses, measured through `discover` and `makefile_guards` themselves. Constants, not
#: a recount, so a spelling that empties one source reds here instead of a catalogue that looks
#: complete because nothing was found to be uncovered.
#:
#: Measured 15 Dec over `catalogue_patterns`: `{'pytest': 139, 'Makefile': 7}`. Two floors rather
#: than one 146, because one class of blindness is local to each: `_tests_in` reads module-level
#: `def test_` only, so a test moved into a `class Test...` lowers `pytest` by exactly one, and a
#: `SCOPED_STATIC` line rewritten lowers `Makefile` alone. One sum would let either sit inside
#: growth in the other. Slack zero in both: one guard is the whole blindness each floor exists for,
#: so a tolerance of one would pass it.
FLOOR_GUARDS = {"pytest": 139, "Makefile": 7}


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
        r"check_sizes\.py --changed[^\n]*--base", text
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
    found = discover(root, guard_globs)
    made = makefile_guards(root)
    ids = found + made
    # The floor is this checkout's number, so it applies to this checkout only: the tests hand it a
    # sandbox holding one guard, and applying it there refused every scratch tree (measured 15 Dec:
    # twelve `test_sabotage` tests red for a day, inside the suite of the wall the floor protects).
    if root.resolve() == ROOT:
        problem = reader_floor.blind(
            "sabotage discovery",
            {"pytest": len(found), "Makefile": len(made)},
            FLOOR_GUARDS,
            "a `def test_` moved into a `class`, or a guard glob that no longer matches",
        )
        if problem:
            print(problem, file=sys.stderr)
            raise SystemExit(reader_floor.NOT_MEASURED)
    return ids


def catalogue_patterns(guards: Iterable[str], guard_globs: Sequence[str]) -> list[str]:
    """Every file whose tests the catalogue names, plus the globs it watches whole.

    This was `list(guard_globs) or ...` in the engine, so discovery only ever read two globs and a
    `def test_` appended to a file the catalogue already names was invisible: `--strict-coverage`
    reported 26/26 and exited 0 for a guard nobody had proved (15 Dec review -- the sharpest
    finding of the night). The catalogue's own files are the denominator it was claiming.
    """
    files = {one.split("::")[0] for one in guards if one.split("::")[0].endswith(".py")}
    return sorted(files | set(guard_globs))


#: The `kind` on every finding: a coverage gap, never a failed measurement.
KIND = "sabotage.coverage"


@dataclass(frozen=True)
class Unproved:
    """One file's unproved guards, as a reason -- `{kind, code, params}`, never a sentence.

    `code` says which half of the pin's arithmetic was broken, and the rest are the params:

    * `unproved_beyond_pin` -- `count` guards sit past the pin and no catalogue row proves them.
      `guard` is the first of them, and it is the **new** one: guards arrive here in the file's own
      order (`_tests_in` walks the AST top to bottom) and the pin is a prefix of that order -- the
      debt measured when the pin was set -- so the guard at index `pin` is the one a lane added.
      A lane that *inserts* above the pin gets its neighbour's name: a count names nothing, and
      recording the names would be a second owner of the same fact. The count is still exact, so
      the file reds and the reader is one `git diff` from the right name.
    * `pin_above_debt` -- the file is `-count` short of its pin, and `guard` is `None`: the pin is
      the lie now, so the finding asks for it to come down.

    This was the rendered message until 16 Dec, so the engine's own test asserted the wording --
    "prose here is a debt" -- and every lane that added a guard read a name it had not written.
    """

    path: str
    guard: str | None
    count: int  # > 0: guards past the pin. < 0: how many the pin over-counts this file by.
    pin: int
    code: str
    kind: str = KIND

    def sentence(self) -> str:
        """The facts as one line a reader can act on -- the only prose in this module.

        It lives beside its fields because the engine that prints it is at its size budget, and one
        owner for the wording is the point: the defect was two owners, a renderer and a test, of
        the same characters.
        """
        if self.code == "pin_above_debt":
            return (
                f"{self.path}: {self.pin + self.count} unproved test(s) against a pin of "
                f"{self.pin} -- lower the pin"
            )
        others = f", and {self.count - 1} other unproved test(s)" if self.count > 1 else ""
        return (
            f"{self.path}: {self.guard} has no catalogue row{others}, against a pin of "
            f"{self.pin} -- write the mutation"
        )


def unproved(
    found: Iterable[str], covered: Iterable[str], pins: Mapping[str, int]
) -> list[Unproved]:
    """Discovered guards no catalogue row proves -- as reasons, named only where they exceed the
        pin.

    A bare list is unusable as a gate: 111 tests live in the files the catalogue names and only 16
    have a mutation, so `UNCOVERED` for all of them is a red nobody can act on and the temptation is
    to narrow discovery until it sees nothing (which is what happened). The pin is per file, the
    same shape as the spawn pin, so **growth reds by file and count** and a conversion lowers the
    number in the same commit. The denominator is the tree; the pin is only the debt's size.
    """
    by_file: dict[str, list[str]] = {}
    proved = set(covered)
    for guard in found:
        if guard not in proved:
            by_file.setdefault(guard.split("::")[0], []).append(guard)
    out: list[Unproved] = []
    for path in sorted(by_file):
        pin = pins.get(path, 0)
        named = by_file[path]
        count = len(named) - pin
        if count > 0:
            guard = named[pin].split("::")[-1]
            out.append(Unproved(path, guard, count, pin, "unproved_beyond_pin"))
        elif count < 0:
            out.append(Unproved(path, None, count, pin, "pin_above_debt"))
    return out


def coverage_parameter_proofs(root: Path) -> int:
    """Catalogued instruments carrying a parameter proof, read from the registry that owns the
    proofs.

    This line used to read `PARAMETER_PROOFS`, a dict nobody wired, so `make sabotage` printed
    `0/15 instrument(s) with a parameter proof` while `make parameter-proofs` proved twelve in the
    same
    tree and the owner was told the zero (15 Dec review). A number with two owners disagreed
    with itself; `harness/parameter_proofs.toml` is now the only one, and `make tip-audit` reds if
    this and the registry ever separate again.
    """
    import tomllib

    try:
        registry = tomllib.loads((root / "harness" / "parameter_proofs.toml").read_text("utf-8"))
        catalogue = tomllib.loads((root / "harness" / "selftest.toml").read_text("utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return 0
    instrument = {one.get("name") for one in catalogue.get("instrument", []) if one.get("name")}
    return len(
        {one.get("name") for one in registry.get("instrument", []) if one.get("proof")} & instrument
    )


#: Unproved `def test_` guards per file the catalogue names: 111 today, and the pin is the
#: difference between a denominator that is *discovered* and one that is the catalogue's own row
#: count. Measured 16 Dec against the tip with `discover` over `catalogue_patterns`. Growth reds
#: by file and count, a conversion lowers the number, and a planted
#: `def test_a_new_guard_nobody_proved(): pass` can no longer pass `--strict-coverage` at 26/26 --
#: the review's sharpest finding. These are not rows to write in a hurry: one mutation per guard is
#: a forty-second run each, so the pin names the debt and a lane pays it down.
UNPROVED_IN_FILE: dict[str, int] = {
    "harness/tests/test_selftest.py": 43,
    "tools/test_visibility/tests/test_visibility_secrecy.py": 30,
    "tools/test_visibility/tests/test_visibility_selector.py": 17,
    "scripts/tests/test_verify_changed.py": 8,
    "scripts/tests/test_impact_base.py": 6,
    "harness/tests/test_primitive_duplication.py": 5,
    "scripts/tests/test_blind_inventory.py": 10,
}
