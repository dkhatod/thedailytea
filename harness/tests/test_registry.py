"""`harness/core/registry.py`: which files on this tree are commands, and which are only steps.

These three pin the rule that made `make selftest` red at the tip — a test a recipe runs with pytest
is a step, not an entry point — in both directions and in both scans. They live in their own module
because `test_selftest.py` already sits at its recorded 715-line budget (named debt), and the
sanctioned answer to growth is a module with one responsibility, not a longer file.
"""

from __future__ import annotations

from pathlib import Path

from harness.core.registry import dead_recipe_scripts, discover_entry_points, script_commands


def _tree(tmp_path: Path, recipe: str) -> Path:
    """`tmp_path` with `scripts/gate.py` on disk and a `Makefile` carrying `recipe`."""
    (tmp_path / "scripts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scripts" / "gate.py").write_text("import argparse\n", encoding="utf-8")
    (tmp_path / "Makefile").write_text(recipe, encoding="utf-8")
    return tmp_path


def test_a_pytest_recipe_runs_a_test_and_registers_no_command(tmp_path: Path) -> None:
    """A test file is a step, not an instrument: `verify-static` runs one through pytest.

    The registry asks which **executable** scripts exist and owe a manifest row. pytest owns its
    own argument, so `scripts/tests/test_x.py` is not an entry point and must not read as
    `UNREGISTERED (new)` — that red made the one instrument that has to stay green fail on a
    correct edit (`uv run pytest scripts/tests/test_tool_inventory.py -q`, `Makefile:194`). Depth
    is here too: the rule is a `tests/` directory, wherever it sits.
    """
    root = _tree(
        tmp_path,
        "gate:\n\tuv run pytest scripts/tests/test_x.py -q\n"
        "\tuv run pytest -q scripts/reel/tests/test_y.py\n",
    )
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "tests" / "test_x.py").write_text("import argparse\n", encoding="utf-8")
    nested = root / "scripts" / "reel" / "tests"
    nested.mkdir(parents=True)
    (nested / "test_y.py").write_text("import argparse\n", encoding="utf-8")
    assert script_commands(root) == (), script_commands(root)
    found = discover_entry_points(root)
    assert "scripts/tests/test_x.py" not in found, found
    assert "scripts/reel/tests/test_y.py" not in found, found


def test_a_command_whose_name_holds_test_still_registers(tmp_path: Path) -> None:
    """Narrow on purpose: the rule is the `tests/` directory, never the word "test".

    `scripts/tests_cmd.py` is a command the root `Makefile` runs with `python` (`Makefile:417`). A
    rule exempting every `scripts/` path whose *name* contains "test" — or one special-casing this
    defect's one filename — would retire it silently, so this test fails for both.
    """
    root = _tree(tmp_path, "gate:\n\tuv run python scripts/tests_cmd.py\n")
    (root / "scripts" / "tests_cmd.py").write_text("import argparse\n", encoding="utf-8")
    assert script_commands(root) == ("scripts/tests_cmd.py",), script_commands(root)
    assert "scripts/tests_cmd.py" in discover_entry_points(root)


def test_a_deleted_script_beside_a_deleted_test_is_the_only_phantom(tmp_path: Path) -> None:
    """Both directions of `dead_recipe_scripts`: pytest's argument is pytest's red, not ours.

    A recipe naming a *deleted* test file must not become a registry phantom — the test target
    fails on its own the moment pytest runs, so the registry taking it too would be a second owner
    for one fact. A recipe naming a deleted *script* still is one: no other gate reads a `Makefile`,
    so this scan is that script's only witness.
    """
    root = _tree(
        tmp_path,
        "gate:\n"
        "\tuv run python scripts/gone.py\n"
        "\tuv run pytest scripts/tests/test_gone.py -q\n",
    )
    assert dead_recipe_scripts(root) == ("gate:2 scripts/gone.py",), dead_recipe_scripts(root)
