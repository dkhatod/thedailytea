"""`--changed` answers a lane's own question: did the files *I* touched grow past budget?

The repo-wide run is red for files no lane owns, so "is this red mine?" died in noise and every
lane ran it anyway. `ROOT` and `BUDGETS` are module globals, so pointing them at a scratch git
repository makes each claim here end-to-end — real git, real walking, real exit code — without
reading or writing the working tree.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

CEILING = 700  # backend/tests/*.py in check_sizes.SCOPES: a file with no budget gets this


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()  # --write records into it, as in the real tree
    git(repo, "init", "-q")
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    return repo


def git(repo: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed git argv, no shell
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),  # noqa: S607 - on PATH
        cwd=repo,
        check=True,
        capture_output=True,
    )


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def test_changed_names_only_the_lane_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A committed over-budget file nobody touched stays out of the lane's report."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/other_lane.py", CEILING + 5)
    commit(repo, "someone else's red")
    write(repo, "backend/tests/mine.py", CEILING + 1)

    assert check_sizes.main(["--changed"]) == 1
    out = capsys.readouterr().out

    assert f"size: backend/tests/mine.py: {CEILING + 1} lines, budget {CEILING}" in out
    assert "other_lane.py" not in out
    assert "size: 1 changed file(s) checked, 1 over budget, 1 over ceiling" in out

    # The whole tree does see it, so the filter above is doing real work.
    assert check_sizes.main([]) == 1
    assert "other_lane.py" in capsys.readouterr().out


def test_changed_is_green_when_the_lane_files_fit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A green lane exits 0 even though the repo-wide run is red: attribution, not absolution."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/other_lane.py", CEILING + 5)
    commit(repo, "someone else's red")
    write(repo, "backend/tests/mine.py", CEILING)

    assert check_sizes.main(["--changed"]) == 0
    out = capsys.readouterr().out
    assert "size: 1 changed file(s) checked, 0 over budget, 0 over ceiling" in out
    assert check_sizes.main([]) == 1


def test_changed_honours_an_explicit_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--changed origin/main` reaches branch commits that HEAD alone would hide."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/grown.py", 10)
    commit(repo, "small")
    write(repo, "backend/tests/grown.py", CEILING + 1)
    commit(repo, "grown past budget")

    assert check_sizes.main(["--changed"]) == 0
    assert "size: 0 changed file(s) checked" in capsys.readouterr().out

    assert check_sizes.main(["--changed", "HEAD~1"]) == 1
    assert f"grown.py: {CEILING + 1} lines" in capsys.readouterr().out


def test_changed_refuses_to_record_budgets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Re-recording budgets from a filtered run would launder every other file's red away."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/mine.py", 10)

    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "--write"])

    assert exit_info.value.code != 0
    assert "not allowed with" in capsys.readouterr().err
    assert not check_sizes.BUDGETS.exists()

    # `--write` on its own still records, so the guard blocks only the ambiguous pair.
    assert check_sizes.main(["--write"]) == 0
    assert check_sizes.BUDGETS.exists()


def test_changed_with_an_unknown_base_fails_instead_of_passing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in the base ref must not read as 'no changed files, all good'."""
    make_repo(tmp_path, monkeypatch)

    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "no-such-ref"])

    assert exit_info.value.code != 0
    assert "git diff" in str(exit_info.value)
