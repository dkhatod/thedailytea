"""The guard that makes a recurring review finding stay closed.

`scripts/review_verdict.py` classifies each verdict `followups` entry: a one-off stays in
`FOLLOWUPS.md`, a *class* also gets a row in `scripts/defect_classes.json` naming the test that
guards it. A class row is only worth what its guard can be run against, so this module is the gate:

- every row carries `class`, `finding`, `guard`, `since` and `owner`; `since` is the ISO date
  the class was first identified, and the document's `measured` is `{at, base}` — the date and
  sha the roster was last re-measured at, so the block cannot be deleted while green;
- a class appears once (a duplicate means two owners for one rule);
- the guard nodeid exists in the tree, is not skipped, and is green (one pytest run over all
  guards, so the guard tests themselves are the proof the loop did not become decor).

The falsifiers live here too: a row without a guard, a guard that names no test, a skipped guard,
a duplicate class, a missing `measured` block and a non-date `since` must all red, or the gate is
prose.
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ROOT / "scripts" / "defect_classes.json"
REQUIRED = ("class", "finding", "guard", "since", "owner")


def _document(path: Path = CLASSES) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _is_skipped(node: ast.FunctionDef | ast.AsyncFunctionDef, tree: ast.Module) -> bool:
    """A statically skipped test is not a guard: `@pytest.mark.skip` or a module `pytestmark`."""
    for decorator in node.decorator_list:
        if "skip" in ast.unparse(decorator):
            return True
    for statement in tree.body:
        marks = isinstance(statement, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "pytestmark"
            for target in statement.targets
        )
        if marks and "skip" in ast.unparse(statement.value):
            return True
    return False


def _guard_problem(guard: str, *, root: Path) -> str | None:
    """Why `guard` (`<path>::<test>`) names no real, unskipped test, or None."""
    parts = guard.split("::")
    if len(parts) != 2 or not parts[0].endswith(".py") or not parts[1].startswith("test_"):
        return "is not a pytest nodeid (<path>.py::test_name)"
    path, name = root / parts[0], parts[1]
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as reason:
        return f"cannot be collected ({reason})"
    tests = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }
    if name not in tests:
        return "names no test in that file"
    if _is_skipped(tests[name], tree):
        return "is skipped"
    return None


def _iso_date_problem(value: object, label: str) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return f"{label}: missing"
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return f"{label}: {value} is not an ISO date (YYYY-MM-DD)"
    return None


def _measured_problems(document: dict[str, Any]) -> list[str]:
    measured = document.get("measured")
    if not isinstance(measured, dict):
        return ["measured: missing or not an object"]
    problems: list[str] = []
    at_problem = _iso_date_problem(measured.get("at"), "measured at")
    if at_problem:
        problems.append(at_problem)
    base = measured.get("base")
    if not isinstance(base, str) or not base.strip():
        problems.append("measured: no base")
    return problems


def class_problems(document: dict[str, Any], *, root: Path = ROOT) -> list[str]:
    """Why `scripts/defect_classes.json` has rotted. Empty means every class has a real guard."""
    rows = document.get("classes")
    if not isinstance(rows, list) or not rows:
        return ["classes: names no defect class"]
    problems: list[str] = _measured_problems(document)
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            problems.append(f"row {index}: not an object")
            continue
        name = str(row.get("class") or f"row {index}")
        for key in REQUIRED:
            value = row.get(key)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"{name}: no {key}")
        since = row.get("since")
        if isinstance(since, str) and since.strip():
            problem = _iso_date_problem(since, f"{name}: since")
            if problem:
                problems.append(problem)
        guard = row.get("guard")
        if isinstance(guard, str) and guard.strip():
            problem = _guard_problem(guard, root=root)
            if problem:
                problems.append(f"{name}: guard {guard} {problem}")
        if isinstance(row.get("class"), str) and row["class"].strip():
            if row["class"] in seen:
                problems.append(f"{name}: duplicate class")
            seen.add(row["class"])
    return problems


def test_the_checked_in_classes_all_name_a_real_guard() -> None:
    assert class_problems(_document()) == []


def test_every_guard_nodeid_is_green_and_not_skipped() -> None:
    document = _document()
    assert class_problems(document) == [], "a row with no real guard is not runnable"
    guards = [row["guard"] for row in document["classes"]]
    sys.path.insert(0, str(ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run([sys.executable, "-m", "pytest", "-q", "-rs", *guards], cwd=ROOT, timeout=600)
    assert ran.code == 0, ran.stdout[-2000:] + ran.stderr[-1000:]
    assert "skipped" not in ran.stdout, ran.stdout[-500:]
    assert f"{len(guards)} passed" in ran.stdout, ran.stdout[-500:]


def test_a_row_without_a_guard_reds(tmp_path: Path) -> None:
    document = _document()
    document["classes"][0]["guard"] = ""
    assert any("no guard" in one for one in class_problems(document, root=tmp_path))


def test_a_guard_that_names_no_test_reds(tmp_path: Path) -> None:
    document = _document()
    document["classes"][0]["guard"] = "scripts/tests/test_taxonomy.py::test_never_written"
    problems = class_problems(document, root=ROOT)
    assert any("names no test" in one for one in problems), problems


def test_a_skipped_guard_reds(tmp_path: Path) -> None:
    (tmp_path / "test_probe.py").write_text(
        "import pytest\n\n@pytest.mark.skip(reason='no')\ndef test_skipped() -> None:\n    pass\n",
        encoding="utf-8",
    )
    document = _document()
    document["classes"][0]["guard"] = "test_probe.py::test_skipped"
    assert any("is skipped" in one for one in class_problems(document, root=tmp_path))


def test_a_duplicate_class_reds() -> None:
    document = _document()
    document["classes"].append(dict(document["classes"][0]))
    assert any("duplicate class" in one for one in class_problems(document))


def test_a_missing_or_malformed_measured_block_reds() -> None:
    document = _document()
    del document["measured"]
    assert any("measured" in one for one in class_problems(document))
    document = _document()
    document["measured"] = {"at": "16 Dec", "base": ""}
    problems = class_problems(document)
    assert any("measured at" in one and "ISO date" in one for one in problems), problems
    assert any("no base" in one for one in problems), problems


def test_a_non_date_since_reds() -> None:
    document = _document()
    document["classes"][0]["since"] = "last Tuesday"
    problems = class_problems(document)
    assert any("since" in one and "ISO date" in one for one in problems), problems


def test_an_empty_or_malformed_document_reds(tmp_path: Path) -> None:
    assert class_problems({"classes": []}) == ["classes: names no defect class"]
    bad = tmp_path / "defect_classes.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        _document(bad)
