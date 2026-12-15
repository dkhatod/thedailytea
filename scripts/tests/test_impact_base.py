"""`make impact-base`: the branch's change -> its reverse closure -> the tests, or *why not*.

The two halves of this file are the two halves of the target. The first is the selection: a real
`git init` repo, real files, real commits, because the question is about a checkout and a dict
would answer a different one. The second is the fallback, and it is the half that decides whether a
scoped gate can be trusted at all: every case the import graph cannot attribute must hand the whole
suite back and say so. A scoped gate that silently ran fewer tests than the risk is worse than the
slow one it replaces.

The attribution ladder is `scripts/impact.py`'s `select()`: imports, then pytest (a `conftest.py`,
a changed test file, a helper nothing names in a test directory), then a deletion's importers. What
is left is the fallback: a declared load site, a file nothing imports, and a tree that declares no
`[visibility]` layout.
"""

from __future__ import annotations

from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]  # after the sys.path insert
from scripts import impact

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
