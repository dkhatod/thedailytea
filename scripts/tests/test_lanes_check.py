"""Who holds this path, since when, and what shape the answer takes."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    FOREIGN,
    X,
    Y,
    git,
    repo,
    run,
    write_claim,
)

# --- 3. check names the holder ----------------------------------------------


def test_a_check_names_the_holder_and_since_when(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,), pid=FOREIGN)
    write_claim(root, "lane-b", (Y,), minutes_ago=7, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", Y)

    assert code == 1, "claimed by someone else"
    assert "claimed by lane-b" in out and "since" in out
    assert "7m ago" in out, "how long they have held it, not only that they hold it"


def test_your_own_claim_is_you_and_exits_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo(tmp_path, monkeypatch)
    run(capsys, "--claim", X, "--lane", "lane-a")  # through the CLI, so the recorded pid is real

    by_name, out_name, _ = run(capsys, "--check", X, "--lane", "lane-a")
    by_session, out_session, _ = run(capsys, "--check", X)

    assert (by_name, by_session) == (0, 0)
    assert "claimed by you (lane-a)" in out_name
    assert "claimed by you (lane-a)" in out_session, "the claiming session is you too"


def test_a_check_says_when_the_claim_it_names_is_about_to_lapse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: a claim lapsed mid-change while the holder believed it
    held the path, because `--check` printed `since 03:12 (78m ago)` and never the other end of
    the interval. Within ten minutes of the TTL the live answer must name the end."""
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 4, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X)

    assert code == 1, "a claim about to lapse still holds the path: the warning is not a veto"
    assert "lapses in 4 min (expires " in out, f"the other end must be named: {out!r}"
    assert "re-claim" in out, "a warning with no action leaves the lane to guess"

    write_claim(root, "lane-c", (Y,), minutes_ago=40, pid=FOREIGN)
    quiet, quiet_out, _ = run(capsys, "--check", Y)

    assert quiet == 1
    assert "lapses in" not in quiet_out, f"an ordinary claim must stay quiet: {quiet_out!r}"


def test_a_path_nobody_claimed_is_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-a", (X,))

    code, out, _ = run(capsys, "--check", Y)

    assert (code, out.strip()) == (0, f"free: {Y}")


def test_a_free_check_names_the_worktree_that_has_the_file_modified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect this test exists for: `--check` said `free:` while a six-hour-idle worktree held
    a rewrite of the file, twice. The ledger sees claims, and a worktree's uncommitted change is a
    claim nobody wrote -- so `free` has to say which checkout has it changed."""
    root = repo(tmp_path, monkeypatch)
    idle = tmp_path / "idle"
    git(root, "worktree", "add", "-q", str(idle), "-b", "lane/idle")
    (idle / X).write_text("# a rewrite nobody claimed\n")
    six_hours = time.time() - 6 * 3600  # a worktree nobody has touched since
    os.utime(idle / X, (six_hours, six_hours))

    code, out, _ = run(capsys, "--check", X)

    assert code == 0, "no claim in the ledger: the exit code is unchanged"
    assert f"free: {X}" in out
    assert f"modified in {idle} (unclaimed, 6h ago)" in out, (
        f"the worktree that holds it, and how long it has sat there, must be named: {out!r}"
    )


def test_a_free_check_names_this_checkout_when_the_change_is_here(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A change in the lane's own checkout is not another lane's, and the line must say so."""
    root = repo(tmp_path, monkeypatch)
    (root / X).write_text("# mine\n")

    code, out, _ = run(capsys, "--check", X)

    assert code == 0
    assert "modified in this checkout (unclaimed, just now)" in out, out
