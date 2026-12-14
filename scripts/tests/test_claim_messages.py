"""What a refused claim says (`scripts/claim_message.py`).

Two of four lanes hit these walls tonight and each paid a second query for the answer, so the
falsifiers are about the *words*: a directory names the files it would accept (not a glob —
this tool refuses globs by the same rule), an over-limit claim says how many are over and which
ones, and neither writes a ledger row. The ledger itself is `test_lanes.py`'s subject.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))

import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

SIX = ("a.py", "b.py", "c.py", "d.py", "e.py", "f.py")


def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git clone wired in as the tool's root: a refusal writes no ledger row here."""
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "backend" / "tests").mkdir(parents=True)
    (root / "scripts" / "x.py").write_text("")
    proc.run(("git", "init", "-q"), cwd=root)
    monkeypatch.setattr(lanes, "ROOT", root)
    monkeypatch.delenv("TDT_LANES_DIR", raising=False)
    return root


def ledger(root: Path) -> Path:
    return root / ".git" / "tea-lanes"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    """One command as the shell sees it: exit code, stdout, stderr (argparse writes there)."""
    code = lanes.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --- 5. it stays narrow -----------------------------------------------------


def test_a_directory_claim_is_refused_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    trailing, _, err_trailing = run(capsys, "--claim", "backend/tests/", "--lane", "lane-a")
    existing, _, err_existing = run(capsys, "--claim", "backend", "--lane", "lane-a")
    glob, _, err_glob = run(capsys, "--claim", "backend/**", "--lane", "lane-a")

    assert (trailing, existing, glob) == (2, 2, 2)
    assert "is a directory" in err_trailing
    assert "is a directory" in err_existing, "a directory is a directory with or without the slash"
    assert "not a pattern" in err_glob
    assert not ledger(root).exists()


def test_a_directory_that_does_not_exist_yet_is_still_a_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "backend/not-yet/", "--lane", "lane-a")

    assert code == 2, "the trailing slash is the only evidence a path is a tree before it exists"
    assert "is a directory" in err
    assert not ledger(root).exists()


def test_more_than_five_paths_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", " ".join(SIX), "--lane", "lane-a")

    assert code == 2
    assert "at most 5 paths" in err
    assert not ledger(root).exists()


def test_the_limit_names_how_many_over_and_which_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two of four lanes hit the limit tonight and the message did not say what to drop.

    The count alone (`7 code paths were given`) leaves the lane to recount its own argument;
    naming the two that do not fit is the difference between a wall and an instruction.
    """
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", " ".join(SIX), "--lane", "lane-a")

    assert code == 2
    assert "1 over" in err, "how many are over the limit, not just how many were given"
    assert "f.py" in err, "the exact path to drop"
    assert "e.py" in err.split("over the limit:")[0], "the five that fit are the ones to keep"
    assert "split" in err.lower(), "what to do with the rest of a wide job"
    assert not ledger(root).exists()


def test_a_directory_claim_names_the_files_it_would_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`CLAIM=".github/workflows"` rejected the lane and named nothing it could paste.

    A glob is refused too, so the only useful answer is the expanded file list in the exact
    `CLAIM="..."` shape that works.
    """
    root = repo(tmp_path, monkeypatch)
    (root / "backend" / "tests" / "test_one.py").write_text("")
    (root / "backend" / "tests" / "test_two.py").write_text("")

    code, _, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 2
    assert "is a directory" in err
    assert 'CLAIM="backend/tests/test_one.py backend/tests/test_two.py"' in err
    assert not ledger(root).exists()


def test_a_directory_too_wide_for_one_claim_says_so_instead_of_listing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    for index in range(8):
        (root / "backend" / "tests" / f"test_{index}.py").write_text("")

    code, _, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 2
    assert "8 file(s)" in err
    assert "5 code paths" in err, "a pasteable line that would itself be refused is a trap"
    assert "test_0.py" in err, "still name the first five, so the lane can copy them"
    assert "test_7.py" not in err


def test_a_path_outside_the_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "/etc/passwd", "--lane", "lane-a")

    assert code == 2 and "outside this checkout" in err
    assert not ledger(root).exists()
