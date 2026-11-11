"""Does the engine still speak S2's vocabulary?

S2 judged every named element of the composition engine and wrote the decision down. This file is
the half that was missing: it reads the emitters as text and holds them to the register
(`app.composition.intent.vocabulary`), in the directions S2's Finding 1 asked for.

1. **Every code the emitters name is registered** — a new code cannot arrive unregistered, and a
   code that is only *read* is included on purpose: a read of an unregistered spelling is the same
   drift as an emission of one.
2. **The register reproduces the study's totals** — a transcription that lost or invented a row
   fails, and `139 / 102 / 15 / 5 / 17` is S2's own arithmetic.
3. **A dropped code that is still reachable fails** — a literal, a declared tuple, or a bound
   artifact that still carries it. A deletion cannot be undone by a string.
4. **A kept code that no artifact carries is reported, not failed.** S2's `[measured]` lines are
   bound to one surface (`92b4fedc`); the artifacts move, so a code that has left them is a
   historical claim worth knowing and not a regression.
5. **The declared tuples are the decided vocabulary.** `segments.BOUNDARY_CODES` and
   `EXCLUSION_CODES` promise that a code outside them is a test failure. Nothing read them until
   this file.

The failure this file is designed to produce is the review's agenda, not a build break to paper
over: a code S2 never judged is either registered with a decision or removed.
"""

from __future__ import annotations

import ast
import json
import re
import warnings
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

import pytest

from app.composition.intent import report, segments
from app.composition.intent.vocabulary import (
    DROPPED,
    ENTRIES,
    KEPT,
    KEPT_MEASURED,
    KEPT_TEST,
    MEASURED,
    classed,
    spellings,
)

ROOT = Path(__file__).resolve().parents[2]
EMITTERS = ROOT / "backend" / "app" / "composition" / "intent"
ARTIFACTS = ROOT / "harness-local" / "slice" / "out"

#: A dotted lower-case spelling has a code's shape. The pattern is the shape, not a list of
#: families: a family that arrives later cannot escape by being new.
CODE = re.compile(r"^[a-z][a-z0-9-]*(?:\.[a-z0-9][a-z0-9-]*)+$")

#: Literals with a code's shape that are not vocabulary: the artifacts and the assets
#: `report.py` writes beside a plan, and the DOM scope's own prefix, which is half a code.
#: A new entry here is a claim that the string names a file or a scope, not an element.
NOT_A_CODE = frozenset(
    {"contract.json", "ledger.json", "index.html", "slice.css", "slice.js", "ledger.drawn"}
)

#: The register itself lives beside the emitters. It names every code including the dropped
#: ones, so it is a register, not an emitter: scanning it would make a drop unfalsifiable.
REGISTER = "vocabulary.py"

#: A string that names a file is not a code, even when the artifact's manifest lists it.
FILE = re.compile(r"\.(?:json|html|css|js|mjs|png|jpe?g|webp|svg|woff2?)$")

#: A code the engine builds at run time, `f"{scope}.count"`, written as `*.count`. The scope is
#: the only variable, so it is expanded rather than guessed.
COMPOSED = re.compile(r"^\*\.(?:[a-z0-9-]|\*)+(?:\.(?:[a-z0-9-]|\*)+)*$")

#: S2's own totals, from the study's summary table. `kept` here is all three kept classes
#: counted together, so the row of numbers is the study's, not a second author's.
STUDY_ROWS = 139
STUDY_TOTALS = {
    KEPT: 53,
    KEPT_TEST: 35,
    KEPT_MEASURED: 14,
    "amended": 15,
    DROPPED: 5,
    "proposal": 17,
}


class UnmeasuredEvidence(UserWarning):
    """A row's `[measured]` was taken on another surface, and this tree cannot show it."""


def _docstrings(tree: ast.AST) -> set[int]:
    """The ids of string constants that are docstrings, which are prose, not vocabulary."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        if not node.body:
            continue
        first = node.body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            found.add(id(first.value))
    return found


def named_codes() -> dict[str, set[str]]:
    """Every code string an emitter names, and the modules that name it."""
    found: dict[str, set[str]] = {}
    for path in sorted(EMITTERS.glob("*.py")):
        if path.name == REGISTER:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        prose = _docstrings(tree)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in prose
                and node.value not in NOT_A_CODE
                and CODE.match(node.value)
            ):
                found.setdefault(node.value, set()).add(path.name)
    return found


def composed_patterns() -> dict[str, set[str]]:
    """Codes built as `f"{scope}.suffix"`: a pattern in both ledger scopes, and its module."""
    found: dict[str, set[str]] = {}
    for path in sorted(EMITTERS.glob("*.py")):
        if path.name == REGISTER:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.JoinedStr):
                continue
            pieces: list[str] = []
            for part in node.values:
                if isinstance(part, ast.Constant):
                    pieces.append(str(part.value))
                else:
                    pieces.append("*")
            pattern = "".join(pieces)
            if not COMPOSED.match(pattern):
                continue
            for scope in ("ledger", "ledger.drawn"):
                found.setdefault(scope + pattern[1:], set()).add(path.name)
    return found


def artifact_records() -> list[dict]:
    """Every bound artifact this checkout holds, as data. Empty when `harness-local` is absent."""
    if not ARTIFACTS.exists():
        return []
    records: list[dict] = []
    for path in sorted(ARTIFACTS.rglob("*.json")):
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return records


def carried_strings(records: list[dict]) -> set[str]:
    """Every string value the artifacts hold: a code, a kind, a label, a hash."""
    found: set[str] = set()

    def walk(value: object) -> None:
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for record in records:
        walk(record)
    return found


def carried_codes(records: list[dict]) -> set[str]:
    """The strings in the artifacts that have a code's shape."""
    return {
        value
        for value in carried_strings(records)
        if CODE.match(value) and not FILE.search(value)
    }


def plan_pages(records: list[dict]) -> list[dict]:
    """Every page row of every plan artifact."""
    pages: list[dict] = []
    for record in records:
        for page in record.get("pages") or ():
            if isinstance(page, dict):
                pages.append(page)
    return pages


def test_every_code_the_emitters_name_is_registered() -> None:
    named = named_codes()
    decided = spellings()
    missing = sorted(code for code in named if code not in decided)
    patterns = composed_patterns()
    unmatched = sorted(
        pattern
        for pattern in patterns
        if not any(fnmatch(code, pattern) for code in decided)
    )
    lines = [f"{code} ({', '.join(sorted(named[code]))})" for code in missing]
    lines += [
        f"{pattern} ({', '.join(sorted(patterns[pattern]))})" for pattern in unmatched
    ]
    assert not lines, (
        f"{len(lines)} code(s) the engine names and S2 never registered. Each is a decision: "
        "register it with a class and its evidence, or remove it.\n  " + "\n  ".join(lines)
    )


def test_every_code_a_bound_artifact_carries_is_registered() -> None:
    records = artifact_records()
    if not records:
        pytest.skip("no bound artifacts in this checkout: harness-local/ is not tracked")
    unregistered = sorted(carried_codes(records) - spellings())
    assert not unregistered, (
        "an artifact carries a code no row holds, so the register cannot say what it means:\n  "
        + "\n  ".join(unregistered)
    )


def test_the_register_reproduces_the_study_totals() -> None:
    assert len(ENTRIES) == STUDY_ROWS, "S2 counts 139 elements; the register holds another number"
    totals = Counter(row.klass for row in ENTRIES)
    assert dict(totals) == STUDY_TOTALS, (
        f"the register's classes are {dict(totals)}, S2's are {STUDY_TOTALS}. "
        "A row was lost, invented, or given the wrong class in transcription."
    )


def test_no_dropped_code_is_still_reachable() -> None:
    declared = set(segments.BOUNDARY_CODES) | set(segments.EXCLUSION_CODES)
    declared |= set(report.RECORDED_CODES)
    named = named_codes()
    records = artifact_records()
    carried = carried_strings(records)
    pages = plan_pages(records)
    reachable: list[str] = []
    for row in classed(DROPPED):
        for code in row.codes:
            where: list[str] = []
            if code in named:
                where.append(f"named by {', '.join(sorted(named[code]))}")
            if code in declared:
                where.append("still in a declared tuple")
            if code in carried:
                where.append("still in a bound artifact")
            field = code.split(".", 1)[1] if "." in code else code
            if pages and any(field in page for page in pages):
                where.append("still a key on a plan page")
            if where:
                reachable.append(f"{code}: {'; '.join(where)}")
    assert not reachable, (
        "S2 dropped these and the tree can still reach them:\n  " + "\n  ".join(reachable)
    )


def test_the_declared_tuples_are_the_decided_vocabulary() -> None:
    declared = set(segments.BOUNDARY_CODES) | set(segments.EXCLUSION_CODES)
    decided = {
        code for row in ENTRIES if row.family in ("B", "C") for code in row.codes
    }
    undeclared = sorted(decided - declared)
    undecided = sorted(declared - spellings())
    assert not undeclared and not undecided, (
        "the tuples and the register disagree.\n"
        f"  decided by S2, not declared: {undeclared}\n"
        f"  declared, never decided by S2: {undecided}"
    )


def test_a_kept_code_no_artifact_carries_is_reported_not_failed() -> None:
    records = artifact_records()
    if not records:
        pytest.skip("no bound artifacts in this checkout: harness-local/ is not tracked")
    carried = carried_strings(records)
    unmeasured: list[str] = []
    for row in classed(KEPT, KEPT_TEST, KEPT_MEASURED):
        if MEASURED not in row.evidence:
            continue
        if not any("." in code for code in row.codes):
            continue  # a plan field or a device parameter is not carried as a value
        if not any(code in carried for code in row.codes):
            unmeasured.append(f"{row.codes[0]} ({row.klass})")
    assert carried, "the artifact scan found nothing at all: it is not reading the artifacts"
    if unmeasured:
        warnings.warn(
            UnmeasuredEvidence(
                "S2 marked these measured and no artifact in this checkout carries them: "
                + ", ".join(unmeasured)
            ),
            stacklevel=2,
        )
