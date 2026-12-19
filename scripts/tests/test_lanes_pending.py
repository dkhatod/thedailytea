"""Pending lane branches: which unlanded lane touches the path you just claimed.

The review-small-guards-1 followup asked for this: three `git log -1 <review sha> -- <paths>`
calls answered which unlanded lanes touched a path, but only after reading code not on the
floor. The answer rides on `make lanes CLAIM=...` (the command every lane already types) and
is read-only: reviews/*.json reviewed shas and lane/* refs that are not ancestors of
origin/land/final5, bounded by a scan cap that says when it capped.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
# why: the shared fixture is not a package · scripts/tests
sys.path.insert(0, str(SCRIPTS / "tests"))

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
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


def dated_commit(root: Path, when: str, message: str) -> str:
    """Commit the staged tree with a fixed committer date, so recency is deterministic."""
    env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message),
        cwd=root,
        env=env,
    )
    assert done.code == 0, done.stderr
    return git(root, "rev-parse", "HEAD").strip()


def commit_at(root: Path, branch: str, path: str, when: str, text: str = "branch change") -> str:
    """A dated commit on a new branch from the current one, then back to where we started."""
    start = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    git(root, "checkout", "-q", "-b", branch)
    (root / path).write_text(text, encoding="utf-8")
    git(root, "add", path)
    sha = dated_commit(root, when, branch)
    git(root, "checkout", "-q", start)
    return sha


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


def test_landed_abbreviated_reviews_do_not_fill_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    landed: list[str] = []
    for index in range(20):
        (root / Y).write_text(f"landed {index}\n", encoding="utf-8")
        git(root, "add", Y)
        landed.append(dated_commit(root, f"2026-01-{index + 1:02d}T00:00:00Z", f"land {index}"))
    set_base(root, "HEAD")
    touch = branch_commit(root, "lane/touch", X)
    for index, sha in enumerate(landed):
        review = write_review(
            root, f"landed-{index}", {"lane": f"lane/landed-{index}", "sha": sha[:9]}
        )
        os.utime(review, (2_000_000_000, 2_000_000_000))

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1, f"only the unlanded touching branch may be listed: {rows!r}"
    assert "lane/touch" in rows[0] and touch[:12] in rows[0]
    assert "no unlanded lane branch touches it" not in out
    assert "scanned 1 of 1 unlanded candidate(s)" in out, (
        "landed reviews are excluded before the cap"
    )
    assert "0 review(s), 1 lane ref(s)" in out
    assert "CAPPED" not in out


def test_recency_is_commit_date_not_review_file_mtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    old = commit_at(root, "lane/a-old", X, "2026-01-01T00:00:00Z", "old")
    new = commit_at(root, "lane/z-new", X, "2026-06-01T00:00:00Z", "new")
    git(root, "update-ref", "-d", "refs/heads/lane/a-old")
    git(root, "update-ref", "-d", "refs/heads/lane/z-new")
    set_base(root)
    old_review = write_review(root, "old", {"lane": "lane/a-old", "sha": old[:9]})
    new_review = write_review(root, "new", {"lane": "lane/z-new", "sha": new[:9]})
    os.utime(old_review, (2_000_000_000, 2_000_000_000))
    os.utime(new_review, (1_000_000_000, 1_000_000_000))
    monkeypatch.setattr(ledger, "PENDING_CAP", 1)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1
    assert "lane/z-new" in rows[0], "the newer commit wins, not the newer review file mtime"
    assert "lane/a-old" not in out
    assert "scanned 1 of 2 unlanded candidate(s)" in out and "CAPPED" in out


def test_abbreviated_review_dedupes_with_a_lane_ref(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    sha = branch_commit(root, "lane/dup", X)
    set_base(root)
    write_review(root, "dup-short", {"lane": "lane/dup", "sha": sha[:9]})
    write_review(root, "dup-full", {"lane": "lane/dup", "sha": sha})

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1, f"one resolved commit in one lane is one candidate: {rows!r}"
    assert "lane/dup" in rows[0] and sha[:12] in rows[0]
    assert "scanned 1 of 1 unlanded candidate(s)" in out, "dedup key is (resolved commit, lane)"
    assert "1 review(s), 0 lane ref(s)" in out


def test_a_landed_branch_is_excluded_before_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    landed = commit_at(root, "lane/landed", X, "2026-06-01T00:00:00Z", "landed")
    touch = commit_at(root, "lane/touch", X, "2026-01-01T00:00:00Z", "touch")
    set_base(root, landed)
    monkeypatch.setattr(ledger, "PENDING_CAP", 1)

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    rows = lane_rows(out)
    assert len(rows) == 1, f"the landed branch must not consume the only cap slot: {rows!r}"
    assert "lane/touch" in rows[0] and touch[:12] in rows[0]
    assert "scanned 1 of 1 unlanded candidate(s)" in out
    assert "no unlanded lane branch touches it" not in out


def test_a_missing_base_still_prints_its_degradation_notes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    lane_refs = root / ".git" / "refs" / "heads" / "lane"
    lane_refs.mkdir(parents=True)
    (lane_refs / "broken").write_text("0" * 40 + "\n", encoding="utf-8")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    assert "pending  NOT MEASURED" in out
    assert "reviews absent" in out, "the reviews note is printed before the NOT MEASURED return"
    assert "broken ref" in out, "the broken-ref warning is printed before the NOT MEASURED return"


def test_a_missing_base_still_prints_the_unreadable_review_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    write_review(root, "broken", "{not json")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    assert "pending  NOT MEASURED" in out
    assert "1 unreadable review file(s)" in out


def test_two_broken_refs_are_counted_and_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = repo(tmp_path, monkeypatch)
    set_base(root)
    lane_refs = root / ".git" / "refs" / "heads" / "lane"
    lane_refs.mkdir(parents=True)
    (lane_refs / "broken-a").write_text("0" * 40 + "\n", encoding="utf-8")
    (lane_refs / "broken-b").write_text("0" * 40 + "\n", encoding="utf-8")

    code, out, _ = run(capsys, "--claim", X, "--lane", "lane-me")

    assert code == 0
    assert "2 warning(s)" in out, "every broken-ref stderr line is counted, not only the last"
    assert "refs/heads/lane/broken-a" in out and "refs/heads/lane/broken-b" in out
