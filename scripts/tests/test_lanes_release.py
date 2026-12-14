"""It never guesses whose claim it deletes: `--release` names what it drops or refuses."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    X,
    Y,
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 6. release never guesses -----------------------------------------------


def test_release_removes_this_sessions_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    run(capsys, "--claim", X, "--lane", "lane-a")

    code, out, _ = run(capsys, "--release")

    assert code == 0 and "released lane-a" in out
    assert not (ledger_dir(root) / "lane-a.json").exists()


def test_release_names_the_paths_it_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane released by name from another session is the case that needs this: `released lane-a
    (5 path(s))` does not say which five, and the paths are the only thing the row protected."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X, Y), pid=FOREIGN)

    code, out, _ = run(capsys, "--release", "lane-a")

    assert code == 0
    assert X in out and Y in out, f"the dropped paths must be named: {out!r}"


def test_release_by_name_works_from_another_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=9_999_999)

    code, out, _ = run(capsys, "--release", "lane-a")

    assert code == 0 and "released lane-a" in out


def test_release_refuses_to_guess_between_two_foreign_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=FOREIGN)
    write_claim(root, "lane-b", (Y,), pid=FOREIGN)

    code, _, err = run(capsys, "--release")

    assert code == 2
    assert "lane-a" in err and "lane-b" in err
    assert (ledger_dir(root) / "lane-a.json").exists() and (
        ledger_dir(root) / "lane-b.json"
    ).exists()


def test_nothing_to_release_is_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)

    code, out, _ = run(capsys, "--release")

    assert (code, out.strip()) == (0, "no claim by this lane")
