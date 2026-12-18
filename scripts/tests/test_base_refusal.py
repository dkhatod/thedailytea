"""One owner for "my base": `start_sha()` reads `@{upstream}`, and gates refuse when it is absent.

Measured 16 Dec on a lane cut from a local branch (no upstream): `start_sha()` returned `""`,
so `quick`/`quick_affected`/`check_sizes_delta` fell back to `verdict_base`'s `origin/main`
merge-base — 1728 commits behind HEAD — and reported 909 changed files as this lane's work.
The rule is the branch's own upstream merge-base, or a refusal that names `BASE=<sha>`; never a
stale ref and never an advice command that itself exits 128. Each test builds a real git
repository because the answer is a fact about git config, not a mock.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import check_sizes_delta  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_ledger  # noqa: E402  # pyrefly: ignore[missing-import]
import quick_affected  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_changed  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def git(repo: Path, *args: str) -> str:
    done = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert done.ok, f"git {' '.join(args)} failed ({done.code}): {done.stderr}"
    return done.stdout.strip()


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    """A real checkout on `main` with one commit, wired in as the ledger's root."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "a.txt").write_text("base\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(lanes_ledger, "ROOT", repo)
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(tmp_path / "ledger"))
    return repo, base


def track(repo: Path, branch: str, upstream_path: str) -> None:
    """Configure `branch` to track `origin/<name>` the way a lane cut off a remote branch is."""
    git(repo, "config", "remote.origin.url", str(repo))
    git(repo, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
    git(repo, "config", f"branch.{branch}.remote", "origin")
    git(repo, "config", f"branch.{branch}.merge", f"refs/heads/{upstream_path}")


def test_start_sha_is_the_merge_base_with_the_branch_upstream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The branch's own fork point: both sides moved on, and the base is still their join."""
    repo, base = make_repo(tmp_path, monkeypatch)
    git(repo, "checkout", "-qb", "lane/x")
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    track(repo, "lane/x", "main")
    (repo / "a.txt").write_text("lane work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "lane work")
    head = git(repo, "rev-parse", "HEAD")
    # Move the upstream past the fork: the base is still the fork point, never the upstream tip.
    git(repo, "checkout", "-q", "main")
    (repo / "other.txt").write_text("upstream moved\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "upstream moved")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "checkout", "-q", "lane/x")

    assert base_refusal.start_sha() == base, "start_sha is merge-base HEAD @{upstream}"
    assert base_refusal.start_sha() != head


def test_start_sha_is_empty_without_an_upstream_even_when_origin_main_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stacked branch cut from a local branch has no upstream: refusing beats guessing a ref."""
    repo, base = make_repo(tmp_path, monkeypatch)
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "checkout", "-qb", "lane/child")
    (repo / "a.txt").write_text("child work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "child work")

    assert base_refusal.start_sha() == "", "no upstream -> no base, even with origin/main present"


def test_no_start_refusal_names_the_rule_and_never_a_failing_command() -> None:
    """The remedy is `pass BASE=<sha>`, not a git command that exits 128 on this branch."""
    said = base_refusal.no_start()

    assert base_refusal.RULE in said, said
    assert "BASE=<sha>" in said, said
    assert "pass" in said, said
    assert "git merge-base" not in said, f"do not advise a command that fails here: {said}"


def test_stale_guess_refuses_a_far_guessed_merge_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The threshold still guards a guessed base; a recorded claim is a fact and is not refused."""
    repo, base = make_repo(tmp_path, monkeypatch)
    for n in range(verdict_base.STALE_COMMITS + 1):
        (repo / "a.txt").write_text(f"work {n}\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", f"work {n}")
    guessed = verdict_base.Base(base, verdict_base.FALLBACK, "merge-base")

    refusal = base_refusal.stale_guess(guessed, 5)

    assert refusal is not None
    assert f"{verdict_base.STALE_COMMITS + 1} commits behind HEAD" in refusal, refusal
    assert base_refusal.RULE in refusal, refusal
    assert "BASE=<sha>" in refusal, refusal
    assert "git merge-base" not in refusal, refusal
    assert base_refusal.stale_guess(verdict_base.Base(base, "claim", "claim")) is None


def test_check_sizes_delta_refuses_without_an_upstream_instead_of_falling_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, base = make_repo(tmp_path, monkeypatch)
    # The stale ref the old fallback reached for is present and far behind.
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "checkout", "-qb", "lane/child")
    (repo / "a.txt").write_text("child work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "child work")
    monkeypatch.setattr(
        verdict_base,
        "resolve",
        lambda *_a, **_kw: pytest.fail("check_sizes_delta must not fall back to verdict_base"),
    )

    assert check_sizes_delta.main([]) == 2
    captured = capsys.readouterr()
    said = captured.out + captured.err
    assert "NOT MEASURED" in said, said
    assert "BASE=<sha>" in said, said
    assert base_refusal.RULE in said, said
    assert "origin/main" not in said, said


def test_check_sizes_lane_base_uses_start_sha_when_no_base_and_no_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`check_sizes` resolves its default base through the one owner, `start_sha()`."""
    repo, base = make_repo(tmp_path, monkeypatch)
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    track(repo, "main", "main")
    (repo / "a.txt").write_text("lane work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "lane work")

    ref, why = check_sizes.lane_base(None)

    assert ref == base, f"expected start_sha(), got {ref!r}"
    assert base_refusal.RULE in why, why


def test_check_sizes_refuses_clean_tree_with_no_upstream_and_no_failing_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, _base = make_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")

    assert check_sizes.main(["--changed"]) == 2
    out = capsys.readouterr().out
    assert "size: refused" in out and "nothing was checked" in out, out
    assert "NOT MEASURED" in out and "BASE=<sha>" in out, out
    assert "git merge-base" not in out, f"do not advise a command that exits 128: {out}"


def test_verify_changed_refuses_an_empty_base_with_pass_base_advice(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A branch with no upstream has no base git can name: refuse exit 2, never a guessed ref.

    The refusal must say `pass BASE=<sha>` and never include a command that exits 128 there.
    """
    empty = verdict_base.Base("", "no claim - the merge base of HEAD and @{upstream}", "merge-base")
    monkeypatch.setattr(verify_changed.verdict_base, "resolve", lambda _explicit: empty)
    monkeypatch.setattr(verify_changed, "_run", lambda *_a, **_kw: (0, 0.0))

    code = verify_changed.main(
        [],
        run=lambda *_a, **_kw: None,
        select_fe=lambda *_a, **_kw: None,
        select=lambda *_a, **_kw: None,
    )

    assert code == 2, code
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out, out
    assert base_refusal.RULE in out, out
    assert "BASE=<sha>" in out, out
    assert "git merge-base" not in out, f"do not advise a command that exits 128: {out}"


def test_quick_affected_refuses_without_an_upstream_instead_of_falling_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, base = make_repo(tmp_path, monkeypatch)
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "checkout", "-qb", "lane/child")
    (repo / "a.txt").write_text("child work\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "child work")
    monkeypatch.setattr(
        verdict_base,
        "resolve",
        lambda *_a, **_kw: pytest.fail("quick_affected must not fall back to verdict_base"),
    )

    assert quick_affected.main([]) == 2
    captured = capsys.readouterr()
    said = captured.out + captured.err
    assert "NOT MEASURED" in said, said
    assert "BASE=<sha>" in said, said
    assert base_refusal.RULE in said, said
    assert "origin/main" not in said, said
