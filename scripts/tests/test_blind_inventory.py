"""The blind-file inventory: every non-test python file no selector rung attributes.

A blind file — no static importer, not a `conftest.py`, not a test helper in a test directory,
not a declared load site, not matched by a declared `[[visibility.data_edges]]` row — makes
`scripts/impact.py::select` fall back to the whole suite (`no importer: …`). The fallback is
honest and stays; what this file refuses is a **new** blind file arriving unnoticed.

`scripts/blind_pins.json` pins the remaining blind files with a reason each. The guard runs both
directions: a blind file not in the pins reds and names the path and the two ways out (declare a
real edge in `harness/harness.toml [[visibility.data_edges]]`, or pin it with a reason here), and
a pinned path that is no longer blind (or is gone) reds — delete the row and lower the pinned
count, because the list may only shrink.
"""

from __future__ import annotations

import json
from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]
from scripts import impact

ROOT = Path(__file__).resolve().parents[2]
PINS = ROOT / "scripts" / "blind_pins.json"


def _pins() -> dict[str, object]:
    return json.loads(PINS.read_text(encoding="utf-8"))


def _git(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _tree(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "blind@test.invalid")
    _git(root, "config", "user.name", "Blind Test")
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "tree")
    return root


def test_no_new_blind_python_file_arrives_unpinned() -> None:
    """A new blind file reds, naming the path and both ways out."""
    reasons = _pins()["reasons"]
    assert isinstance(reasons, dict)
    found = set(impact.blind_files(ROOT))
    new = sorted(found - set(reasons))
    assert not new, (
        f"{new} is blind: no importer, load site or declared edge reaches it. Two ways out: "
        "declare the real consumer in harness/harness.toml [[visibility.data_edges]] (glob, "
        "tests, why), or pin it with a reason in scripts/blind_pins.json."
    )


def test_the_pinned_inventory_may_only_shrink() -> None:
    """Pins are exact: a stale row reds until it and the count are lowered."""
    pins = _pins()
    reasons = pins["reasons"]
    assert isinstance(reasons, dict)
    assert isinstance(pins["pinned"], int)
    assert len(reasons) == pins["pinned"], (
        f"the blind inventory holds {len(reasons)} rows and pins {pins['pinned']}; "
        "keep the two equal and lower both when a row goes"
    )
    found = set(impact.blind_files(ROOT))
    gone = sorted(set(reasons) - found)
    assert not gone, (
        f"{gone} is no longer blind: delete its row in scripts/blind_pins.json and lower "
        f"`pinned` by {len(gone)} — the list may only shrink"
    )


def test_every_pinned_row_gives_a_reason() -> None:
    """A pin is a judgement a reader can check, never a placeholder string."""
    reasons = _pins()["reasons"]
    assert isinstance(reasons, dict)
    empty = sorted(path for path, row in reasons.items() if not str(row.get("why", "")).strip())
    assert not empty, f"pinned blind files with no reason: {empty}"


def test_the_checkout_declares_valid_edges_and_the_census_writer_edge() -> None:
    """Every row names existing tests and a real glob; `census.py` -> its guard is the point."""
    problems = impact.declared_edge_problems(ROOT)
    assert not problems, "\n".join(problems)
    rows = {edge.glob: edge.tests for edge in impact.data_edges(ROOT)}
    assert "evidence/projection/census.py" in rows, sorted(rows)
    assert "scripts/tests/test_projection_census.py" in rows["evidence/projection/census.py"]
    assert "evidence/projection/census.json" in rows, sorted(rows)


def test_a_declared_edge_with_a_missing_test_is_named(tmp_path: Path) -> None:
    """The declared-but-missing test case: a row naming a nonexistent test is a problem."""
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": (
                '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
                '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.py"\n'
                'tests = ["scripts/tests/test_missing.py"]\n'
                'why = "the guard test does not exist"\n'
            ),
            "evidence__projection__census.py": "VALUE = 1\n",
        },
    )
    problems = impact.declared_edge_problems(root)
    assert any("scripts/tests/test_missing.py" in line for line in problems), problems


def test_blind_files_names_the_unreached_and_skips_declared_imported_and_tests(
    tmp_path: Path,
) -> None:
    """The predicate itself: imported, declared and test files are not blind."""
    edge = (
        '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
        '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.py"\n'
        'tests = ["scripts/tests/test_mod.py"]\n'
        'why = "launched by path in the test; no import statement names it"\n'
    )
    root = _tree(
        tmp_path,
        **{
            "harness__harness.toml": edge,
            "scripts__mod.py": "VALUE = 1\n",
            "scripts__lonely.py": "VALUE = 1\n",
            "scripts__tests__test_mod.py": (
                "from scripts.mod import VALUE\n\ndef test_value():\n    assert VALUE == 1\n"
            ),
            "evidence__projection__census.py": "VALUE = 1\n",
        },
    )
    assert impact.blind_files(root) == ["scripts/lonely.py"]
