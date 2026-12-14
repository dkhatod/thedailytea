"""Which tool answered the search, and whether its zero was a measurement.

`harness/core/selftest.py` used to shell out to a hard-coded `rg`, so the instrumentation gate died
with `FileNotFoundError` on a PATH without ripgrep — three tree reds were then misattributed to
product failures, because the gate that was supposed to vouch for them could not run. The other
half is the one §28 names: a search tool can print **no match** for a tree it never read, and
`--no-messages` is exactly how that error became a zero.

| rule | the accident it prevents |
| ---- | ------------------------ |
| chain | a hard-coded `rg`: absent binary, dead gate, nothing measured |
| untracked | `git grep` silently narrower than the worktree a lane just wrote to |
| outside | `git grep` answering for a path git cannot see, instead of falling through |
| false-zero | a tree the tool could not read reporting `0` hits |
| bound | a walk that stopped early reporting `0` for the part it skipped |
| refuse | no tool at all → `Unreadable`, never `0` and never a traceback |
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from harness.core import search  # pyrefly: ignore[missing-import]

NEEDLE = "THE_NEEDLE_UNDER_TEST"


def _no_binaries(monkeypatch: pytest.MonkeyPatch) -> None:
    """A PATH with neither `rg` nor `git`, as far as the resolver can tell."""
    monkeypatch.setattr(search.shutil, "which", lambda _name: None)


def _git(*argv: str, cwd: Path) -> None:
    subprocess.run(["git", *argv], cwd=str(cwd), check=True, capture_output=True, text=True)


def _repo(path: Path, tracked: str = "", untracked: str = "") -> Path:
    """A work tree with one tracked file, and optionally a file written after the commit."""
    path.mkdir(parents=True, exist_ok=True)
    _git("init", "-q", cwd=path)
    (path / "Makefile").write_text(tracked, encoding="utf-8")
    _git("add", "Makefile", cwd=path)
    _git(
        "-c",
        "user.email=lane@example.invalid",
        "-c",
        "user.name=lane",
        "commit",
        "-qm",
        "a tree",
        cwd=path,
    )
    if untracked:
        (path / "harness").mkdir(exist_ok=True)
        (path / "harness" / "harness.toml").write_text(untracked, encoding="utf-8")
    return path


# --- the chain: what runs where ---------------------------------------------------------------


def test_rg_is_chosen_only_where_the_search_runs() -> None:
    """`command -v rg` is asked in this process, not in the shell that typed the command (§28)."""
    assert search.preferred(lambda name: "/x/rg" if name == "rg" else None) == "rg"


def test_without_rg_the_chain_names_git_grep(monkeypatch: pytest.MonkeyPatch) -> None:
    real = search.shutil.which

    def which(name: str) -> str | None:
        return None if name == "rg" else real(name)

    monkeypatch.setattr(search.shutil, "which", which)
    assert search.preferred() == "git grep"


def test_with_neither_binary_the_walk_is_named_and_the_banner_says_why() -> None:
    monkeypatch = pytest.MonkeyPatch()
    _no_binaries(monkeypatch)
    try:
        tool = search.preferred()
        assert tool == "python"
        assert search.banner(tool) == "search: python (rg absent)"
    finally:
        monkeypatch.undo()


def test_the_banner_for_a_real_tool_names_it_plainly() -> None:
    assert search.banner("rg") == "search: rg"
    assert search.banner("git grep") == "search: git grep"


# --- branch 1: rg ------------------------------------------------------------------------------


@pytest.mark.skipif(not search.shutil.which("rg"), reason="no ripgrep on this machine")
def test_rg_finds_the_token_and_a_zero_from_it_is_measured(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(f"{NEEDLE}:\n", encoding="utf-8")
    found = search.locate(NEEDLE, [tmp_path / "Makefile"], root=tmp_path, tool="rg")
    assert found.tool == "rg" and found.path == tmp_path / "Makefile" and found.measured
    zero = search.locate("NOWHERE", [tmp_path / "Makefile"], root=tmp_path, tool="rg")
    assert zero.path is None and zero.measured


# --- branch 2: git grep ------------------------------------------------------------------------


def test_git_grep_finds_a_tracked_file(tmp_path: Path) -> None:
    root = _repo(tmp_path / "wt", tracked=f"{NEEDLE}:\n")
    answer = search._git_grep(NEEDLE, [root / "Makefile"], root)
    assert answer is not None and answer.path == root / "Makefile" and answer.measured


def test_git_grep_searches_a_file_this_lane_just_wrote(tmp_path: Path) -> None:
    """A lane's new file is untracked for a while: `--untracked` is why its own token is found."""
    root = _repo(tmp_path / "wt", tracked="other:\n", untracked=f"[gate]\ntoken = '{NEEDLE}'\n")
    answer = search._git_grep(NEEDLE, [root / "harness" / "harness.toml"], root)
    assert answer is not None and answer.path == root / "harness" / "harness.toml", answer


def test_git_grep_declines_a_path_git_cannot_see(tmp_path: Path) -> None:
    root = _repo(tmp_path / "wt", tracked="x:\n")
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "Makefile").write_text(f"{NEEDLE}:\n", encoding="utf-8")
    assert search._git_grep(NEEDLE, [outside / "Makefile"], root) is None


def test_git_grep_declines_outside_a_work_tree(tmp_path: Path) -> None:
    probe = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
    )
    if probe.returncode == 0 and probe.stdout.strip() == "true":
        pytest.skip("this tmp_path is inside a work tree")
    (tmp_path / "Makefile").write_text(f"{NEEDLE}:\n", encoding="utf-8")
    assert search._git_grep(NEEDLE, [tmp_path / "Makefile"], tmp_path) is None


# --- branch 3: the bounded walk ----------------------------------------------------------------


def test_the_walk_finds_what_no_binary_could(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _no_binaries(monkeypatch)
    (tmp_path / "Makefile").write_text(f"{NEEDLE}:\n", encoding="utf-8")
    answer = search.locate(NEEDLE, [tmp_path / "Makefile"], root=tmp_path)
    assert answer.tool == "python" and answer.path == tmp_path / "Makefile" and answer.measured


def test_a_walk_that_found_nothing_is_a_measured_zero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _no_binaries(monkeypatch)
    (tmp_path / "Makefile").write_text("other:\n", encoding="utf-8")
    answer = search.locate(NEEDLE, [tmp_path / "Makefile"], root=tmp_path)
    assert answer.path is None and answer.measured and answer.tool == "python"


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a chmod 000 file anyway")
def test_a_file_the_walk_cannot_read_makes_the_zero_unmeasured(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The false zero: a tree half-read is not a tree with no hits."""
    _no_binaries(monkeypatch)
    secret = tmp_path / "secret.txt"
    secret.write_text(f"{NEEDLE}\n", encoding="utf-8")
    secret.chmod(0o000)
    try:
        with pytest.raises(search.Unreadable) as excinfo:
            search.locate(NEEDLE, [tmp_path], root=tmp_path)
        assert "secret.txt" in excinfo.value.detail
    finally:
        secret.chmod(0o600)


def test_a_walk_that_hits_its_bound_refuses_instead_of_reporting_zero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _no_binaries(monkeypatch)
    monkeypatch.setattr(search, "MAX_FILES", 1)
    for name in ("a.txt", "b.txt", "c.txt"):
        (tmp_path / name).write_text("other\n", encoding="utf-8")
    with pytest.raises(search.Unreadable) as excinfo:
        search.locate(NEEDLE, [tmp_path], root=tmp_path)
    assert str(excinfo.value) == search.NO_TOOL
    assert "bound" in excinfo.value.detail


def test_absent_search_paths_are_a_measured_zero(tmp_path: Path) -> None:
    """Nothing to look in is a complete look: an empty search set is not an unreadable one."""
    answer = search.locate(NEEDLE, [tmp_path / "missing"], root=tmp_path)
    assert answer.path is None and answer.measured


def test_the_chain_is_tried_in_the_order_that_lies_least() -> None:
    assert [branch.__name__ for branch in search.CHAIN] == ["_rg", "_git_grep", "_python"]
