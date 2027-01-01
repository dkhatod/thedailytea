"""The scripts/ register gate: every top-level `scripts/*.py` registered, the count ratcheted.

`harness/scripts.toml` owns each row's role and owner plus `ceiling`; `scripts_inventory.py` owns
the rule, the ratchet and the census. The real tree is green on all four; a scratch tree proves
each red — unregistered (exit 1) or no row behind a recipe line, bad role/owner, phantom row, over
`ceiling`, and a `ceiling` or `base_ceiling` bumped with no dated `[[raise]]` row — and the two
ways out, since a red on the real tree would mean committing the defect. `--write` never edits it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import scripts_inventory as inv  # noqa: E402  # pyrefly: ignore[missing-import]

HARNESS_TOML = '[tool.tdt.visibility]\npath_roots = ["harness/", "scripts/", ""]\n'


def _tree(
    root: Path,
    *,
    scripts: tuple[str, ...] = ("one",),
    rows: dict[str, str] | None = None,
    ceiling: int = 1,
    base: int | None = None,
    raises: str = "",
    recipe: str = "",
) -> Path:
    """A scratch checkout: `scripts/*.py`, a `harness/scripts.toml` register and a Makefile."""
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "harness").mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(HARNESS_TOML, encoding="utf-8")
    for name in scripts:
        (root / "scripts" / f"{name}.py").write_text(f'"""{name}."""\n', encoding="utf-8")
    default = '{ role = "library", owner = "harness" }'
    table = rows if rows is not None else dict.fromkeys(scripts, default)
    lines = [
        "version = 1",
        f"base_ceiling = {base if base is not None else ceiling}",
        f"ceiling = {ceiling}",
        'measured = "2026-12-17"',
        raises,
        "[scripts]",
    ]
    lines += [f"{name} = {row}" for name, row in table.items()]
    (root / "harness" / "scripts.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "Makefile").write_text(recipe, encoding="utf-8")
    return root


# --- the real tree: the gate's green -------------------------------------------------------------


def test_every_top_level_script_on_this_tree_is_registered() -> None:
    """No top-level script is left without a make verb or a register row stating role + owner."""
    missing = inv.unregistered(REPO)
    assert missing == (), (
        f"unregistered top-level script(s): {', '.join(missing)} — give each a make verb (a real"
        f" Makefile recipe line) or a {inv.REGISTRY} row with `role` + `owner`"
    )


def test_the_register_rows_state_a_role_and_an_owner_and_name_a_real_file() -> None:
    assert inv.registry_problems(REPO) == ()


def test_the_top_level_count_holds_the_ceiling() -> None:
    problems = inv.ratchet_problems(REPO)
    assert problems == (), "\n".join(problems)


def test_the_committed_inventory_is_this_tree() -> None:
    """`scripts/scripts_inventory.json` is derived: stale is red until re-derived."""
    if derive_gate.integration_mode():
        drift = inv.drift(REPO)
        assert drift == (), "\n".join(drift)
    else:
        assert inv.unregistered(REPO) == ()
        assert inv.registry_problems(REPO) == ()
        assert inv.ratchet_problems(REPO) == ()


# --- the gate's red: unregistered, and the two ways out ------------------------------------------


def test_a_new_script_with_no_verb_and_no_row_is_unregistered(tmp_path: Path) -> None:
    root = _tree(tmp_path, scripts=("one", "two"), ceiling=2)
    (root / "scripts" / "three.py").write_text('"""three."""\n', encoding="utf-8")
    assert inv.unregistered(root) == ("three",)
    assert any("unregistered" in line and "three" in line for line in inv.check(root))


def test_a_make_recipe_line_registers_a_script_without_a_row(tmp_path: Path) -> None:
    """A `make` verb is registration: the recordable spelling is the recipe line itself."""
    recipe = "two:\n\tuv run python scripts/two.py\n"
    root = _tree(
        tmp_path,
        scripts=("one", "two"),
        rows={"one": '{ role = "gate", owner = "harness" }'},
        ceiling=2,
        recipe=recipe,
    )
    assert inv.unregistered(root) == ()
    assert inv.registry_problems(root) == ()


def test_a_row_without_role_or_owner_is_not_a_registration(tmp_path: Path) -> None:
    rows = {
        "one": '{ role = "gate", owner = "harness" }',
        "two": '{ role = "script", owner = "harness" }',
        "three": '{ role = "gate", owner = "" }',
    }
    root = _tree(tmp_path, scripts=("one", "two", "three"), rows=rows, ceiling=3)
    assert inv.unregistered(root) == ("three", "two")
    problems = inv.registry_problems(root)
    assert any("two" in line and "role" in line for line in problems)
    assert any("three" in line and "owner" in line for line in problems)


def test_a_row_for_a_file_not_on_the_tree_is_a_phantom(tmp_path: Path) -> None:
    rows = dict.fromkeys(("one", "gone"), '{ role = "gate", owner = "harness" }')
    root = _tree(tmp_path, scripts=("one",), rows=rows, ceiling=2)
    problems = inv.registry_problems(root)
    assert any("gone" in line and "not on this tree" in line for line in problems)


# --- the ratchet: over the ceiling, the named raise, and add + delete ----------------------------


def test_one_script_past_the_ceiling_is_red_and_names_both_ways_out(tmp_path: Path) -> None:
    root = _tree(tmp_path, scripts=("one", "two"), ceiling=1)
    problems = inv.ratchet_problems(root)
    assert any("exceed the ceiling of 1" in line for line in problems)
    assert any("Graduation" in line and "[[raise]]" in line for line in problems)


def test_deleting_one_script_keeps_the_ratchet_green(tmp_path: Path) -> None:
    """Add + delete: a merge adding a script retires one and the count holds at the ceiling."""
    root = _tree(tmp_path, scripts=("one", "two"), ceiling=1)
    assert inv.ratchet_problems(root) != ()
    (root / "scripts" / "two.py").unlink()
    assert inv.ratchet_problems(root) == ()
    assert inv.unregistered(root) == ()


def test_a_dated_named_raise_buys_a_slot_and_a_silent_bump_is_red(tmp_path: Path) -> None:
    raise_block = '[[raise]]\ndate = "2026-12-17"\nwhy = "a second script proved an invariant"\n'
    root = _tree(tmp_path, scripts=("one", "two"), ceiling=2, base=1, raises=raise_block)
    assert inv.ratchet_problems(root) == ()
    silent = _tree(tmp_path / "silent", scripts=("one", "two"), ceiling=2, base=1)
    problems = inv.ratchet_problems(silent)
    assert any("exceeds base_ceiling 1 + 0 named raise(s)" in line for line in problems)


def test_a_raise_row_needs_a_date_and_a_why(tmp_path: Path) -> None:
    no_why = _tree(
        tmp_path / "a",
        scripts=("one",),
        ceiling=1,
        base=1,
        raises='[[raise]]\ndate = "2026-12-17"\nwhy = ""\n',
    )
    assert any("non-empty `why`" in line for line in inv.ratchet_problems(no_why))
    no_date = _tree(
        tmp_path / "b",
        scripts=("one",),
        ceiling=1,
        base=1,
        raises='[[raise]]\ndate = "17 Dec"\nwhy = "named"\n',
    )
    assert any("YYYY-MM-DD" in line for line in inv.ratchet_problems(no_date))


def test_more_than_one_slot_past_the_base_needs_that_many_raises(tmp_path: Path) -> None:
    raises = '[[raise]]\ndate = "2026-12-17"\nwhy = "the first slot"\n'
    root = _tree(tmp_path, scripts=("one", "two", "three"), ceiling=3, base=1, raises=raises)
    problems = inv.ratchet_problems(root)
    assert any("base_ceiling 1 + 1 named raise(s)" in line for line in problems)


# --- the census: written by the owner, never the rule --------------------------------------------


def test_a_rebased_opening_ceiling_is_red_even_when_ceiling_moves_with_it(tmp_path: Path) -> None:
    """The opening cap is pinned: raising `base_ceiling` and `ceiling` together buys no slot."""
    assert inv.OPENING_CEILING == 186
    raises = '[[raise]]\ndate = "2026-12-17"\nwhy = "one slot"\n'
    root = _tree(tmp_path, scripts=("one", "two"), ceiling=188, base=187, raises=raises)
    assert any("exceeds pinned cap 186" in line for line in inv.ratchet_problems(root))


def test_write_regenerates_the_inventory_and_never_touches_the_register(tmp_path: Path) -> None:
    root = _tree(tmp_path, scripts=("one",), ceiling=1)
    before = (root / "harness" / "scripts.toml").read_text(encoding="utf-8")
    assert inv.main(["--write"], root=root) == 0
    assert (root / "harness" / "scripts.toml").read_text(encoding="utf-8") == before
    assert inv.drift(root) == ()
    data = json.loads((root / inv.INVENTORY).read_text(encoding="utf-8"))
    assert data["count"] == 1
    assert data["scripts"]["one"]["role"] == "library"
    assert data["scripts"]["one"]["owner"] == "harness"
    (root / "scripts" / "two.py").write_text('"""two."""\n', encoding="utf-8")
    assert any("two" in line for line in inv.drift(root))


def test_check_is_the_pin_writers_drift_check_and_gate_runs_every_rule(tmp_path: Path) -> None:
    root = _tree(tmp_path, scripts=("one",), ceiling=1)
    assert inv.main(["--check"], root=root) == 1
    assert inv.main(["--write"], root=root) == 0
    assert inv.main(["--check"], root=root) == 0
    assert inv.main(["--gate"], root=root) == 0
    (root / "scripts" / "two.py").write_text('"""two."""\n', encoding="utf-8")
    assert inv.main(["--check"], root=root) == 1
    assert inv.main(["--gate"], root=root) == 1


def test_gate_without_a_scripts_directory_is_not_measured(tmp_path: Path) -> None:
    assert inv.main(["--gate"], root=tmp_path) == 2


def test_the_census_counts_every_top_level_script_including_the_package_marker() -> None:
    data = (
        json.loads((REPO / inv.INVENTORY).read_text(encoding="utf-8"))
        if derive_gate.integration_mode()
        else inv.build(REPO)
    )
    assert sorted(data["scripts"]) == list(inv.top_level(REPO))
    assert data["count"] == len(data["scripts"])
    assert "__init__" in data["scripts"]
