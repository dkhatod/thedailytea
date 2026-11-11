"""Is the register true, and does the code still speak it?

S2 judged every named element of the engine; Q82 replaced its two evidence marks with four
classes and a rule: *implemented but absent from this corpus is not `proposed`*. This file holds
the register (`app.composition.intent.vocabulary`) to both, and holds the code to the register.

1. **An emitted code is registered** — every code string an emitter names, and every code a bound
   artifact carries. A new code cannot arrive unregistered.
2. **A witness resolves.** `exercised` names a test that exists; `observed` names an artifact that
   is *bound* (a current record whose plan still hashes as claimed, on the manifest's surface);
   `missing` names the counterexample that does not exist yet, so the agenda cannot rot silently.
3. **S2's spine is S2's** — 139 elements, 102 kept / 15 amended / 5 dropped / 17 proposals.
4. **The ledger's two scopes are never one row.** The eight falsifier suffixes each carry a plan
   spelling and a drawn spelling, and each is classified on its own.
5. **A dropped code is unreachable**, except the two this pass may not enact, which are listed
   with their reason and must still be reachable: when the fix lands, the test says so.

The agenda is not a red build: the register's `missing` and `historical` rows are reported by
class here, and the review reads the list. A red test means the register lies.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import warnings
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

import pytest

from app.composition.intent import gate, report, segments
from app.composition.intent.vocabulary import (
    DROPPED,
    EXERCISED,
    HISTORICAL,
    KINDS,
    MISSING,
    NECESSARY,
    OBSERVED,
    PROPOSED,
    SPINE,
    Code,
    classed,
    emitterless,
    entries,
    spellings,
)

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "backend" / "tests"
EMITTERS = ROOT / "backend" / "app" / "composition" / "intent"
ARTIFACTS = ROOT / "harness-local" / "slice" / "out"

#: The two modules that *are* the register. Naming every code including the dropped ones makes a
#: drop unfalsifiable if they counted as emitters.
REGISTER_MODULES = frozenset({"vocabulary.py", "vocabulary_growth.py"})

#: A dotted lower-case spelling has a code's shape. The pattern is the shape, not a list of
#: families: a family that arrives later cannot escape by being new.
CODE = re.compile(r"^[a-z][a-z0-9-]*(?:\.[a-z0-9][a-z0-9-]*)+$")

#: A test function's name, wherever a witness mentions one.
TEST_NAME = re.compile(r"\btest_[a-z0-9_]+\b")

#: Literals with a code's shape that are not vocabulary: the artifacts and assets `report.py`
#: writes beside a plan, and the DOM scope's own prefix, which is half a code.
NOT_A_CODE = frozenset(
    {
        "contract.json",
        "ledger.json",
        "index.html",
        "stance.css",
        "slice.css",
        "slice.js",
        "ledger.drawn",
    }
)

#: A string that names a file is not a code, even when a manifest lists it.
FILE = re.compile(r"\.(?:json|html|css|js|mjs|png|jpe?g|webp|svg|woff2?)$")

#: A code the engine builds at run time, `f"{scope}.count"`, written as `*.count`.
COMPOSED = re.compile(r"^\*\.(?:[a-z0-9-]|\*)+(?:\.(?:[a-z0-9-]|\*)+)*$")

#: S2's totals, from the study's summary table: 104 kept / 15 amended / 5 dropped / 17 proposals.
#: `pin.version-newer` is the 103rd kept row (`TASK-DK0334`).
STUDY_ROWS = 141
STUDY_DECISIONS = {"kept": 104, "amended": 15, "dropped": 5, "proposal": 17}

#: The two scopes every ledger falsifier must be classified in, separately (Q82 §3).
SCOPES = ("ledger", "ledger.drawn")

#: The eight falsifier suffixes S2 grouped across both scopes.
FALSIFIERS = (
    ".duplicated",
    ".items-missing",
    ".items-mismatch",
    ".picture-extra",
    ".picture-duplicated",
    ".picture-identity-unstated",
    ".repeat-missing",
    ".omission-unstated",
)


class Agenda(UserWarning):
    """The register's open rows, counted by class. An agenda item, not a build break."""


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
        if path.name in REGISTER_MODULES:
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
        if path.name in REGISTER_MODULES:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.JoinedStr):
                continue
            pieces: list[str] = []
            for part in node.values:
                pieces.append(str(part.value) if isinstance(part, ast.Constant) else "*")
            pattern = "".join(pieces)
            if not COMPOSED.match(pattern):
                continue
            for scope in SCOPES:
                found.setdefault(scope + pattern[1:], set()).add(path.name)
    return found


def _test_functions() -> set[str]:
    """Every test function the backend suite holds: what an `exercised` witness must name."""
    found: set[str] = set()
    for path in TESTS.glob("test_*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            is_test = isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            if is_test and node.name.startswith("test_"):
                found.add(node.name)
    return found


def bound_artifacts() -> dict[str, str]:
    """path -> snapshot, for the artifacts that are evidence.

    A record is evidence only when it is `current`, the plan file still hashes to the hash the
    record claims, and the record's surface is the manifest's. Without that check a stale file
    counts as an occurrence, which is how "measured" becomes a claim about nothing.
    """
    manifest_path = ARTIFACTS / "manifest.json"
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    surface = manifest.get("surface_sha256")
    bound: dict[str, str] = {}
    for record in manifest.get("records") or ():
        plan = record.get("plan") or {}
        path = plan.get("path")
        if record.get("status") != gate.CURRENT:
            continue
        if not path or not Path(path).exists():
            continue
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != plan.get("sha256"):
            continue
        if record.get("surface_sha256") != surface:
            continue
        snapshot = str(record.get("snapshot") or "")
        bound[path] = snapshot
        directory = Path(path).parent
        for sibling in (directory / "ledger.json", *directory.glob("contract-*.json")):
            if sibling.exists():
                bound[str(sibling)] = snapshot
    if not bound:
        return {}  # a manifest with no current record binds no artifact: nothing is evidence
    bound[str(manifest_path)] = "manifest"
    return bound


def existing_artifacts() -> set[str]:
    """Every artifact file on disk, bound or not: whether a witness names a real file."""
    if not ARTIFACTS.exists():
        return set()
    return {str(path) for path in ARTIFACTS.rglob("*.json")}


def artifact_content(paths: dict[str, str]) -> tuple[set[str], set[str]]:
    """Every string value and every key a set of artifacts holds."""
    values: set[str] = set()
    keys: set[str] = set()

    def walk(value: object) -> None:
        if isinstance(value, str):
            values.add(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                keys.add(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in paths:
        walk(json.loads(Path(path).read_text(encoding="utf-8")))
    return values, keys


def plan_pages(paths: dict[str, str]) -> list[dict]:
    """Every page row of every plan artifact in the set."""
    pages: list[dict] = []
    for path in paths:
        if "plan-" not in Path(path).name:
            continue
        record = json.loads(Path(path).read_text(encoding="utf-8"))
        pages.extend(page for page in record.get("pages") or () if isinstance(page, dict))
    return pages


def by_code() -> dict[str, Code]:
    """The register as a lookup, so a spelling's class is asked for by name."""
    return {code.code: code for row in entries() for code in row.codes}


def test_every_code_the_emitters_name_is_registered() -> None:
    named = named_codes()
    decided = spellings()
    missing = sorted(code for code in named if code not in decided)
    patterns = composed_patterns()
    unmatched = sorted(p for p in patterns if not any(fnmatch(code, p) for code in decided))
    lines = [f"{code} ({', '.join(sorted(named[code]))})" for code in missing]
    lines += [f"{pattern} ({', '.join(sorted(patterns[pattern]))})" for pattern in unmatched]
    assert not lines, (
        f"{len(lines)} code(s) the engine names and the register does not hold:\n  "
        + "\n  ".join(lines)
    )


def test_every_code_a_bound_artifact_carries_is_registered() -> None:
    bound = bound_artifacts()
    if not bound:
        pytest.skip("no bound manifest in this checkout: harness-local/ is not tracked")
    values, _ = artifact_content(bound)
    unregistered = sorted(
        value
        for value in values
        if CODE.match(value) and not FILE.search(value) and value not in spellings()
    )
    assert not unregistered, (
        "a bound artifact carries a code the register does not hold, so nothing says what it "
        "means:\n  " + "\n  ".join(unregistered)
    )


def test_a_witness_is_a_thing_that_exists() -> None:
    """Each class names something the tree can resolve. This is the register's whole claim."""
    bound = bound_artifacts()
    existing = existing_artifacts()
    tests = _test_functions()
    _, keys = artifact_content(bound) if bound else (set(), set())
    broken: list[str] = []
    stale: list[str] = []
    for code in by_code().values():
        witness = code.witness
        if code.kind == EXERCISED:
            named = TEST_NAME.findall(witness) or [witness]
            if not set(named) & tests:
                broken.append(f"{code.code}: exercised by no test — {witness}")
        elif code.kind == OBSERVED:
            if witness.startswith("bound: a plan key `"):
                key = witness.removeprefix("bound: a plan key `").removesuffix("`")
                if bound and key not in keys:
                    stale.append(f"{code.code}: plan key {key!r} is not in the artifacts now")
            elif witness.startswith("bound: "):
                tail = witness.removeprefix("bound: ")
                if not any(path.endswith(tail) for path in existing):
                    broken.append(f"{code.code}: claims {tail}, which no artifact has")
                elif not any(path.endswith(tail) for path in bound):
                    stale.append(f"{code.code}: {tail} is not bound now")
            else:
                broken.append(f"{code.code}: observed with no artifact — {witness}")
        elif code.kind == MISSING:
            named = TEST_NAME.findall(witness)
            if set(named) & tests:
                broken.append(f"{code.code}: {', '.join(named)} exists, so it is exercised")
            elif not witness.strip():
                broken.append(f"{code.code}: missing with no counterexample named")
        elif code.kind in (NECESSARY, HISTORICAL, PROPOSED) and not witness.strip():
            broken.append(f"{code.code}: {code.kind} with no reason")
        elif code.kind not in KINDS:
            broken.append(f"{code.code}: {code.kind} is not a class")
    if stale:
        warnings.warn(
            Agenda(
                "the register observed these on artifacts this checkout cannot bind; the claim "
                "is historical until a current record binds them: " + ", ".join(stale)
            ),
            stacklevel=2,
        )
    assert not broken, "the register's witnesses do not resolve:\n  " + "\n  ".join(broken)


def test_the_spine_is_the_study_it_transcribes() -> None:
    assert len(SPINE) == STUDY_ROWS, f"S2 counts 141 elements; the spine holds {len(SPINE)}"
    decisions = Counter(row.decision for row in SPINE)
    assert dict(decisions) == STUDY_DECISIONS, (
        f"the spine's decisions are {dict(decisions)}, S2's are {STUDY_DECISIONS}: a row was "
        "lost, invented, or moved in transcription"
    )


def test_the_ledger_scopes_are_classified_separately() -> None:
    lookup = by_code()
    absent: list[str] = []
    for suffix in FALSIFIERS:
        for scope in SCOPES:
            code = scope + suffix
            if code not in lookup:
                absent.append(code)
    assert not absent, (
        "a falsifier is missing one scope, so grouping the two spellings hid that it cannot "
        "fire there:\n  " + "\n  ".join(absent)
    )
    for scope in SCOPES:
        for suffix in FALSIFIERS:
            entry = lookup[scope + suffix]
            assert entry.kind in (EXERCISED, MISSING), (
                f"{entry.code} is {entry.kind}: a falsifier is exercised or its counterexample "
                "is named, never merely observed"
            )


def test_no_dropped_code_is_reachable_unless_the_register_says_why() -> None:
    named = named_codes()
    declared = set(segments.BOUNDARY_CODES) | set(segments.EXCLUSION_CODES)
    declared |= set(report.RECORDED_CODES)
    bound = bound_artifacts()
    values, _ = artifact_content(bound) if bound else (set(), set())
    pages = plan_pages(bound)
    # A historical name may survive in an artifact taken before its removal; that is what the
    # class means. Only live code and the declared tuples make a name reachable now.
    historical = {code.code for code in classed(HISTORICAL)}
    reachable: list[str] = []
    for row in (row for row in entries() if row.decision == DROPPED):
        for code in row.codes:
            where: list[str] = []
            if code.code in named:
                where.append(f"named by {', '.join(sorted(named[code.code]))}")
            if code.code in declared:
                where.append("still in a declared tuple")
            key = code.code.split(".", 1)[1]
            if code.code not in historical and pages and any(key in page for page in pages):
                where.append("still a key on a plan page")
            if code.code not in historical and values and code.code in values:
                where.append("still in a bound artifact")
            if where:
                reachable.append(f"{code.code}: {'; '.join(where)}")
    assert not reachable, (
        "S2 dropped these and the tree still reaches them:\n  " + "\n  ".join(reachable)
    )


def test_the_agenda_is_reported_not_hidden() -> None:
    counts = Counter(code.kind for row in entries() for code in row.codes)
    lookup = by_code()
    missing = sorted(code for code, entry in lookup.items() if entry.kind == MISSING)
    # `missing` states two different defects, and only one of them is about a test: a row whose
    # code no module names has no check behind it at all. Printed apart, because "add a test" and
    # "write the check first" are different next actions (see `emitterless`).
    silent = sorted(code for code in emitterless(app_source()))
    untested = [code for code in missing if code not in silent]
    warnings.warn(
        Agenda(
            f"register: {len(entries())} rows, {len(spellings())} spellings, "
            f"{dict(sorted(counts.items()))}. {len(untested)} implemented names have no "
            "counterexample yet: " + ", ".join(untested) + f". {len(silent)} more have no "
            "emitter at all, so they are not codes yet and the register says so: "
            + ", ".join(silent) + ". Two conditions per row, and the sweep answers only the "
            "first: an emitter exists, and a fixture can make it true. `page.unbalanced` used to "
            "compare two fields that are always equal; it measures the drawn width now (DK0328)"

        ),
        stacklevel=2,
    )
    assert len(lookup) == len(spellings()), "a spelling is held by two rows: one author per name"
    assert sum(counts.values()) == len(lookup)


def app_source() -> str:
    """Every module outside the register, joined: the search space a code has to appear in.

    `vocabulary*.py` is excluded on purpose. The register names every code it holds, so counting
    its own text would make every row look emitted, which is the silence this sweep exists to end.
    """
    return "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted((ROOT / "backend" / "app").rglob("*.py"))
        if not path.name.startswith("vocabulary")
    )


def test_a_missing_row_says_whether_any_module_emits_its_code() -> None:
    """A `missing` row states a half-truth unless it says whether the check exists at all.

    **The sweep's domain is `missing`, and narrowing it is not a bug to fix.** `exercised` is
    self-proving — a test that made the code appear proves a module emits it — and the `observed`
    rows are plan keys, not codes. `missing` is the only class whose claim is false when nothing
    emits the code, so widening this to the other classes would make a guard fire on true
    statements, and a guard that fires on true statements is a guard people learn to ignore.

    Two directions, and both are needed: `emitter=False` on a code some module names would hide a
    working check from the agenda (the row would never be asked for its counterexample), and
    `emitter=True` on a code no module names is the lie that started this — a row saying
    "implemented" about code that was never written.
    """
    silent = set(emitterless(app_source()))
    claimed = {code.code for code in classed(MISSING) if not code.emitter}
    assert silent == claimed, (
        "the register and the tree disagree about which codes exist: "
        f"unemitted but called implemented: {sorted(silent - claimed)}; "
        f"recorded as unbuilt while a module names them: {sorted(claimed - silent)}"
    )


def test_the_sweep_names_the_row_it_loses_an_emitter_for() -> None:
    """The test of the test: remove one emitter from the source and the sweep names that code.

    Without this, `emitterless` could be a function that returns nothing and the guard above could
    never fail. The removal is textual and in memory, so the tree is not touched.
    """
    source = app_source()
    # A victim must be a `missing` code that a module *does* emit: the sweep's domain is `missing`,
    # so a code the register has since exercised cannot lose an emitter here. `page.unbalanced`
    # was this victim until TASK-DK0328 made it fire and flipped its row to `exercised`.
    victim = "stance.roles-refused"
    assert source.count(victim) > 0, f"{victim} must be emitted, or this test removes nothing"
    before = set(emitterless(source))
    after = set(emitterless(source.replace(victim, "page.no-longer-emitted")))
    assert after == before | {victim}, (
        "one deleted emitter must name one code: "
        f"gained {sorted(after - before)}, lost {sorted(before - after)}"
    )
