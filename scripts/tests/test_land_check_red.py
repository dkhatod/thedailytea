"""`land_check`'s red-run output: a failed step names the tests it failed on.

Split from `test_land_check.py` when the legacy-composer cutover's budget sweep found the file
over its 700-line ceiling.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def test_a_red_step_prints_the_failing_nodeids_the_one_line_summary_hid(
    tmp_path: Path,
) -> None:
    """CI showed `exit 1` and one line; pytest's `FAILED ...` summary was captured and lost."""

    def red(argv, *, cwd=None, timeout=None):
        return Ran(
            1,
            "F\n\nFAILED scripts/tests/test_view.py::test_x - AssertionError: 412 == 413\n"
            "FAILED scripts/tests/test_view.py::test_y - boom\n1 failed, 2 passed in 1.0s\n",
            "",
            tuple(str(a) for a in argv),
        )

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert "red: scripts/tests/test_view.py::test_x" in detail, detail
    assert "red: scripts/tests/test_view.py::test_y" in detail, detail

    def green(argv, *, cwd=None, timeout=None):
        return Ran(0, "ok\n", "", tuple(str(a) for a in argv))

    _, green_detail = land_check._step("owner-tests", ("py", "x"), tmp_path, green)
    assert "red:" not in green_detail, green_detail


def test_a_red_suite_prints_its_failing_nodeids_from_the_output_or_the_junit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The land-suite red named no test: a failed run must show which ones in the CI log."""
    root = _repo(tmp_path / "out")

    def red_out(argv, *, cwd=None, env=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(
            1,
            "FAILED scripts/tests/test_view.py::test_x - 412 == 413\n1 failed in 1.0s\n",
            "",
            tuple(str(a) for a in argv),
        )

    assert land_check.run_suite(root=root, run=red_out, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts/tests/test_view.py::test_x" in said, said

    junit_root = _repo(tmp_path / "junit")

    def red_junit(argv, *, cwd=None, env=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        target = junit_root / land_check.JUNIT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            '<testsuites><testsuite tests="1" failures="1">'
            '<testcase classname="scripts.tests.test_escapes" name="test_y" time="0.1">'
            '<failure message="boom">trace</failure></testcase></testsuite></testsuites>\n',
            encoding="utf-8",
        )
        return Ran(1, "1 failed\n", "", tuple(str(a) for a in argv))

    assert land_check.run_suite(root=junit_root, run=red_junit, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts.tests.test_escapes::test_y" in said, said
