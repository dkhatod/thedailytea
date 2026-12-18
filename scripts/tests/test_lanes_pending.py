"""Pending lane branches: which unlanded lane touches the path you just claimed.

The review-small-guards-1 followup asked for this: three `git log -1 <review sha> -- <paths>`
calls answered which unlanded lanes touched a path, but only after reading code not on the
floor. The answer rides on `make lanes CLAIM=...` (the command every lane already types) and
is read-only: reviews/*.json reviewed shas and lane/* refs that are not ancestors of
origin/land/final5, bounded by a scan cap that says when it capped.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from lanes_harness import (  # noqa: E402  # pyrefly: ignore[missing-import]
    X,
    Y,
    git,
    repo,
    run,
)

BASE = "origin/land/final5"
UNTOUCHED = "scripts/untouched.py"


def branch_commit(root: Path, branch: str, path: str, text: str = "branch change") -> str:
    """A commit on a new branch from the current one, then back to where we started."""
    start = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    git(root, "checkout", "-q", "-b", branch)
    (root / path).write_text(text, encoding="utf-8")
    git(root, "add", path)
    git(root, "commit", "-qm", branch)
    sha = git(root, "rev-parse", "HEAD").strip()
    git(root, "checkout", "-q", start)
    return sha


def set_base(root: Path, rev: str = "HEAD") -> None:
    git(root, "update-ref", f"refs/remotes/{BASE}", rev)


def write_review(root: Path, name: str, payload: object) -> Path:
    reviews = root / "harness-local" / "agent-workflow" / "reviews"
    reviews.mkdir(parents=True, exist_ok=True)
    target = reviews / f"{name}.json"
    text = payload if isinstance(payload, str) else json.dumps(payload)
    target.write_text(text, encoding="utf-8")
    return target


def lane_rows(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("  lane/")]


def test_an_unlanded_branch_touching_x_is_named_and_one_touching_y_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    touch = branch_commit(root, "lane/touch", X)
    branch_commit(root, "lane/other", Y)
    set_base(root)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1, f"only the branch touching X may be listed: {rows!r}"
    assert "lane/touch" in rows[0]
    assert touch[:12] in rows[0], "the sha that was scanned must be on the row"
    assert X in rows[0], "the changed-file set must name the path"
    assert "lane/other" not in out, "a branch that does not touch X is not listed"
    assert "scanned 2 of 2 unlanded candidate(s)" in out
    assert "claimed 1 path(s) as lane-me" in out, "the existing claim answer stays intact"


def test_a_landed_branch_is_not_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    landed = branch_commit(root, "lane/landed", X)
    set_base(root, landed)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    assert lane_rows(out) == [], "an ancestor of origin/land/final5 is landed, not pending"
    assert "lane/landed" not in out
    assert "no unlanded lane branch touches it" in out


def test_a_path_no_pending_lane_touches_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    branch_commit(root, "lane/touch", X)
    set_base(root)

    code, out, _ = run(capsys, "--claim", UNTOUCHED, "--lane", "lane-me")

    assert code == 0
    assert f"pending  {UNTOUCHED}: no unlanded lane branch touches it" in out
    assert lane_rows(out) == []


def test_a_reviewed_sha_is_a_candidate_with_its_lane_and_sha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    sha = branch_commit(root, "lane/reviewed-only", X)
    git(root, "update-ref", "-d", "refs/heads/lane/reviewed-only")
    set_base(root)
    write_review(root, "reviewed-only", {"lane": "lane/reviewed-only", "sha": sha})

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1
    assert "lane/reviewed-only" in rows[0] and sha[:12] in rows[0]
    assert "reviewed" in rows[0]
    assert "0 lane ref(s)" in out and "1 review(s)" in out


def test_reviews_are_read_from_the_shared_checkout_in_a_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    main = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    sha = branch_commit(root, "lane/reviewed-shared", X)
    git(root, "update-ref", "-d", "refs/heads/lane/reviewed-shared")
    set_base(root)
    write_review(root, "reviewed-shared", {"lane": "lane/reviewed-shared", "sha": sha})

    worktree = tmp_path / "wt"
    git(root, "worktree", "add", "-q", "-b", "lane/waiter", str(worktree), main)
    monkeypatch.setattr(ledger, "ROOT", worktree)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-waiter")

    assert code == 0
    rows = lane_rows(out)
    assert any("lane/reviewed-shared" in row and sha[:12] in row for row in rows), (
        "reviews/ live in the shared checkout, so a worktree must read the same ones"
    )


def test_no_base_ref_is_reported_not_crashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    branch_commit(root, "lane/touch", X)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0, "an absent base is a reported fact, never a crash"
    assert "pending  NOT MEASURED" in out
    assert BASE in out
    assert "claimed 1 path(s) as lane-me" in out


def test_a_missing_or_odd_ref_is_reported_not_crashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    set_base(root)
    ghost = "0" * 40
    write_review(root, "ghost", {"lane": "lane/ghost", "sha": ghost})
    write_review(root, "broken", "{not json")
    lane_refs = root / ".git" / "refs" / "heads" / "lane"
    lane_refs.mkdir(parents=True)
    (lane_refs / "broken").write_text("0" * 40 + "\n", encoding="utf-8")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    assert "lane/ghost" in out and ghost[:12] in out
    assert "not a commit" in out
    assert "broken ref" in out, "a broken lane ref is reported, not a crash"
    assert "unreadable" in out, "a malformed review file is counted, not a traceback"
    assert "claimed 1 path(s) as lane-me" in out


def test_the_scan_is_capped_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    branch_commit(root, "lane/one", X)
    branch_commit(root, "lane/two", X)
    set_base(root)
    monkeypatch.setattr(ledger, "PENDING_CAP", 1)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1, "the cap bounds the scan, and the answer says it was capped"
    assert "CAPPED" in out
    assert "scanned 1 of 2 unlanded candidate(s)" in out
    assert ("lane/one" in rows[0]) != ("lane/two" in rows[0])
    assert ("lane/one" in out) != ("lane/two" in out)
