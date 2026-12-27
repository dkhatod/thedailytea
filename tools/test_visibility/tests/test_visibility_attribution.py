"""The three ways a change is attributable without an `import` statement, and the cap's cost.

`scripts/impact.py` prints a selection and says "cannot attribute this change" when the static
import graph is blind. Three blind spots turned that into a false sentence on real commits:

* **R1 — loaded by pytest.** A `conftest.py` is imported by pytest itself for every test under it,
  and a test helper is imported by its *sibling* (`sys.path.insert(0, str(HERE)); from helper
  import x`), which no declared `path_root` has to contain. Both are consumers, so both are a
  selection, never the fallback -- and a changed test file is the sharpest case of all: pytest
  loads that very file.
* **R2 — a deletion.** The target is gone, so nothing resolves *to* it; the import statements that
  named it are still there, and they name the files whose tests must run.
* **R3 — the depth cap.** The cap drops files silently unless its count is in the verdict
  line: a reader must not be able to mistake a bound for a proof.

Every repo here is a real `git init` checkout, because the question is about a checkout.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# `harness/tests` is on no declared sys.path root: the inserts above are this module's subject, and
# pyrefly cannot follow them (the same ignores `test_visibility_load_sites.py` needs).
from impact_fixture import (  # noqa: E402  # pyrefly: ignore[missing-import]
    _commit,
    _impact_module,
    _repo,
    _write,
)

from tools.test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    proc,
    selector_closure,
)

TOML = (
    '[tool.tdt.visibility]\npath_roots = ["backend/", "harness/", ""]\n'
    'scan_roots = ["backend", "harness"]\n\n[tool.tdt.seam_checks]\n'
)
CONFTEST = "harness/tests/conftest.py"
TEST_A = "harness/tests/test_alpha.py"
TEST_B = "harness/tests/test_beta.py"
HELPER = "harness/tests/loadable_helper.py"
SIBLING_IMPORT = (
    "import sys\n"
    "from pathlib import Path\n\n"
    "HERE = Path(__file__).resolve().parent\n"
    "sys.path.insert(0, str(HERE))\n"
    "from loadable_helper import VALUE  # noqa: E402\n\n\n"
    "def test_alpha():\n    assert VALUE == 1\n"
)
PLAIN_TEST = "def test_x():\n    assert True\n"


def _git(root: Path, *args: str) -> str:
    """A git command in the fixture repo, through the tracked runner, not a raw spawn."""
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.text_out or ""


def _checkout(root: Path, **files: str) -> Path:
    """`root` as a git repo whose base commit holds `files` (keys use `__` for `/`)."""
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "impact@test.invalid")
    _git(root, "config", "user.name", "Impact Test")
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _commit(root, "base")
    return root


def _repo_with_tests(tmp_path: Path, **files: str) -> Path:
    """A checkout that declares its layout, whose `harness/tests` holds two tests."""
    return _checkout(
        tmp_path / "repo",
        **{
            "pyproject.toml": TOML,
            TEST_A: PLAIN_TEST,
            TEST_B: PLAIN_TEST,
            **files,
        },
    )


def _select(root: Path) -> Any:
    return _impact_module().select(root, "HEAD")


def test_a_conftest_selects_every_test_under_it(tmp_path: Path) -> None:
    """pytest loads the `conftest.py` for every test under it: that is a set, not a blind spot."""
    root = _repo_with_tests(tmp_path, **{CONFTEST: "import pytest  # noqa: F401\n"})
    _write(root, CONFTEST, "import pytest  # noqa: F401\n\nCOLLECT = 1\n")
    found = _select(root)
    assert found.fallback == "", found.fallback
    assert found.tests == (TEST_A, TEST_B), found.tests
    assert found.rule.startswith("pytest"), found.rule


def test_a_helper_a_test_loads_from_its_own_directory_names_that_test(tmp_path: Path) -> None:
    """The real defect: no declared root holds the helper, yet a sibling imports it.

    `harness/tests/impact_fixture.py` is this shape -- `from impact_fixture import ...` after a
    `sys.path.insert` of the test's own directory -- and `make impact` called it unreachable while
    a change there reddened eight tests.
    """
    root = _repo_with_tests(tmp_path, **{HELPER: "VALUE = 1\n", TEST_A: SIBLING_IMPORT})
    _write(root, HELPER, "VALUE = 2\n")
    found = _select(root)
    assert found.fallback == "", found.fallback
    assert found.tests == (TEST_A,), found.tests


def test_the_impact_sentence_is_not_printed_for_a_test_loaded_helper(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The sentence is the defect: "nothing imports this" about a file a sibling test loads."""
    root = _repo_with_tests(tmp_path, **{HELPER: "VALUE = 1\n", TEST_A: SIBLING_IMPORT})
    module = _impact_module()
    assert module.main(["--root", str(root), HELPER]) == 0
    out = capsys.readouterr().out
    assert "nothing imports this" not in out, out
    assert f"fan-in 1: {TEST_A}" in out, out


def test_the_real_fixture_module_has_its_two_importers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """This checkout's own case on the real graph: two test modules import the fixture."""
    module = _impact_module()
    assert module.main(["tools/test_visibility/tests/impact_fixture.py"]) == 0
    out = capsys.readouterr().out
    assert "nothing imports this" not in out, out
    fan_in = next(line for line in out.splitlines() if line.startswith("fan-in "))
    assert "tools/test_visibility/tests/test_visibility_impact.py" in fan_in, fan_in
    assert "tools/test_visibility/tests/test_visibility_load_sites.py" in fan_in, fan_in


def test_a_changed_test_file_is_its_own_selection(tmp_path: Path) -> None:
    """pytest loads the changed file: a test-only commit is attributable, not a whole suite.

    Six of the thirty commits this lane measured change nothing but a test file, and every one of
    them fell back on the whole suite.
    """
    root = _repo_with_tests(tmp_path)
    _write(root, TEST_A, PLAIN_TEST + "\n\ndef test_y():\n    assert True\n")
    found = _select(root)
    assert found.fallback == "", found.fallback
    assert TEST_A in found.tests, found.tests
    assert found.rule.startswith("pytest"), found.rule


def test_a_helper_no_test_names_selects_the_directorys_tests(tmp_path: Path) -> None:
    """R1 in its widest form: a precise superset, said out loud, never a fallback."""
    root = _repo_with_tests(tmp_path, **{HELPER: "VALUE = 1\n"})
    _write(root, HELPER, "VALUE = 3\n")
    found = _select(root)
    assert found.fallback == "", found.fallback
    assert found.tests == (TEST_A, TEST_B), found.tests
    assert "directory" in found.rule, found.rule


def test_a_deletion_selects_the_tests_that_import_the_deleted_path(tmp_path: Path) -> None:
    """R2: `a.py -> b.py -> test_b.py`, delete `b.py` -> `test_b.py`, no fallback.

    The graph cannot follow an edge *to* a file that is gone; the statements that named it are
    still in the tree, and they name the files whose tests have to run.
    """
    root = _checkout(
        tmp_path / "repo",
        **{
            "pyproject.toml": TOML,
            "backend/app/chain/__init__.py": "",
            "backend/app/chain/a.py": "",
            "backend/app/chain/b.py": "VALUE = 1\n",
            "backend/tests/test_b.py": (
                "from app.chain.b import VALUE\n\n\ndef test_b():\n    assert VALUE == 1\n"
            ),
        },
    )
    (root / "backend/app/chain/b.py").unlink()
    found = _select(root)
    assert found.fallback == "", found.fallback
    assert found.tests == ("backend/tests/test_b.py",), found.tests
    assert found.rule.startswith("deletion"), found.rule


def test_a_deletion_only_branch_prints_its_selection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A pure deletion has no changed file: the receipt shows what went and what runs."""
    root = _checkout(
        tmp_path / "repo",
        **{
            "pyproject.toml": TOML,
            "backend/app/chain/__init__.py": "",
            "backend/app/chain/b.py": "VALUE = 1\n",
            "backend/tests/test_b.py": (
                "from app.chain.b import VALUE\n\n\ndef test_b():\n    assert VALUE == 1\n"
            ),
        },
    )
    (root / "backend/app/chain/b.py").unlink()
    module = _impact_module()
    assert module.main(["--root", str(root), "--base", "HEAD"]) == 0
    out = capsys.readouterr().out
    assert "removed 1: backend/app/chain/b.py" in out, out
    assert "tests 1 selected" in out, out
    assert "nothing was measured" not in out, out
    assert "run: make tests" in out, out


def test_the_depth_cap_cost_is_in_the_verdict_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """R3: the depth cap drops a file, so the verdict line carries the count that was dropped."""
    root, _base = _repo(tmp_path)
    # why: test -> d -> e2 -> e3 -> c is depth 4, one past the cap · E2 climb
    _write(root, "backend/app/comp/deep/e3.py", "from app.comp.deep.c import c_1\n")
    _write(root, "backend/app/comp/deep/e2.py", "from app.comp.deep.e3 import c_1\n")
    _write(root, "backend/app/comp/deep/d.py", "from app.comp.deep.e2 import c_1\n")
    _write(
        root,
        "backend/tests/test_pipeline_cap.py",
        "from app.comp.deep.d import c_1\n\n\ndef test_cap_chain():\n    assert c_1\n",
    )
    _commit(root, "chain in the base")
    _write(root, "backend/app/comp/deep/c.py", "changed = 1\n")
    module = _impact_module()
    assert module.main(["--root", str(root), "--base", "HEAD"]) == 0
    out = capsys.readouterr().out
    verdict = next(line for line in out.splitlines() if line.startswith("tests "))
    assert f"depth ≤ {selector_closure.MAX_TEST_DEPTH}" in verdict, verdict
    assert "dropped 1" in verdict, verdict
    selected = [line for line in out.splitlines() if line.startswith("  - ")]
    assert not any("test_pipeline_cap" in line for line in selected), selected
    assert "backend/tests/test_pipeline_cap.py" in out, "the dropped file must still be named"


def test_cap_cost_names_the_dropped_frontier_with_a_bounded_tail() -> None:
    """The receipt names dropped files, bounded at eight, and keeps the count exact."""
    from tools.test_visibility.selection import Selection

    cap = tuple(f"backend/app/deep/f{index}.py" for index in range(10))
    found = Selection(
        base="HEAD", changed=("x.py",), tests=(), universe=1, importers=0, cap_hit=cap
    )
    text = found.cap_cost()
    assert "dropped 10 file(s)" in text, text
    assert "backend/app/deep/f0.py" in text, text
    assert "…and 2 more" in text, text
    assert "f9.py" not in text, text


def test_a_tree_that_declares_no_layout_refuses_with_the_config_path(tmp_path: Path) -> None:
    root = _checkout(tmp_path / "repo", **{"harness/tests/test_alpha.py": PLAIN_TEST})
    _write(root, "harness/tests/test_alpha.py", PLAIN_TEST + "\nX = 1\n")
    from tools.test_visibility.config import ConfigError

    with pytest.raises(ConfigError, match=r"pyproject\.toml"):
        _select(root)
