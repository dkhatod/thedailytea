"""`make impact-base`: the branch's change -> its reverse closure -> the tests, or *why not*.

The two halves of this file are the two halves of the target. The first is the selection: a real
`git init` repo, real files, real commits, because the question is about a checkout and a dict
would answer a different one. The second is the fallback, and it is the half that decides whether a
scoped gate can be trusted at all: every case the import graph cannot attribute must hand the whole
suite back and say so. A scoped gate that silently ran fewer tests than the risk is worse than the
slow one it replaces.

The attribution ladder is `scripts/impact.py`'s `select()`: imports, then pytest (a `conftest.py`,
a changed test file, a helper nothing names in a test directory), then a deletion's importers
(statements still in the tree and files that named the path at `base`). What
is left is the fallback: a declared load site, a file nothing imports, and a tree that declares no
`[visibility]` layout.
"""

from __future__ import annotations

import sys
from pathlib import Path

# This module imports the repo packages at collection time: the xdist worker that collects it
# under `make tests -n` has no rootdir on `sys.path` (importlib mode; the root conftest insert is
# skipped in workers), so the insert is its own -- the same one `harness/tests` modules make.
REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import impact, impact_deletion, verify_changed  # noqa: E402

MAKEFILE = "selftest:\n\t@echo ok\n"
MODULE = "VALUE = 1\n"
TEST = "from scripts.mod import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n"


def _git(root: Path, *args: str) -> str:
    """A git command in the fixture repo, through the tracked runner, not a raw spawn."""
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _committed(tmp_path: Path, **files: str) -> Path:
    """A repo whose HEAD already holds `files`, so the working tree's edits are the change."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "impact@test.invalid")
    _git(root, "config", "user.name", "Impact Test")
    _write(root, "Makefile", MAKEFILE)
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/mod.py", MODULE)
    _write(root, "scripts/tests/__init__.py", "")
    _write(root, "scripts/tests/test_mod.py", TEST)
    _write(
        root,
        "harness/harness.toml",
        # A checkout declares where its own python lives (`[visibility]`); the graph library
        # holds no product directory in a constant, so a fixture says what this repo says.
        '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n',
    )
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def test_an_imported_module_selects_the_test_that_imports_it(tmp_path: Path) -> None:
    """The attributed case, and the number the owner asked for: one file in, one test file out."""
    root = _committed(tmp_path)
    _write(root, "scripts/mod.py", MODULE + "OTHER = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/mod.py",)
    assert found.tests == ("scripts/tests/test_mod.py",)
    assert found.fallback == "", found.fallback
    assert found.command() == 'make tests FILES="scripts/tests/test_mod.py"'
    assert found.universe >= 1


def test_a_module_nothing_imports_falls_back_with_its_reason(tmp_path: Path) -> None:
    """`scripts/impact.py` itself: a subprocess or nothing consumes it, and the graph cannot say.

    This is not a corner: it is the shape of every standalone CLI in `scripts/`, and it is why this
    lane's own branch takes the fallback.
    """
    root = _committed(tmp_path, scripts__lonely="VALUE = 1\n")
    _write(root, "scripts/lonely.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/lonely.py",)
    assert found.tests == ()
    assert found.fallback.startswith("no importer:"), found.fallback
    assert "scripts/lonely.py" in found.fallback


def test_a_module_directly_under_a_scan_root_is_not_a_helper_for_top_level_tests(
    tmp_path: Path,
) -> None:
    """A declared scan root is not a test directory even when it sits above test files.

    impact-recall ``scripts/seam_impact.py:64``: without the scan-root subtraction an unimported
    module directly under a ``[visibility] scan_roots`` entry that holds tests was called a test
    helper and the selection covered every test beside it. The fallback is the honest answer.
    """
    root = _committed(
        tmp_path,
        **{
            "harness__harness.toml": (
                '[visibility]\npath_roots = ["scripts/", ""]\n'
                'scan_roots = ["scripts", "scripts/tests"]\n'
            )
        },
    )
    _write(root, "scripts/tests/lonely.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/tests/lonely.py",)
    assert found.fallback.startswith("no importer:"), found.fallback
    assert "scripts/tests/lonely.py" in found.fallback
    assert found.tests == (), found.tests


def test_a_changed_tool_script_named_test_selects_its_owning_test_not_the_tool(
    tmp_path: Path,
) -> None:
    """Top-level `scripts/test_*.py` is a tool module, not a pytest file `verify-changed` runs.

    The taxonomy tool and its report formatter were selected as tests that ran themselves, so the
    gate asked pytest for files with zero tests and the skip guard refused NOT MEASURED. The real
    owning test imports the tool and must be the only selected file.
    """
    root = _committed(
        tmp_path,
        **{
            "scripts__test_taxonomy.py": MODULE,
            "scripts__test_taxonomy_report.py": (
                "from scripts.test_taxonomy import VALUE\n\nREPORT = VALUE\n"
            ),
            "scripts__tests__test_taxonomy.py": (
                "from scripts.test_taxonomy import VALUE\n\n\n"
                "def test_value():\n    assert VALUE == 1\n"
            ),
        },
    )
    _write(root, "scripts/test_taxonomy.py", MODULE + "OTHER = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/test_taxonomy.py",)
    assert found.tests == ("scripts/tests/test_taxonomy.py",)
    assert found.fallback == "", found.fallback
    assert verify_changed.route(found) == verify_changed.SELECTED
    plan = "\n".join(verify_changed.plan_lines(found))
    assert "make tests FILES=scripts/tests/test_taxonomy.py" in plan, plan
    assert "FILES=scripts/test_taxonomy.py" not in plan, plan
    assert "FILES=scripts/test_taxonomy_report.py" not in plan, plan


def test_a_helper_under_a_test_directory_still_covers_the_tests_there(tmp_path: Path) -> None:
    """The helper rung survives the scan-root exclusion: a helper *inside* a test directory.

    `scripts/tests/helper.py` is not a scan root, so an unimported module there still selects the
    tests beside it -- the tightening removed only the scan root itself, not the rule.
    """
    root = _committed(tmp_path, **{"scripts__tests__helper.py": "VALUE = 1\n"})
    _write(root, "scripts/tests/helper.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert "test helper" in found.rule, found.rule


def test_a_changed_conftest_selects_every_test_under_it(tmp_path: Path) -> None:
    """pytest loads every `conftest.py` for the tests under it: that is a selection, not a fallback.

    `conftest.py` has no importer by construction (pytest imports it), so the graph could only say
    "cannot attribute". The tests it is loaded for are exactly the ones under its directory.
    """
    root = _committed(tmp_path, **{"scripts/tests/conftest.py": "import pytest\n"})
    _write(root, "scripts/tests/conftest.py", "import pytest\n\nX = 1\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule.startswith("pytest"), found.rule


def test_a_deletion_selects_the_tests_that_import_the_deleted_path(tmp_path: Path) -> None:
    """A removal takes away the path a test had; the import statement that named it survives.

    Following an edge *to* a file that is gone is impossible, so the closure came back empty and
    the whole suite ran. The importers of the deleted path are exactly the files that now break,
    and the graph can name them from the statements still in the tree.
    """
    root = _committed(tmp_path)
    (root / "scripts" / "mod.py").unlink()
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule.startswith("deletion"), found.rule


def test_a_declared_load_site_falls_back(tmp_path: Path) -> None:
    """The plugin host executes a package by glob; an import graph is blind to it by construction.

    `selector_closure.LOAD_SITES` declares the edge instead of guessing it, so the scoped gate can
    say "this one is opened by path" and hand the suite back rather than print a confident nothing.
    """
    site = next(
        row for row in impact.selector_closure.LOAD_SITES if row.glob == "plugins/*/*/__init__.py"
    )
    opened = site.glob.replace("/*/*/__init__.py", "/desks/parlour/__init__.py")
    root = _committed(tmp_path, **{opened.replace("/", "__"): ""})
    _write(root, opened, "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback.startswith("load site:"), found.fallback
    assert opened in found.fallback


def test_nothing_changed_selects_nothing_and_is_not_a_fallback(tmp_path: Path) -> None:
    """A doc-only branch has no python change: the static stage is the whole answer, not a miss."""
    root = _committed(tmp_path)
    found = impact.select(root, "HEAD")
    assert found.changed == ()
    assert found.tests == ()
    assert found.fallback == ""


def _chain(tmp_path: Path, edges: int) -> Path:
    """A repo whose only test reaches `scripts/mod.py` through exactly `edges` import edges.

    Depth is what `search_depth` counts from the *test* to the changed file, so `edges=1` is the
    fixture every other test here uses (test -> mod) and each extra hop adds one module in
    between. `_committed`'s shallow test is removed from the base: two paths to the changed file
    would answer a boundary question with whichever one happened to be cheap.
    """
    hops = [f"scripts/c{index}.py" for index in range(1, edges)]
    files: dict[str, str] = {}
    tail, name = "scripts.mod", "VALUE"
    for hop in reversed(hops):
        local = "V" + hop.removeprefix("scripts/c").removesuffix(".py")
        files[hop] = f"from {tail} import {name}\n\n{local} = {name}\n"
        tail, name = hop.removesuffix(".py").replace("/", "."), local
    files["scripts/tests/test_deep.py"] = (
        f"from {tail} import {name}\n\n\ndef test_deep() -> None:\n    assert {name}\n"
    )
    root = _committed(tmp_path, **{rel.replace("/", "__"): text for rel, text in files.items()})
    _git(root, "rm", "-q", "scripts/tests/test_mod.py")
    _git(root, "commit", "-qm", "one deep path")
    _write(root, "scripts/mod.py", MODULE + "OTHER = 2\n")  # the change, imported by the chain
    return root


def test_the_documented_depth_is_the_boundary_and_one_edge_past_it_is_cap_hit(
    tmp_path: Path,
) -> None:
    """The selection is bounded at `MAX_TEST_DEPTH` edges, and the boundary is inclusive.

    `impact` prints the cap on every receipt and `cap_hit` names what fell outside it, and neither
    had a test: nothing pinned *which side of the last edge* a test sits on. A filter that read
    `<` instead of `<=` would drop a test at exactly the documented depth and the only symptom
    would be a smaller selection -- the failure `verify-changed` exists to refuse.
    """
    depth = impact.selector_closure.MAX_TEST_DEPTH
    at = tmp_path / "at"
    at.mkdir()
    found_at = impact.select(_chain(at, edges=depth), "HEAD")
    assert found_at.tests == ("scripts/tests/test_deep.py",), found_at.tests
    assert found_at.fallback == "", found_at.fallback

    past = tmp_path / "past"
    past.mkdir()
    found_past = impact.select(_chain(past, edges=depth + 1), "HEAD")
    assert found_past.tests == (), found_past.tests
    assert found_past.cap_hit, "one edge past the cap must be reported, not silently dropped"


def test_a_deletion_whose_importer_dropped_the_import_selects_the_surviving_test(
    tmp_path: Path,
) -> None:
    """The base tree still knows who named the deleted module, even after the cleanup edit.

    `test_toolbelt_card.py` deleted beside `toolbelt_card.py` and the other tests edited to drop
    the import left no statement naming it at HEAD, so the deletion rung fell back to the whole
    suite. The surviving test named the module at `base`; that is the file the removal broke.
    """
    root = _committed(tmp_path)
    (root / "scripts" / "mod.py").unlink()
    _write(root, "scripts/tests/test_mod.py", "def test_value():\n    assert True\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule.startswith("deletion (1 base-tree importer(s) named it)"), found.rule


def test_a_deleted_module_nobody_named_at_base_still_falls_back(tmp_path: Path) -> None:
    """No head namer and no base namer: the old honest deletion sentence stays."""
    root = _committed(tmp_path, **{"scripts/unused.py": "VALUE = 1\n"})
    (root / "scripts" / "unused.py").unlink()
    found = impact.select(root, "HEAD")
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/unused.py" in found.fallback
    assert found.tests == (), found.tests


def test_a_deleted_module_whose_only_importer_was_deleted_with_it_falls_back(
    tmp_path: Path,
) -> None:
    """A deleted test cannot be selected; with no survivor the fallback is the answer."""
    root = _committed(tmp_path)
    (root / "scripts" / "mod.py").unlink()
    (root / "scripts" / "tests" / "test_mod.py").unlink()
    found = impact.select(root, "HEAD")
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/mod.py" in found.fallback
    assert found.tests == (), found.tests


def test_a_deletion_does_not_widen_to_an_unrelated_surviving_test(tmp_path: Path) -> None:
    """The base-tree namers are the files that named the removed path, never the whole suite."""
    root = _committed(
        tmp_path,
        **{"scripts/tests/test_other.py": "def test_other() -> None:\n    assert True\n"},
    )
    (root / "scripts" / "mod.py").unlink()
    _write(root, "scripts/tests/test_mod.py", "def test_value():\n    assert True\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests


def test_a_deleted_declared_data_file_still_selects_its_declared_test(tmp_path: Path) -> None:
    """The `--diff-filter=ACMRD` data-edge deletion path (`blind-selection-edges-pass2`) holds."""
    edge = (
        '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
        '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.json"\n'
        'tests = ["scripts/tests/test_mod.py"]\n'
        'why = "opened by path in the test; nothing imports it"\n'
    )
    root = _committed(
        tmp_path,
        **{
            "harness/harness.toml": edge,
            "evidence/projection/census.json": '{"counts": {}}\n',
        },
    )
    (root / "evidence" / "projection" / "census.json").unlink()
    found = impact.select(root, "HEAD")
    assert found.data == ("evidence/projection/census.json",), found.data
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule


def test_a_deletion_reaches_the_tests_through_a_surviving_helper(tmp_path: Path) -> None:
    """A surviving non-test importer that dropped the import still seeds the closure."""
    root = _committed(
        tmp_path,
        **{
            "scripts/helper.py": "from scripts.mod import VALUE\n\nDOUBLED = VALUE * 2\n",
            "scripts/tests/test_helper.py": (
                "from scripts.helper import DOUBLED\n\n\ndef test_doubled() -> None:\n"
                "    assert DOUBLED == 2\n"
            ),
        },
    )
    (root / "scripts" / "mod.py").unlink()
    (root / "scripts" / "tests" / "test_mod.py").unlink()
    _write(root, "scripts/helper.py", "VALUE = 1\n\nDOUBLED = VALUE * 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_helper.py",), found.tests
    assert found.rule.startswith("deletion (1 base-tree importer(s) named it)"), found.rule


def test_a_renamed_test_file_is_unknowable_and_falls_back(tmp_path: Path) -> None:
    """A rename is not inferred: the base path is gone at HEAD, so no survivor is named."""
    root = _committed(tmp_path)
    _git(root, "rm", "-q", "scripts/mod.py")
    _git(root, "mv", "scripts/tests/test_mod.py", "scripts/tests/test_renamed.py")
    _write(root, "scripts/tests/test_renamed.py", "def test_value():\n    assert True\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "delete mod and drop the import in the renamed test")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/mod.py" in found.fallback
    assert verify_changed.route(found) == verify_changed.WHOLE_SUITE


def test_a_renamed_test_that_still_names_the_deleted_path_is_selected(tmp_path: Path) -> None:
    """The other half of the rename rule: the statement is still in the tree, so it is answered."""
    root = _committed(tmp_path)
    _git(root, "rm", "-q", "scripts/mod.py")
    _git(root, "mv", "scripts/tests/test_mod.py", "scripts/tests/test_renamed.py")
    _git(root, "commit", "-qm", "delete mod and rename its test")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_renamed.py",), found.tests


# why: rename detection reports R not D, so old-path namers still seed · ci-owner-tests-timeout-1


def test_a_pure_rename_is_mapped_old_to_new_and_not_a_deletion(tmp_path: Path) -> None:
    """`git mv` is `R100`: the deletion rung must be told the move, not left reading no path."""
    root = _committed(tmp_path)
    _git(root, "mv", "scripts/mod.py", "scripts/mod2.py")
    _write(
        root,
        "scripts/tests/test_mod.py",
        "from scripts.mod2 import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "rename scripts/mod.py -> scripts/mod2.py")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    assert impact_deletion.deletions(root, base) == []
    assert impact_deletion.renames(root, base) == [("scripts/mod.py", "scripts/mod2.py")]


def test_a_pure_rename_selects_the_new_path_and_falls_back_to_no_one(tmp_path: Path) -> None:
    """A move whose importer follows it is attributed through the new path, not the old closure."""
    root = _committed(tmp_path)
    _git(root, "mv", "scripts/mod.py", "scripts/mod2.py")
    _write(
        root,
        "scripts/tests/test_mod.py",
        "from scripts.mod2 import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "rename with its importer updated")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert "rename (1 moved path(s))" in found.rule, found.rule


def test_a_renamed_module_still_selects_a_test_that_names_its_old_path(tmp_path: Path) -> None:
    """A rename hides the old path from `--diff-filter=D`; a stale importer is still broken."""
    root = _committed(
        tmp_path,
        **{
            "scripts/user.py": "from scripts.mod import VALUE\n\nDOUBLED = VALUE * 2\n",
            "scripts/tests/test_user.py": (
                "from scripts.user import DOUBLED\n\n\ndef test_doubled() -> None:\n"
                "    assert DOUBLED == 2\n"
            ),
            "scripts/tests/test_old.py": (
                "from scripts.mod import VALUE\n\n\ndef test_old() -> None:\n"
                "    assert VALUE == 1\n"
            ),
        },
    )
    _git(root, "mv", "scripts/mod.py", "scripts/mod2.py")
    _write(root, "scripts/user.py", "from scripts.mod2 import VALUE\n\nDOUBLED = VALUE * 2\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "rename mod -> mod2; test_mod and test_old still name mod")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback == "", found.fallback
    assert found.tests == (
        "scripts/tests/test_mod.py",
        "scripts/tests/test_old.py",
        "scripts/tests/test_user.py",
    ), found.tests
    assert "rename (1 moved path(s))" in found.rule, found.rule


def test_a_rename_does_not_mask_a_true_deletion_with_no_namer(tmp_path: Path) -> None:
    """The rename mapping answers for itself only: a real removal with no namer still falls back."""
    root = _committed(tmp_path, **{"scripts/unused.py": "VALUE = 1\n"})
    _git(root, "mv", "scripts/mod.py", "scripts/mod2.py")
    _write(
        root,
        "scripts/tests/test_mod.py",
        "from scripts.mod2 import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
    )
    (root / "scripts" / "unused.py").unlink()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "rename mod, delete an unused module")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/unused.py" in found.fallback


def test_a_rename_importer_does_not_answer_for_a_true_deletion(tmp_path: Path) -> None:
    """A stale namer of the moved path is not a namer of a module that was actually removed."""
    root = _committed(
        tmp_path,
        **{
            "scripts/unused.py": "VALUE = 1\n",
            "scripts/tests/test_old.py": (
                "from scripts.mod import VALUE\n\n\ndef test_old() -> None:\n"
                "    assert VALUE == 1\n"
            ),
        },
    )
    _git(root, "mv", "scripts/mod.py", "scripts/mod2.py")
    _write(
        root,
        "scripts/tests/test_mod.py",
        "from scripts.mod2 import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
    )
    (root / "scripts" / "unused.py").unlink()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "rename mod, delete unused, leave test_old naming mod")
    base = _git(root, "rev-parse", "HEAD~1").strip()
    found = impact.select(root, base)
    assert found.fallback.startswith("deletion:"), found.fallback
    assert "scripts/unused.py" in found.fallback


# --- declared plugin load sites: the mapping exists, the undeclared fallback stays loud ---------

# The fixture layout a plugin tree needs: `plugins/` is a path root and a scan root, because the
# path-opened package's own `from .shorts import ...` is an edge the graph must see.
PLUGIN_LAYOUT = (
    '[visibility]\npath_roots = ["scripts/", "", "plugins/"]\nscan_roots = ["scripts", "plugins"]\n'
)
NO_EDGE = PLUGIN_LAYOUT
PLUGIN_EDGE = (
    PLUGIN_LAYOUT + '\n[[visibility.data_edges]]\nglob = "plugins/desks/**"\n'
    'tests = ["scripts/tests/test_mod.py"]\n'
    'why = "the plugin host opens the package by path; this test loads it through the host"\n'
)
PLUGIN_INIT = "plugins/desks/parlour/__init__.py"
PLUGIN_SUBMODULE = "plugins/desks/parlour/shorts.py"


def _commit_all(root: Path, message: str) -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)


def test_a_declared_plugin_load_site_selects_and_removing_the_edge_falls_back(
    tmp_path: Path,
) -> None:
    """The host opens __init__.py by path; a declared row selects, and removing it falls back."""
    root = _committed(tmp_path)
    _write(root, "harness/harness.toml", PLUGIN_EDGE)
    _write(root, PLUGIN_INIT, "VALUE = 1\n")
    _write(root, "plugins/desks/plugin.toml", 'id = "parlour"\n')
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule.startswith("declared"), found.rule
    assert verify_changed.route(found) == verify_changed.SELECTED
    assert verify_changed.print_plan(found) == 0

    _write(root, "harness/harness.toml", NO_EDGE)
    back = impact.select(root, "HEAD")
    assert back.fallback.startswith("load site:"), back.fallback
    assert PLUGIN_INIT in back.fallback
    assert verify_changed.route(back) == verify_changed.WHOLE_SUITE
    assert verify_changed.print_plan(back) == 1


def test_a_declared_plugin_submodule_selects_its_owning_tests(tmp_path: Path) -> None:
    """A plugin submodule is reached only through its path-opened package; the row names it too."""
    root = _committed(tmp_path)
    _write(root, "harness/harness.toml", PLUGIN_EDGE)
    _write(root, PLUGIN_INIT, "from .shorts import VALUE\n")
    _write(root, PLUGIN_SUBMODULE, "VALUE = 1\n")
    _commit_all(root, "plugin package")

    _write(root, PLUGIN_SUBMODULE, "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.changed == (PLUGIN_SUBMODULE,), found.changed
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule.startswith("declared"), found.rule

    _write(root, "harness/harness.toml", NO_EDGE)
    bare = impact.select(root, "HEAD")
    assert bare.fallback == "", bare.fallback
    assert bare.tests == (), bare.tests
    assert verify_changed.route(bare) == verify_changed.WHOLE_SUITE


def test_the_plugin_loader_is_attributed_by_imports_not_a_load_site_fallback(
    tmp_path: Path,
) -> None:
    """`host.py` is imported: naming it "opened by path" hid its real import edge behind a suite."""
    root = _committed(tmp_path)
    host = "backend/app/plugins/host.py"
    test = "scripts/tests/test_host.py"
    _write(
        root,
        "harness/harness.toml",
        '[visibility]\npath_roots = ["scripts/", "", "backend/"]\n'
        'scan_roots = ["scripts", "backend"]\n',
    )
    _write(root, host, "def load(path):\n    return path\n")
    _write(
        root,
        test,
        "from app.plugins.host import load\n\n\ndef test_load():\n    assert load(1) == 1\n",
    )
    _write(root, PLUGIN_INIT, "VALUE = 1\n")
    _commit_all(root, "loader and plugin")

    _write(root, host, "def load(path):\n    return path  # touched\n")
    found = impact.select(root, "HEAD")
    assert found.changed == (host,), found.changed
    assert found.fallback == "", found.fallback
    assert found.tests == (test,), found.tests
    assert found.rule == "imports", found.rule
    assert host not in impact.load_site_files(root)
    assert PLUGIN_INIT in impact.load_site_files(root)


# --- a data file a test opens by path: declared, because no import names it ------------------

EDGE = (
    '[visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'
    '\n[[visibility.data_edges]]\nglob = "evidence/projection/census.json"\n'
    'tests = ["scripts/tests/test_mod.py"]\n'
    'why = "written by a script and opened by path in the test; no import statement names it"\n'
)


def test_a_declared_data_file_change_selects_the_test_that_opens_it(tmp_path: Path) -> None:
    """`changed()` reads `.py` only, so a JSON edit is invisible to the import graph.

    `evidence/projection/census.json` is opened by path in `test_projection_census.py`: a branch
    that re-derived it selected nothing for it and left the guard's red outside the composed gate
    (reviews/surface-ratchet.json, reviews/p7-night-dispatch.json). The edge is declared in
    `[visibility] data_edges` -- one row per data file -- and selected as its own rung.
    """
    root = _committed(
        tmp_path,
        **{
            "evidence__projection__census.json": '{"counts": {}}\n',
            "harness__harness.toml": EDGE,
        },
    )
    _write(root, "evidence/projection/census.json", '{"counts": {"universe": 2}}\n')
    found = impact.select(root, "HEAD")
    assert found.changed == (), found.changed
    assert found.data == ("evidence/projection/census.json",), found.data
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule


def test_a_data_file_with_no_declared_edge_selects_nothing_and_is_not_a_pass(
    tmp_path: Path,
) -> None:
    """The counterexample: an undeclared data file adds no edge, and the gate must not invent one.

    A wrong match is worse than no match -- selecting another project's test would make a scoped
    green say nothing about the file that moved -- so only a declared row places a data change,
    and `route()` still reads it as doc-only (the suite is not run for it). The edge for
    `census.json` is declared here and it is *another* file that moved, so the glob is the thing
    under test and not an empty table.
    """
    root = _committed(
        tmp_path,
        **{
            "data__unclaimed.json": "{}\n",
            "evidence__projection__census.json": '{"counts": {}}\n',
            "harness__harness.toml": EDGE,
        },
    )
    _write(root, "data/unclaimed.json", '{"x": 1}\n')
    found = impact.select(root, "HEAD")
    assert found.changed == (), found.changed
    assert found.data == (), found.data
    assert found.tests == (), found.tests
    assert found.fallback == "", found.fallback


def test_this_checkout_declares_the_vulture_whitelist_data_edge() -> None:
    """The live row, pinned here beside the selector that reads it: deleting it is a red test.

    A dropped row does not error -- it quietly returns the branch to "nothing was measured" for
    a path-opened file, which is the whole defect. The declared test file must also exist, or the
    rung selects a path pytest cannot run.
    """
    row = next(
        (
            edge
            for edge in impact.data_edges(impact.ROOT)
            if Path("backend/vulture_whitelist.py").full_match(edge.glob)
        ),
        None,
    )
    assert row is not None, "no [visibility] data edge claims backend/vulture_whitelist.py"
    assert "scripts/tests/test_vulture_ratchet.py" in row.tests, row.tests
    assert row.why.strip(), "a declared edge says why it is declared, not inferred"
    for test in row.tests:
        assert (impact.ROOT / test).is_file(), f"declared data-edge test {test} is not a file here"
