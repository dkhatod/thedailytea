"""It stays narrow: a sixth path or a path outside the checkout is refused, and a tree expands."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    SIX,
    X,
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 5. it stays narrow -----------------------------------------------------


def test_more_than_five_paths_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", " ".join(SIX), "--lane", "lane-a")

    assert code == 2
    assert "at most 5 paths" in err
    assert not ledger_dir(root).exists()


def test_a_path_outside_the_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "/etc/passwd", "--lane", "lane-a")

    assert code == 2 and "outside this checkout" in err
    assert not ledger_dir(root).exists()


def test_a_second_claim_warns_with_the_holder_and_its_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), minutes_ago=40, pid=FOREIGN)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-b")

    assert code == 0, "advisory: the second claim is written, the holder is named"
    assert "lane-a claims" in out and "40m ago" in out
    assert (ledger_dir(root) / "lane-b.json").exists()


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
    assert not ledger_dir(root).exists()


# --- 9. a directory and a glob claim what they name (three briefs were unfollowable) --------
#
# `CLAIM=evidence/recovery/` was refused with "a directory; name the file", and a glob by the same
# rule, so three briefs could not be followed as written. A tree is still not a claim -- a promise
# about a tree is what makes a registry territorial -- so the tree is expanded to the files it
# names, the exact line is printed, and only the cap can still refuse it.


def test_a_directory_claim_expands_to_its_files_and_prints_the_claim_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    (root / "backend" / "tests" / "test_one.py").write_text("")
    (root / "backend" / "tests" / "test_two.py").write_text("")

    code, out, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 0, err
    assert 'CLAIM="backend/tests/test_one.py backend/tests/test_two.py"' in out, out
    recorded = json.loads((ledger_dir(root) / "lane-a.json").read_text())
    assert recorded["paths"] == ["backend/tests/test_one.py", "backend/tests/test_two.py"]


def test_a_glob_claim_expands_and_prints_what_matched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    (root / "backend" / "tests" / "test_three.py").write_text("")

    code, out, err = run(capsys, "--claim", "backend/tests/*.py", "--lane", "lane-a")

    assert code == 0, err
    assert 'CLAIM="backend/tests/test_three.py"' in out, out
    assert json.loads((ledger_dir(root) / "lane-a.json").read_text())["paths"] == [
        "backend/tests/test_three.py"
    ]


def test_a_glob_that_matches_nothing_is_refused_with_the_pattern(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)

    code, _, err = run(capsys, "--claim", "backend/*.nope", "--lane", "lane-a")

    assert code == 2 and "matches no file" in err
    assert not ledger_dir(root).exists()


def test_a_directory_over_the_cap_names_the_five_to_keep_and_the_overflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    for index in range(7):
        (root / "backend" / "tests" / f"test_{index}.py").write_text("")

    code, _, err = run(capsys, "--claim", "backend/tests", "--lane", "lane-a")

    assert code == 2
    assert "2 over" in err, err
    assert "keep these 5:" in err
    assert "over the limit: backend/tests/test_5.py backend/tests/test_6.py" in err
    assert not ledger_dir(root).exists(), "a refused claim writes nothing"
