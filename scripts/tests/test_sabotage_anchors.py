"""Fast checks that every sabotage catalogue anchor still points at one real line."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import sabotage_catalogue  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = Path(__file__).resolve().parents[2]

WHOLE_NAMESPACE = {
    "arch-importlinter-config": 17,
    "arch-contracts-declared": 16,
}


def anchor_problems(
    root: Path,
    entries: Iterable[sabotage.Entry],
    expected: Mapping[str, int] = WHOLE_NAMESPACE,
) -> list[str]:
    """Every find anchor matches its declared count once; every target and guard file exists."""
    found: list[str] = []
    entries = list(entries)
    names = {entry.name for entry in entries}
    for name in sorted(set(expected) - names):
        found.append(f"{name}: expected-match declaration names no entry")
    for entry in entries:
        target = root / entry.target
        guard = root / entry.guard.split("::", 1)[0].split()[0]
        if not guard.is_file():
            found.append(f"{entry.name}: guard file does not exist: {guard.relative_to(root)}")
        if entry.create:
            if target.exists():
                found.append(f"{entry.name}: create target already exists: {entry.target}")
            continue
        if not target.is_file():
            found.append(f"{entry.name}: target file does not exist: {entry.target}")
            continue
        count = target.read_text(encoding="utf-8").count(entry.find)
        want = expected.get(entry.name, 1)
        if count != want:
            found.append(f"{entry.name}: anchor matches {count}, expected {want}: {entry.target}")
    return found


def entry(**overrides: object) -> sabotage.Entry:
    fields: dict[str, object] = {
        "name": "probe",
        "guard": "guards/test_guard.py::test_probe",
        "target": "guarded.py",
        "find": "VALUE = 1",
        "replace": "VALUE = 2",
        "gate": "true",
        "expect": "red",
    }
    fields.update(overrides)
    return sabotage.Entry(**fields)  # type: ignore[arg-type]


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_real_catalogue_has_one_live_anchor_per_row() -> None:
    assert anchor_problems(ROOT, sabotage_catalogue.ENTRIES) == []


def test_a_missing_anchor_target_file_is_red(tmp_path: Path) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    assert anchor_problems(tmp_path, [entry(target="gone.py")], {}) == [
        "probe: target file does not exist: gone.py"
    ]


def test_a_moved_anchor_line_is_red(tmp_path: Path) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    write(tmp_path, "guarded.py", "VALUE = 3\n")
    assert anchor_problems(tmp_path, [entry()], {}) == [
        "probe: anchor matches 0, expected 1: guarded.py"
    ]


def test_a_duplicate_anchor_is_red(tmp_path: Path) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    write(tmp_path, "guarded.py", "VALUE = 1\nVALUE = 1\n")
    assert anchor_problems(tmp_path, [entry()], {}) == [
        "probe: anchor matches 2, expected 1: guarded.py"
    ]


def test_a_declared_whole_namespace_multiplicity_is_exact(tmp_path: Path) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    write(tmp_path, "guarded.py", "VALUE = 1\nVALUE = 1\n")
    row = entry(name="multi")
    assert anchor_problems(tmp_path, [row], {"multi": 2}) == []
    assert anchor_problems(tmp_path, [row], {"multi": 3}) == [
        "multi: anchor matches 2, expected 3: guarded.py"
    ]


def test_a_missing_guard_file_is_red(tmp_path: Path) -> None:
    write(tmp_path, "guarded.py", "VALUE = 1\n")
    assert anchor_problems(tmp_path, [entry()], {}) == [
        "probe: guard file does not exist: guards/test_guard.py"
    ]


def test_a_create_target_that_exists_is_red(tmp_path: Path) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    write(tmp_path, "created.py", "")
    row = entry(create="x", find="", replace="", target="created.py")
    assert anchor_problems(tmp_path, [row], {}) == [
        "probe: create target already exists: created.py"
    ]


@pytest.mark.parametrize("declared", [{"ghost": 2}])
def test_a_stale_expected_match_declaration_is_red(
    tmp_path: Path, declared: Mapping[str, int]
) -> None:
    write(tmp_path, "guards/test_guard.py", "")
    write(tmp_path, "guarded.py", "VALUE = 1\n")
    assert anchor_problems(tmp_path, [entry()], declared)[0].startswith("ghost:")
