"""It forgets: an expired claim and a dead lane both stop holding, and `--prune` removes them."""

from __future__ import annotations

import sys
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
    ledger_dir,
    repo,
    run,
    write_claim,
)

# --- 4. it forgets ----------------------------------------------------------


def test_an_expired_claim_frees_the_path_and_prune_removes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN + 10)

    code, out, _ = run(capsys, "--check", X)
    pruned, prune_out, _ = run(capsys, "--prune")
    listed, list_out, _ = run(capsys)

    assert code == 0, "an expired claim does not hold the path"
    assert "free:" in out and "stale claim by lane-b" in out
    assert "make lanes ARGS=--prune" in out, "the free answer says how to tidy it"
    assert pruned == 0 and "pruned lane-b: 1 path(s) (age 1h 40m ago)" in prune_out
    assert "pruned 1 stale claim(s)" in prune_out
    assert not (ledger_dir(root) / "lane-b.json").exists()
    assert listed == 0 and list_out.strip().endswith("no claims")


def test_a_claim_whose_session_is_gone_reads_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), pid=9_999_999)  # no such process
    write_claim(root, "lane-c", (Y,), pid=9_999_999, host="another-machine")

    dead, dead_out, _ = run(capsys, "--check", X)
    foreign, foreign_out, _ = run(capsys, "--check", Y)

    assert dead == 0 and "stale claim by lane-b" in dead_out
    assert "pid 9999999 gone" in dead_out, "the reason a claim is stale, not only that it is"
    assert foreign == 1, "another machine's claim cannot be judged from this one"
    assert "lane-c" in foreign_out


def test_a_claim_just_under_the_ttl_still_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=ledger.DEFAULT_TTL_MIN - 5, pid=FOREIGN)
    write_claim(root, "lane-c", (Y,), pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X)

    assert code == 1 and "claimed by lane-b" in out


def test_the_ttl_is_a_choice_not_a_constant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_claim(root, "lane-b", (X,), minutes_ago=10, pid=FOREIGN)

    code, out, _ = run(capsys, "--check", X, "--ttl", "5")

    assert code == 0 and "stale claim by lane-b" in out
