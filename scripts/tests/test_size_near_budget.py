"""A file within 10 % of its budget says so, before the next edit reddens the gate.

Two files were discovered only *after* the code was written — `test_verification_workflow.py` at
973/973 and `verdict_sources.py` at 530/530, 14 Dec — because the tool printed violations and
nothing else. The fixtures are `test_check_sizes.py`'s (a real scratch repository), reused here
because the near-budget line is a fact about `--changed` and not a second way to run it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))  # `harness.core.proc` is the repo's one proc primitive

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

CEILING = 700  # backend/tests/*.py in check_sizes.SCOPES: a file with no budget gets this
NO_CLAIM = "no claim was made in this checkout"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()  # --write records into it, as in the real tree
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "init")  # HEAD exists, so --changed can diff
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    # A fixture has no claim ledger, and this clone's live claims are not the fixture's lane.
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, NO_CLAIM))
    return repo


def git(repo: Path, *args: str) -> None:
    ran = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert ran.ok, f"git {args[0]} failed in the fixture: {ran.stderr}"


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def test_a_file_at_ninety_five_percent_says_how_much_room_is_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The warning names `path lines/budget`, and it is green: room left is not a violation."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "size_budgets.json").write_text(json.dumps({"scripts/near.py": 100}) + "\n")
    commit(repo, "a budget with room in it")
    write(repo, "scripts/near.py", 95)

    code = check_sizes.main(["--changed"])

    out = capsys.readouterr().out
    assert code == 0, "within the budget is not over it"
    assert "size: scripts/near.py: 95/100 lines (95 % of budget, 5 left)" in out
    assert "100 % is normal" in out and "0 over budget" in out


def test_a_file_with_room_left_is_silent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under 90 % there is nothing to warn about, or the line is noise a lane learns to skip."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"scripts/roomy.py": 200}) + "\n"
    )
    commit(repo, "a budget twice the file")
    write(repo, "scripts/roomy.py", 60)

    assert check_sizes.main(["--changed"]) == 0

    assert "roomy.py: 60/200" not in capsys.readouterr().out


def test_quiet_says_nothing_about_nearly_full_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "size_budgets.json").write_text(json.dumps({"scripts/near.py": 100}) + "\n")
    commit(repo, "a budget with room in it")
    write(repo, "scripts/near.py", 95)

    assert check_sizes.main(["--changed", "--quiet"]) == 0

    assert "95/100" not in capsys.readouterr().out
