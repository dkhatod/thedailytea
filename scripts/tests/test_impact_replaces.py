"""Declared replacement paths: a deleted script mapped to its live replacement avoids the suite."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (str(ROOT), str(Path(__file__).resolve().parent)):
    if path not in sys.path:
        sys.path.insert(0, path)

from scripts import impact, pr_stack  # noqa: E402
from test_impact_base import _committed, _write  # noqa: E402  # pyrefly: ignore[missing-import]

VISIBILITY = '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
EDGE = VISIBILITY + (
    '\n[[tool.tdt.visibility.data_edges]]\nglob = "scripts/new.py"\n'
    'replaces = "scripts/old.py"\ntests = ["scripts/tests/test_mod.py"]\n'
    'why = "the replacement owns the old script tests"\n'
)


def test_a_declared_replacement_attributes_a_deleted_script(tmp_path: Path) -> None:
    root = _committed(tmp_path, **{"scripts__old.py": "VALUE = 1\n"})
    _write(root, "pyproject.toml", EDGE)
    (root / "scripts/old.py").unlink()
    _write(root, "scripts/new.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.removed == (), found.removed
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert "rename (1 moved path(s))" in found.rule, found.rule
    assert "declared" in found.rule, found.rule


def test_a_deleted_script_without_replaces_still_falls_back(tmp_path: Path) -> None:
    root = _committed(tmp_path, **{"scripts__old.py": "VALUE = 1\n"})
    (root / "scripts/old.py").unlink()
    _write(root, "scripts/new.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/old.py" in found.fallback, found.fallback


def test_the_live_tree_declares_the_replacement_and_stack_rules_edges() -> None:
    assert not impact.declared_edge_problems(ROOT)
    rows = {edge.glob for edge in impact.data_edges(ROOT)}
    assert {"scripts/gen_reader_wire.py", "scripts/stack_rules.json"} <= rows, sorted(rows)
    stacks, rules = pr_stack.load_rules(pr_stack.RULES)
    assert not pr_stack._report_unanswerable(stacks, rules)
