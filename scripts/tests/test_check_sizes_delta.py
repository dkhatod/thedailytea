"""`check-sizes-delta` answers a lane's number as a table, and must never contradict the gate.

The reds here are the two cases the command exists for, and they point opposite ways: a file grown
one line past a budget it sat at is this lane's failure (exit 1), while a file already over its
budget at BASE and not grown is `debt, unchanged` (exit 0) - the distinction prose kept losing.

The last test is the one that keeps this from becoming a second opinion: the reader and
`check_sizes.py --changed BASE --base BASE` run on the same scratch tree, and the sets of files
each calls a problem must be equal, exit codes included. A reader that drifts from the gate is
worse than prose, because it looks like a measurement.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_delta  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

CEILING = 700  # backend/tests/*.py in check_sizes.SCOPES


def git(repo: Path, *args: str) -> None:
    """A fixture's own git call: loud on failure, because a broken fixture measures nothing."""
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),
        cwd=repo,
    )
    assert done.ok, f"git {' '.join(args)} failed: {done.output}"


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def touch(repo: Path, rel: str) -> None:
    """Edit a file without changing its line count: the lane that touches a file it did not grow."""
    path = repo / rel
    path.write_text(path.read_text().replace("x0 =", "y0 =", 1))


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, budgets: dict[str, int]) -> Path:
    """A real git repository wired in as the script's root, with the given recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts" / "size_budgets.json").write_text(json.dumps(budgets), encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "init")
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    return repo


def rows(out: str) -> dict[str, str]:
    """`path -> its row`, so an assertion names one file rather than searching the blob."""
    return {
        line.split("  now ", 1)[0].split("  outside", 1)[0]: line
        for line in out.splitlines()
        if "  now " in line or "outside every scope" in line
    }


def test_a_line_grown_past_a_budget_it_sat_at_is_this_lanes_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The case the command exists for: 60 at a budget of 60 at BASE, 61 now."""
    repo = make_repo(tmp_path, monkeypatch, {"backend/tests/mine.py": 60})
    write(repo, "backend/tests/mine.py", 60)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base: exactly at budget")
    write(repo, "backend/tests/mine.py", 61)

    assert check_sizes_delta.main(["--base", "HEAD"]) == 1
    out = capsys.readouterr().out

    line = rows(out)["backend/tests/mine.py"]
    assert "now 61" in line and "budget 60" in line and f"ceiling {CEILING}" in line, line
    assert "(grown by 1 since HEAD)" in line, line
    assert "OVER budget" in line, line
    assert "1 over budget" in out, out


def test_a_file_already_over_budget_at_base_and_not_grown_is_debt_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """75 lines at a budget of 60, already so at BASE and untouched: not this lane's red."""
    repo = make_repo(tmp_path, monkeypatch, {"backend/tests/debt.py": 60})
    write(repo, "backend/tests/debt.py", 75)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base: already over budget")
    touch(repo, "backend/tests/debt.py")  # in the change set, but exactly as large as at BASE

    assert check_sizes_delta.main(["--base", "HEAD"]) == 0
    out = capsys.readouterr().out

    line = rows(out)["backend/tests/debt.py"]
    assert "now 75" in line and "budget 60" in line, line
    assert "(unchanged since HEAD)" in line, line
    assert "debt, unchanged" in line, line
    assert "0 over budget" in out and "1 debt, unchanged" in out, out


def test_a_new_file_over_the_ceiling_has_no_floor_to_hide_behind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nobody recorded a budget for it and BASE has no such path, so it inherits the ceiling."""
    repo = make_repo(tmp_path, monkeypatch, {})
    write(repo, "backend/tests/new.py", CEILING + 1)

    assert check_sizes_delta.main(["--base", "HEAD"]) == 1
    line = rows(capsys.readouterr().out)["backend/tests/new.py"]
    assert f"budget {CEILING}" in line and f"now {CEILING + 1}" in line, line
    assert "(new since HEAD)" in line, line


def test_a_file_under_fifty_lines_shows_a_dash_not_a_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gate ignores a small file's budget; printing one here would be a number it ignores."""
    repo = make_repo(tmp_path, monkeypatch, {"backend/tests/tiny.py": 5})
    write(repo, "backend/tests/tiny.py", 3)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base: tiny")
    write(repo, "backend/tests/tiny.py", 12)

    assert check_sizes_delta.main(["--base", "HEAD"]) == 0
    line = rows(capsys.readouterr().out)["backend/tests/tiny.py"]
    assert "now 12" in line and "budget —" in line, line


def test_nothing_to_compare_says_which_in_one_line_and_exits_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare `2` teaches nothing: an unresolvable base and an empty change set read alike."""
    repo = make_repo(tmp_path, monkeypatch, {})

    assert check_sizes_delta.main(["--base", "no-such-ref"]) == 2
    unknown = capsys.readouterr().out
    assert "nothing to compare" in unknown and "no-such-ref" in unknown, unknown

    write(repo, "docs/note.md", 2)  # changed, but no code file and so no size to answer for
    assert check_sizes_delta.main(["--base", "HEAD"]) == 2
    empty = capsys.readouterr().out
    assert "nothing to compare" in empty and "no changed" in empty, empty


def test_a_path_git_reads_as_a_glob_is_new_not_grown_from_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`[slug]` in a path: `git show ref:path` answers it as a pathspec - nothing, exit 0.

    Read that as an empty file and a brand new page reads `grown by 139 since BASE`, which is a
    wrong number in a tool whose only job is a number. `git cat-file --batch` answers `missing`
    for the spec itself, so the row says what happened.
    """
    repo = make_repo(tmp_path, monkeypatch, {})
    page = "frontend/src/routes/papers/[slug]/atlas/+page.svelte"
    write(repo, page, 139)

    assert check_sizes_delta.main(["--base", "HEAD"]) == 0
    line = rows(capsys.readouterr().out)[page]
    assert "(new since HEAD)" in line, line
    assert "grown by 139" not in line, line


def test_it_agrees_with_check_sizes_on_the_same_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two tools, one answer: the reader imports the gate's rules, and this proves it did."""
    repo = make_repo(
        tmp_path,
        monkeypatch,
        {"backend/tests/mine.py": 60, "backend/tests/debt.py": 60},
    )
    write(repo, "backend/tests/mine.py", 60)
    write(repo, "backend/tests/debt.py", 75)  # already over budget at base
    write(repo, "backend/tests/fine.py", 40)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    write(repo, "docs/loose.py", 10)  # code-like, in no scope, new: the gate names it unmeasured
    write(repo, "backend/tests/mine.py", 61)  # growth
    write(repo, "backend/tests/fine.py", 41)  # under budget, moved

    assert check_sizes_delta.main(["--base", "HEAD"]) == 1
    mine = capsys.readouterr().out
    assert check_sizes.main(["--changed", "HEAD", "--base", "HEAD"]) == 1
    theirs = capsys.readouterr().out

    breaches = set(re.findall(r"^size: (\S+\.py): \d+ lines", theirs, flags=re.MULTILINE))
    over_rows = {path for path, row in rows(mine).items() if "OVER budget" in row}
    assert over_rows == breaches == {"backend/tests/mine.py"}, mine + theirs
    assert "not measured: docs/loose.py" in theirs, theirs
    assert "outside every scope" in rows(mine)["docs/loose.py"], mine

    # And they agree on green: the fix that clears one clears the other.
    write(repo, "backend/tests/mine.py", 60)
    (repo / "docs" / "loose.py").unlink()
    assert check_sizes_delta.main(["--base", "HEAD"]) == 0
    assert "0 over budget" in capsys.readouterr().out
    assert check_sizes.main(["--changed", "HEAD", "--base", "HEAD"]) == 0
