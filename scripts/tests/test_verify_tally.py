"""The tally's own instrument: a hanging file costs its line, and a run keeps its artefacts apart.

Measured 1 Dec 2026: one cold real-day file ran twenty minutes past the point where the tally's
parent was killed, left no JUnit, and made the TOTAL wrong by omission. These are the two rules
that came out of it: a timeout that says `KILLED` and kills the whole process group, and a
directory per run so a total can be read back without guessing which files are this run's.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # noqa: E402  # pyrefly: ignore[missing-import]


def test_a_child_that_overruns_is_killed_with_its_whole_group() -> None:
    """`uv run` is a wrapper: killing it alone leaves pytest working on."""
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5
    )
    assert killed is True
    assert code != 0


def test_a_child_that_finishes_is_not_called_killed() -> None:
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "raise SystemExit(0)"], timeout=30
    )
    assert (code, killed) == (0, False)


def test_a_failed_child_is_reported_as_failed_not_killed() -> None:
    code, killed = verify_tally.run_command(
        [sys.executable, "-c", "raise SystemExit(3)"], timeout=30
    )
    assert (code, killed) == (3, False)


def test_the_grandchild_does_not_survive_the_timeout(tmp_path: Path) -> None:
    """The trap itself: a wrapped child that outlives its parent."""
    marker = str(tmp_path / "grandchild.pid")
    Path(marker).unlink(missing_ok=True)
    program = (
        "import subprocess, sys, time;"
        f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']);"
        f"open({marker!r}, 'w').write(str(child.pid));"
        "time.sleep(30)"
    )
    _, killed = verify_tally.run_command([sys.executable, "-c", program], timeout=1.5)
    assert killed is True
    pid = int(Path(marker).read_text())
    alive = True
    for _ in range(40):
        try:
            alive = (
                Path(f"/proc/{pid}").exists() if sys.platform.startswith("linux") else _alive(pid)
            )
        except OSError:
            alive = False
        if not alive:
            break
        import time as _time

        _time.sleep(0.1)
    Path(marker).unlink(missing_ok=True)
    assert not alive, "the grandchild outlived the kill; the group was not signalled"


def _alive(pid: int) -> bool:
    import os

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_a_cause_line_reads_back_as_its_test_name(tmp_path: Path) -> None:
    """The diff compares names, so `causes.txt` must give one back without its message."""
    report = tmp_path / "causes.txt"
    report.write_text(
        "backend/tests/test_a.py  test_one: assert 1 == 2  | premise: One is two.\n"
        "backend/tests/test_b.py  test_two[param]: KeyError: 'numeral'\n"
        "backend/tests/test_c.py  KILLED after 300s\n",
        encoding="utf-8",
    )
    names = verify_tally.names_from_causes(report)
    assert names == {"test_a\0test_one", "test_b\0test_two[param]"}


def test_the_diff_marks_a_name_new_when_the_baseline_lacked_it(tmp_path: Path) -> None:
    """A count says the suite moved; a name says which test moved and who owns it."""
    baseline = tmp_path / "20260101T000000"
    baseline.mkdir()
    (baseline / "causes.txt").write_text(
        "backend/tests/test_a.py  test_inherited: boom  | premise: An old break.\n",
        encoding="utf-8",
    )
    here = tmp_path / "20260102T000000"
    here.mkdir()
    (here / "causes.txt").write_text(
        "backend/tests/test_a.py  test_inherited: boom  | premise: An old break.\n"
        "backend/tests/test_a.py  test_mine: new break  | premise: My premise.\n",
        encoding="utf-8",
    )
    before = verify_tally.names_from_causes(baseline / "causes.txt")
    after = verify_tally.names_from_causes(here / "causes.txt")
    assert sorted(after - before) == ["test_a\0test_mine"]
    assert sorted(before - after) == []
    assert sorted(after & before) == ["test_a\0test_inherited"]


def test_a_partial_run_does_not_call_the_rest_of_the_baseline_fixed() -> None:
    """`--changed` measured a few files: everything else is unmeasured, not cleared."""
    before = {"test_a\0test_one", "test_b\0test_two"}
    after = {"test_a\0test_one"}
    scope = {"test_a"}
    scoped_before = {name for name in before if name.split("\0", 1)[0] in scope}
    scoped_after = {name for name in after if name.split("\0", 1)[0] in scope}
    assert sorted(scoped_before - scoped_after) == []
    assert sorted(scoped_after - scoped_before) == []
    assert sorted(scoped_before & scoped_after) == ["test_a\0test_one"]


def test_a_changed_test_names_the_test_files_that_reach_it() -> None:
    """The mapping reads the tests: a module is named by its dotted path or its file."""
    files = [
        "backend/tests/test_curated_contracts.py",
        "backend/tests/test_curated_width_tables.py",
    ]
    chosen = verify_tally.tests_for(["backend/tests/curated_minimal_style.py"], files)
    assert chosen == ["backend/tests/test_curated_contracts.py"]
    chosen = verify_tally.tests_for(["backend/tests/test_curated_width_tables.py"], files)
    assert chosen == [files[1]], "a changed test names itself"
    assert verify_tally.tests_for(["backend/app/curated/editor/order.py"], files) == []


def test_a_slow_run_is_marked_as_the_whole_suite(tmp_path: Path) -> None:
    """A run that drops a mark measures less; the diff must not read it as more.

    Measured 1 Dec 2026: a 21-red baseline that never ran `-m slow` hid four reds, so a
    baseline now says which halves of the suite it measured, and a diff between two
    modes warns instead of calling an unrun red fixed.
    """
    assert verify_tally.mode(tmp_path / "20260101T000000") == "fast", "a run from before the mark"
    one = tmp_path / "20260102T000000"
    one.mkdir()
    (one / "mode").write_text("all\n", encoding="utf-8")
    assert verify_tally.mode(one) == "all"
    assert "not slow" in verify_tally.PYTEST_FLAGS
    assert "not slow" not in verify_tally.PYTEST_FLAGS_ALL, "--slow drops the deselection only"


def test_the_per_test_alarm_is_the_machine_not_the_code() -> None:
    """`conftest.py` raises the one TimeoutError a busy machine invents, and says so.

    Measured 1 Dec 2026 (gate 23): three lanes rendering on one machine turned
    `test_curated_variety`'s fixture into `TimeoutError … timed out after 300s`, which the
    tally reported as a product red. No commit fixes a machine that was rendering.
    """
    alarm = (
        'test_a_page: failed on setup with "TimeoutError: backend/tests/test_curated_variety.py'
        '::test_the_fixture_editions_are_the_shape_they_are_today timed out after 300s"'
    )
    assert verify_tally.under_load(alarm) is True
    assert verify_tally.under_load("test_a_row: TimeoutError: httpx.ReadTimeout") is False
    assert verify_tally.under_load("test_a_row: assert 1 == 2") is False


def test_a_timed_out_test_is_reported_in_its_own_column(tmp_path: Path) -> None:
    """One failed test and one timed out: the column says 1 fail, 1 timeout.under_load."""
    report = tmp_path / "001-test_a.xml"
    report.write_text(
        '<testsuites><testsuite name="pytest">'
        '<testcase name="test_real" time="0.1">'
        '<failure message="assert 1 == 2">assert 1 == 2</failure></testcase>'
        '<testcase name="test_busy" time="300">'
        "<error message='failed on setup with \"TimeoutError: backend/tests/test_a.py"
        "::test_busy timed out after 300s\"'>boom</error></testcase>"
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    passed, failed, _seconds, causes, timeouts = verify_tally.tally(report)
    assert (passed, failed) == (0.0, 1.0), "the alarm is not a failed test"
    assert [one.split(":", 1)[0] for one in causes] == ["test_real"]
    assert [one.split(":", 1)[0] for one in timeouts] == ["test_busy"]


def test_owners_of_names_each_modules_own_tests_and_tests_for_is_their_union(
    tmp_path: Path,
) -> None:
    """One partition, two answers: `owners_of` names the owner per module, `tests_for` unions it.

    The gate needs the *per module* answer (which module has no executed test), and the tally's
    `--changed` selection needs the union. If the two ever disagree, a change can be "covered"
    by a file the selection never picked, so the union is asserted to be exactly the parts.
    """
    (tmp_path / "tests").mkdir()
    (tmp_path / "app").mkdir()
    (tmp_path / "tests" / "test_orders.py").write_text(
        "from app.orders import place\n", encoding="utf-8"
    )
    (tmp_path / "tests" / "test_both.py").write_text(
        "import app.orders\nimport app.cart\n", encoding="utf-8"
    )
    files = ["tests/test_orders.py", "tests/test_both.py", "tests/test_cart.py"]
    (tmp_path / "tests" / "test_cart.py").write_text("app/cart.py\n", encoding="utf-8")

    owners = verify_tally.owners_of(["app/orders.py", "app/cart.py"], files, root=tmp_path)

    assert list(owners) == ["app/orders.py", "app/cart.py"], "each module is its own row"
    assert owners["app/orders.py"] == ("tests/test_both.py", "tests/test_orders.py")
    assert owners["app/cart.py"] == ("tests/test_both.py", "tests/test_cart.py")
    union = verify_tally.tests_for(["app/orders.py", "app/cart.py"], files, root=tmp_path)
    assert union == sorted({one for found in owners.values() for one in found}), (
        "tests_for must be the union of owners_of, never a second partition"
    )


def test_a_module_with_no_owner_test_has_an_empty_row_not_no_row(tmp_path: Path) -> None:
    """`{}` and `{'m': ()}` are different claims: "asked" vs "no test names it at all"."""
    (tmp_path / "test_one.py").write_text("nothing to see\n", encoding="utf-8")

    owners = verify_tally.owners_of(["app/lonely.py"], ["test_one.py"], root=tmp_path)

    assert owners == {"app/lonely.py": ()}


def test_the_trees_are_the_ones_the_makefile_runs() -> None:
    """The manifest and `make verify-fast` must name the same directories, or coverage lies.

    Measured 14 Dec: `scripts/tests` (35 files) was in the Makefile's pytest line and missing
    from `TREES`, so every `scripts/` module read as "no test names it" in the evidence gate and
    `scripts/tests` sat in no coverage count. One list is the owner; the other is checked.
    """
    import re

    makefile = (SCRIPTS.parent / "Makefile").read_text(encoding="utf-8")
    exported = dict(re.findall(r"^export (\w+_TESTS) := (\S+)$", makefile, re.MULTILINE))
    line = next(
        one
        for one in makefile.splitlines()
        if one.startswith("\tuv run pytest") and "$(REEL_TESTS)" in one
    )
    for name, path in exported.items():
        line = line.replace(f"$({name})", path)
    named = set(re.findall(r"(?:backend|harness|scripts)/[\w/]*tests", line))

    assert named == set(verify_tally.TREES), (
        "verify_tally.TREES and the Makefile's pytest line disagree:"
        f" {sorted(named)} against {sorted(verify_tally.TREES)}"
    )


def test_a_bare_stem_is_not_a_module_name(tmp_path: Path) -> None:
    """`scripts/who.py` reduced to `who` matched 331 of 662 test files: a bare word owns nothing.

    Measured 14 Dec in the evidence gate: every test that said "who owns this" counted as an
    owner test of `scripts/who.py`, so one unrelated run would have read as evidence for it.
    """
    (tmp_path / "test_who_owns.py").write_text("who owns this fact?\n", encoding="utf-8")
    (tmp_path / "test_names_it.py").write_text("backend/app/services/who.py\n", encoding="utf-8")

    owners = verify_tally.owners_of(
        ["backend/app/services/who.py"], ["test_who_owns.py", "test_names_it.py"], root=tmp_path
    )

    assert owners["backend/app/services/who.py"] == ("test_names_it.py",), (
        "only a file that names the module (its dotted or slash path) owns it"
    )


def test_the_selection_reads_each_test_file_once_however_many_modules_changed(
    tmp_path: Path, monkeypatch
) -> None:
    """Five changed modules and three test files cost three reads, not fifteen.

    Measured 14 Dec 2026 on a PR-sized diff: `--changed` spent 17.7 s before the first test
    started, because `tests_for` asked `owners_of` once per changed module and every call reads
    every test file — 514 modules x 686 files. The union is identical either way, so the fix is
    one pass over the files (`owners_of` already answers for many modules), and this is the
    measurement that says so: a second pass is invisible in the answer and visible only here.
    """
    reads: list[str] = []
    original = Path.read_text

    def counted(self: Path, *args, **kwargs):
        reads.append(self.name)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counted)
    (tmp_path / "tests").mkdir()
    for name in ("test_a", "test_b", "test_c"):
        (tmp_path / "tests" / f"{name}.py").write_text("app/one.py\n", encoding="utf-8")
    files = [f"tests/test_{one}.py" for one in ("a", "b", "c")]
    modules = ["app/one.py", "app/two.py", "app/three.py", "app/four.py", "app/five.py"]

    chosen = verify_tally.tests_for(modules, files, root=tmp_path)

    assert chosen == files, "every file names app/one.py, so the union is all three"
    assert len(reads) == len(files), (
        f"{len(reads)} read(s) for {len(files)} file(s) and {len(modules)} module(s): the join is"
        " one pass over the test files, never one pass per changed module"
    )


def _repo(tmp_path: Path) -> Path:
    """A git repository with one commit: `git diff` needs a HEAD to answer against."""
    git = shutil.which("git") or "git"
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "a.py").write_text("one\n", encoding="utf-8")
    (repo / "view.svelte").write_text("one\n", encoding="utf-8")
    for command in (
        ("init", "-q"),
        ("config", "user.email", "lane@example.invalid"),
        ("config", "user.name", "lane"),
        ("add", "."),
        ("commit", "-qm", "first"),
    ):
        done = proc_run((git, *command), cwd=repo)
        assert done.code == 0, done.output
    return repo


def test_the_changed_set_is_read_from_the_tree_it_is_given(tmp_path: Path) -> None:
    """`root=` is what lets a detached tree be measured: the shared checkout's diff is not it.

    A commit proved in a tree at its own sha must not have the diff of the lane that happens to
    share the checkout. Before this argument existed, `changed_paths` always ran git in
    `verify_tally.ROOT`, so a selection computed for a `/tmp` worktree was the caller's own
    uncommitted work — the pollution `make verify-commit` exists to remove.
    """
    repo = _repo(tmp_path)
    (repo / "a.py").write_text("two\n", encoding="utf-8")
    (repo / "view.svelte").write_text("two\n", encoding="utf-8")

    assert verify_tally.changed_paths("HEAD", root=repo) == ["a.py"]
    assert verify_tally.changed_paths("HEAD", root=repo, suffixes=(".svelte", ".ts")) == [
        "view.svelte"
    ], "a frontend row asks the same git question with a different suffix"


def test_the_test_file_list_can_be_read_from_another_tree(tmp_path: Path) -> None:
    """`test_files(root=)` reports the tree's own files, so an old sha selects files it has."""
    for tree in ("backend/tests", "scripts/tests"):
        (tmp_path / tree).mkdir(parents=True)
        (tmp_path / tree / "test_one.py").write_text("", encoding="utf-8")

    assert verify_tally.test_files(root=tmp_path) == [
        "backend/tests/test_one.py",
        "scripts/tests/test_one.py",
    ], "same trees, same order, now relative to the root it was given"
    assert verify_tally.test_files(root=tmp_path / "missing") == [], (
        "a tree with no tests answers an empty list, never the caller's own files"
    )
