"""The worktree view and pruner: merged+clean+unprotected is removed, everything else is named.

The fixture is a real `git init` repository with real worktrees, because the question is what git
says about ancestry, cleanliness and locks, not what a mock would say.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO_ROOT))

import worktree_prune as wp  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = "origin/land/final5"


def git(cwd: Path, *args: str) -> str:
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),
        cwd=cwd,
        timeout=30.0,
    )
    assert done.code == 0, f"git {args} failed: {done.stderr}"
    return done.stdout


def backdate(path: Path, hours: float = 5.0) -> None:
    old = time.time() - hours * 3600.0
    os.utime(path, (old, old))


def live_claim(lane: str, **extra: object) -> dict[str, object]:
    row: dict[str, object] = {
        "lane": lane,
        "paths": ["a.txt"],
        "started": (dt.datetime.now() - dt.timedelta(minutes=5)).isoformat(timespec="seconds"),
        "pid": os.getpid(),
    }
    row.update(extra)
    return row


def add_worktree(repo: Path, tmp: Path, name: str, branch: str, *, merged: bool = True) -> Path:
    path = tmp / name
    git(repo, "worktree", "add", "-q", "-b", branch, str(path), BASE)
    if not merged:
        (path / f"{name}.txt").write_text("x\n", encoding="utf-8")
        git(path, "add", "-A")
        git(path, "commit", "-qm", f"{name} commit")
    return path


def make_fixture(tmp_path: Path) -> tuple[Path, Path, dict[str, Path]]:
    """A repository with one worktree of every class the pruner must decide."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    (repo / ".gitignore").write_text("ignored-held/\n.env\nharness-local/\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "one")
    git(repo, "update-ref", f"refs/remotes/{BASE}", "HEAD")

    paths: dict[str, Path] = {}
    paths["merged"] = add_worktree(repo, tmp_path, "wt-merged", "lane/merged")
    paths["dirty"] = add_worktree(repo, tmp_path, "wt-dirty", "lane/dirty")
    (paths["dirty"] / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    paths["unmerged"] = add_worktree(repo, tmp_path, "wt-unmerged", "lane/unmerged", merged=False)
    paths["queued"] = add_worktree(repo, tmp_path, "wt-queued", "lane/queued", merged=False)
    paths["blocked"] = add_worktree(repo, tmp_path, "wt-blocked", "lane/blocked", merged=False)
    paths["landed"] = add_worktree(repo, tmp_path, "wt-land", "land/final5")
    paths["locked"] = add_worktree(repo, tmp_path, "wt-locked", "lane/locked")
    git(repo, "worktree", "lock", str(paths["locked"]))
    paths["recent"] = add_worktree(repo, tmp_path, "wt-recent", "lane/recent")

    reviews = tmp_path / "reviews"
    reviews.mkdir()
    (reviews / "queued.json").write_text(
        json.dumps(
            {
                "lane": "lane/queued",
                "sha": "abc",
                "verdict": "trustworthy",
                "blockers": [],
                "followups": [],
                "could_not_check": [],
            }
        ),
        encoding="utf-8",
    )
    (reviews / "blocked.json").write_text(
        json.dumps(
            {
                "lane": "lane/blocked",
                "sha": "abc",
                "verdict": "trustworthy",
                "blockers": [{"claim": "red", "command": "x", "exit": 1}],
                "followups": [],
                "could_not_check": [],
            }
        ),
        encoding="utf-8",
    )
    for key, path in paths.items():
        if key != "recent":
            backdate(path)
    return repo, reviews, paths


def snapshot(repo: Path, paths: dict[str, Path]) -> tuple[str, str, dict[str, bool]]:
    listing = git(repo, "worktree", "list", "--porcelain")
    branches = git(repo, "branch", "--format=%(refname:short)")
    present = {key: path.is_dir() for key, path in paths.items()}
    return listing, branches, present


def test_the_planner_is_pure_and_protects_paths_and_current_worktree(tmp_path: Path) -> None:
    old = time.time() - 10 * 3600.0
    protected = (
        str(tmp_path / "pi-bg"),
        str(tmp_path / "wt-lf"),
        str(tmp_path / "vis-preview"),
    )
    claimed = (str(tmp_path / "wt-claimed" / "scripts"),)
    worktrees = (
        wp.Worktree(str(tmp_path / "wt-ok"), "abc", "lane/ok", mtime=old),
        wp.Worktree(str(tmp_path / "pi-bg" / "job"), "abc", "lane/bg", mtime=old),
        wp.Worktree(str(tmp_path / "wt-lf"), "abc", "lane/lf", mtime=old),
        wp.Worktree(str(tmp_path / "vis-preview"), "abc", "lane/vis", mtime=old),
        wp.Worktree(str(tmp_path / "wt-claimed"), "abc", "lane/claimed", mtime=old),
        wp.Worktree(str(tmp_path / "wt-current"), "abc", "lane/cur", mtime=old),
        wp.Worktree(str(tmp_path / "wt-main"), "abc", "lane/main", mtime=old),
        wp.Worktree(str(tmp_path / "wt-back"), "abc", "main", mtime=old),
    )
    branches = {
        name: wp.BranchState(name=name, tip="abc", ahead=0, behind=0, last_commit="2026-12-16")
        for name in (
            "lane/ok",
            "lane/bg",
            "lane/lf",
            "lane/vis",
            "lane/claimed",
            "lane/cur",
            "lane/main",
            "main",
        )
    }
    dirty = {wt.path: () for wt in worktrees}
    kwargs = {
        "main_path": str(tmp_path / "wt-main"),
        "current_path": str(tmp_path / "wt-current"),
        "now": time.time(),
        "protected_paths": protected,
        "claimed_paths": claimed,
    }
    first = wp.plan(worktrees, branches, dirty, **kwargs)
    second = wp.plan(worktrees, branches, dirty, **kwargs)
    assert first == second, "the planner must be deterministic and pure"
    by_path = {row.path: row for row in first}
    assert by_path[str(tmp_path / "wt-ok")].action == "prune"
    for path, word in (
        (str(tmp_path / "pi-bg" / "job"), "protected: path"),
        (str(tmp_path / "wt-lf"), "protected: path"),
        (str(tmp_path / "vis-preview"), "protected: path"),
        (str(tmp_path / "wt-claimed"), "protected: lane claim"),
        (str(tmp_path / "wt-current"), "protected: current worktree"),
        (str(tmp_path / "wt-main"), "protected: main worktree"),
        (str(tmp_path / "wt-back"), "protected: branch main"),
    ):
        assert by_path[path].action == "keep", path
        assert by_path[path].reason.startswith(word), (path, by_path[path].reason)


def test_view_and_dry_run_change_nothing_and_name_every_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    before = snapshot(repo, paths)

    assert wp.main(["--view"], root=repo) == 0
    out = capsys.readouterr().out
    assert "worktrees:" in out.splitlines()[0]
    assert "lane/merged" in out and "lane/queued" in out
    assert "dirty" in out and "clean" in out

    code = wp.main(["--dry-run", "--reviews", str(reviews), "--min-age-minutes", "60"], root=repo)
    assert code == 0
    plan_out = capsys.readouterr().out
    assert f"REMOVE {paths['merged']} [lane/merged] merged, clean" in plan_out
    assert f"KEEP {paths['dirty']} [lane/dirty] dirty: 1 uncommitted" in plan_out
    assert f"KEEP {paths['unmerged']} [lane/unmerged] unmerged: 1 ahead" in plan_out
    assert f"KEEP {paths['queued']} [lane/queued] queued:" in plan_out
    assert f"KEEP {paths['blocked']} [lane/blocked] unmerged:" in plan_out
    assert f"KEEP {paths['landed']} [land/final5] protected: branch land/final5" in plan_out
    assert f"KEEP {paths['locked']} [lane/locked] locked" in plan_out
    assert f"KEEP {paths['recent']} [lane/recent] protected: recent" in plan_out
    assert "dirty.txt" in plan_out  # the refusal names the uncommitted path too
    assert snapshot(repo, paths) == before, "--dry-run must not change worktrees or branches"


def test_dirty_merged_worktree_is_refused_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    code = wp.main(["--apply", "--reviews", str(reviews)], root=repo)
    out = capsys.readouterr().out
    assert code == 0
    assert f"KEEP {paths['dirty']} [lane/dirty] dirty:" in out
    assert paths["dirty"].is_dir(), "a dirty worktree must survive"
    assert "lane/dirty" in git(repo, "branch", "--format=%(refname:short)")
    assert (paths["dirty"] / "dirty.txt").read_text(encoding="utf-8") == "uncommitted\n"


def test_apply_removes_only_merged_clean_unprotected_and_keeps_the_rest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    code = wp.main(["--apply", "--reviews", str(reviews)], root=repo)
    out = capsys.readouterr().out
    assert code == 0, out

    assert not paths["merged"].exists(), "merged clean unprotected worktree should be removed"
    branches = git(repo, "branch", "--format=%(refname:short)")
    assert "lane/merged" not in branches, "its branch should be deleted"
    assert f"REMOVED {paths['merged']} [lane/merged]" in out
    assert "applied: 1 removed · 0 failed" in out

    for key, branch in (
        ("dirty", "lane/dirty"),
        ("unmerged", "lane/unmerged"),
        ("queued", "lane/queued"),
        ("blocked", "lane/blocked"),
        ("landed", "land/final5"),
        ("locked", "lane/locked"),
        ("recent", "lane/recent"),
    ):
        assert paths[key].is_dir(), f"{key} worktree must stay"
        assert branch in branches, f"{key} branch must stay"
    assert repo.is_dir() and "main" in branches
    assert f"KEEP {paths['queued']} [lane/queued] queued: reviewed-clean, unlanded" in out
    assert f"KEEP {paths['locked']} [lane/locked] locked" in out


def test_recent_clean_worktree_is_kept_unless_the_age_guard_is_disabled(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    kept = capsys.readouterr().out
    assert f"KEEP {paths['recent']} [lane/recent] protected: recent" in kept
    relaxed_run = wp.main(
        ["--dry-run", "--reviews", str(reviews), "--min-age-minutes", "0"], root=repo
    )
    assert relaxed_run == 0
    relaxed = capsys.readouterr().out
    assert f"REMOVE {paths['recent']} [lane/recent] merged, clean" in relaxed


def test_a_missing_base_ref_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "plain"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "one")
    assert wp.main(["--view"], root=repo) == 2
    assert "NOT MEASURED" in capsys.readouterr().err
    assert wp.main(["--dry-run"], root=tmp_path / "not-a-repo") == 2


def test_a_merged_worktree_with_a_lane_claim_is_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    ledger = repo / ".git" / "tea-lanes"
    ledger.mkdir()
    (ledger / "active.json").write_text(
        json.dumps(
            {
                **live_claim("lane/merged", cwd=str(paths["merged"])),
            }
        ),
        encoding="utf-8",
    )
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out = capsys.readouterr().out
    assert f"KEEP {paths['merged']} [lane/merged] protected: lane claim" in out
    assert wp.main(["--apply", "--reviews", str(reviews)], root=repo) == 0
    capsys.readouterr()
    assert paths["merged"].is_dir()
    assert "lane/merged" in git(repo, "branch", "--format=%(refname:short)")


def test_a_claim_in_the_env_ledger_or_without_cwd_protects_its_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    ledger = tmp_path / "env-lanes"
    ledger.mkdir()
    (ledger / "active.json").write_text(
        json.dumps(live_claim("lane/merged", cwd=str(paths["merged"]))), encoding="utf-8"
    )
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(ledger))
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out = capsys.readouterr().out
    assert f"KEEP {paths['merged']} [lane/merged] protected: lane claim" in out

    monkeypatch.delenv("TDTOBS_LANES_DIR")
    (ledger / "active.json").write_text(json.dumps(live_claim("merged")), encoding="utf-8")
    monkeypatch.setenv("TDTOBS_LANES_DIR", str(ledger))
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out2 = capsys.readouterr().out
    assert f"KEEP {paths['merged']} [lane/merged] protected: lane claim" in out2


def test_live_holders_surfaces_broken_claim_files_alongside_live_holders(
    tmp_path: Path,
) -> None:
    repo, _reviews, paths = make_fixture(tmp_path)
    ledger = repo / ".git" / "tea-lanes"
    ledger.mkdir()
    (ledger / "active.json").write_text(
        json.dumps(live_claim("lane/merged", cwd=str(paths["merged"]))), encoding="utf-8"
    )
    (ledger / "malformed.json").write_text("{not json", encoding="utf-8")
    (ledger / "partial.json").write_text(json.dumps({"lane": "lane/partial"}), encoding="utf-8")
    held_paths, held_branches, broken = wp.lanes_ledger.live_holders(repo)
    assert held_paths == (str(paths["merged"]),)
    assert "lane/merged" in held_branches
    assert broken == ("malformed.json", "partial.json")


def test_malformed_or_partial_claim_files_refuse_prune_and_keep_worktrees(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    ledger = repo / ".git" / "tea-lanes"
    ledger.mkdir()
    (ledger / "malformed.json").write_text("{not json", encoding="utf-8")
    (ledger / "partial.json").write_text(json.dumps({"lane": "lane/partial"}), encoding="utf-8")
    before = snapshot(repo, paths)
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 2
    err = capsys.readouterr().err
    assert "NOT MEASURED" in err
    assert "malformed.json" in err and "partial.json" in err
    assert wp.main(["--apply", "--reviews", str(reviews)], root=repo) == 2
    assert "malformed.json" in capsys.readouterr().err
    assert snapshot(repo, paths) == before


def test_live_holders_ignores_inherited_git_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _reviews, paths = make_fixture(tmp_path)
    ledger = repo / ".git" / "tea-lanes"
    ledger.mkdir()
    (ledger / "active.json").write_text(
        json.dumps(live_claim("lane/merged", cwd=str(paths["merged"]))), encoding="utf-8"
    )
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    git(decoy, "init", "-q", "-b", "main")
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.setenv(key, str(decoy / ".git"))
    result = wp.lanes_ledger.live_holders(repo)
    assert result[:2] == ((str(paths["merged"]),), ("lane/merged",))
    assert result[2] == ()


def test_a_stale_claim_no_longer_protects_a_merged_worktree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    ledger = repo / ".git" / "tea-lanes"
    ledger.mkdir()
    (ledger / "old.json").write_text(
        json.dumps(
            live_claim(
                "lane/merged",
                cwd=str(paths["merged"]),
                started="2020-01-01T00:00:00",
                pid=999999,
            )
        ),
        encoding="utf-8",
    )
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out = capsys.readouterr().out
    assert f"REMOVE {paths['merged']} [lane/merged] merged, clean" in out


def test_ignored_held_content_is_refused_but_known_copies_are_not(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    (paths["merged"] / ".env").write_text("SECRET=x\n", encoding="utf-8")
    (paths["merged"] / "harness-local" / "cache").mkdir(parents=True)
    (paths["merged"] / "harness-local" / "cache" / "x").write_text("x\n", encoding="utf-8")
    (paths["merged"] / "ignored-held").mkdir()
    (paths["merged"] / "ignored-held" / "held.html").write_text("<p>held</p>\n", encoding="utf-8")
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out = capsys.readouterr().out
    assert f"KEEP {paths['merged']} [lane/merged] dirty:" in out
    assert "ignored-held" in out
    assert wp.main(["--apply", "--reviews", str(reviews)], root=repo) == 0
    capsys.readouterr()
    assert paths["merged"].is_dir(), "ignored unknown content must survive"
    assert (paths["merged"] / "ignored-held" / "held.html").read_text() == "<p>held</p>\n"
    (paths["merged"] / "ignored-held" / "held.html").unlink()
    (paths["merged"] / "ignored-held").rmdir()
    backdate(paths["merged"])
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    out2 = capsys.readouterr().out
    assert f"REMOVE {paths['merged']} [lane/merged] merged, clean" in out2


def test_render_plan_has_no_applied_label(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    assert wp.main(["--dry-run", "--reviews", str(reviews)], root=repo) == 0
    capsys.readouterr()
    rows, error = wp._rows(
        repo,
        base_ref=BASE,
        reviews_dir=reviews,
        min_age_minutes=60,
        now=time.time(),
    )
    assert error == ""
    assert rows is not None
    with pytest.raises(TypeError):
        wp.render_plan(rows, applied=True)
    text = wp.render_plan(rows)
    assert "PLAN-REMOVE" not in text
    assert f"REMOVE {paths['merged']} [lane/merged] merged, clean" in text


def test_apply_caps_and_logs_the_remaining_eligible_worktrees(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    extra = add_worktree(repo, tmp_path, "wt-merged2", "lane/merged2")
    backdate(extra)
    code = wp.main(["--apply", "--reviews", str(reviews), "--cap", "1"], root=repo)
    out = capsys.readouterr().out
    assert code == 0, out
    remaining = [p for p in (paths["merged"], extra) if p.is_dir()]
    assert len(remaining) == 1, "the cap removes exactly one eligible worktree"
    assert "CAPPED " in out and "over cap 1" in out
    assert "plan: 2 remove" in out
    assert "applied: 1 removed · 0 failed · 8 kept · 1 capped" in out


def test_apply_is_idempotent_after_the_first_prune(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    assert wp.main(["--apply", "--reviews", str(reviews)], root=repo) == 0
    capsys.readouterr()
    before = snapshot(repo, paths)
    assert wp.main(["--apply", "--reviews", str(reviews)], root=repo) == 0
    out = capsys.readouterr().out
    assert "plan: 0 remove" in out
    assert "applied: 0 removed · 0 failed" in out
    assert snapshot(repo, paths) == before


def test_prune_after_land_removes_merged_only_and_second_run_removes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, reviews, paths = make_fixture(tmp_path)
    code = wp.prune_after_land(repo, base_ref="HEAD", reviews_dir=reviews, cap=5)
    out = capsys.readouterr().out
    assert code == 0, out
    assert not paths["merged"].exists()
    assert paths["dirty"].is_dir() and paths["unmerged"].is_dir()
    assert paths["landed"].is_dir() and paths["locked"].is_dir()
    assert out.index("plan:") < out.index("REMOVED ")
    second = wp.prune_after_land(repo, base_ref="HEAD", reviews_dir=reviews, cap=5)
    out2 = capsys.readouterr().out
    assert second == 0
    assert "plan: 0 remove" in out2
    assert "applied: 0 removed · 0 failed" in out2


def test_the_freshest_reviews_dir_wins_over_a_stale_copy(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    main = tmp_path / "main"
    other = tmp_path / "other"
    for base, name, age in ((repo, "new", 0.0), (main, "old", 7200.0)):
        folder = base / "harness-local" / "agent-workflow" / "reviews"
        folder.mkdir(parents=True)
        verdict = folder / f"{name}.json"
        verdict.write_text("{}", encoding="utf-8")
        old = time.time() - age
        os.utime(verdict, (old, old))
    worktrees = (
        wp.Worktree(str(main), "abc", "main"),
        wp.Worktree(str(other), "abc", "lane/other"),
    )
    chosen = wp.resolve_reviews_dir(worktrees, repo, str(main))
    assert chosen == repo / "harness-local" / "agent-workflow" / "reviews"
