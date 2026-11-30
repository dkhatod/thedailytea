"""Namespaced task IDs: ``TASK-<initials><NNNN>``.

Why: ``TASK-NNNN`` was a local max-scan, so two people branching from the same
HEAD both minted ``TASK-0007``. Nobody saw the clash until merge, and by then
every ``capture --task TASK-0007`` and PR reference was ambiguous. A per-author
prefix removes the collision at the source instead of detecting it after the
fact.

The unambiguous case is kept working: a lone author whose IDs are all
``TASK-NNNN`` (the six that already exist) must still resolve. Migration is not
required, and the existing gate tests keep passing.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout.strip()


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _copy(src: Path, dest: Path) -> None:
    import shutil

    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest / src.name)


def _repo(tmp_path: Path, name: str = "Dhruv Khatod", email: str = "d@t") -> Path:
    """A harness repo whose git identity is set, as a real clone would be."""
    for d in ("harness/bin", "harness/memory/rules", "harness/tasks"):
        (tmp_path / d).mkdir(parents=True)
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    assert _run(tmp_path, "task", "list").stdout == ""
    _copy(REPO / "harness" / "harness.toml", tmp_path / "harness")
    _copy(REPO / "harness" / "tasks" / "TEMPLATE.md", tmp_path / "harness" / "tasks")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", name)
    _git(tmp_path, "config", "user.email", email)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


@pytest.mark.parametrize("fallback", [False, True], ids=["tracked", "fallback"])
def test_new_task_prompts_proportional_evidence_before_plan(tmp_path: Path, fallback: bool) -> None:
    repo = _repo(tmp_path)
    if fallback:
        (repo / "harness/tasks/TEMPLATE.md").unlink()
    result = _run(repo, "task", "new", "--title", "evidence")
    assert result.returncode == 0, result.stderr
    task = next((repo / "harness/tasks/active").glob("TASK-*.md")).read_text()
    assert task.index("## Evidence plan\n") < task.index("## Plan\n")
    evidence = task.split("## Evidence plan\n", 1)[1].split("\n## Plan", 1)[0]
    assert "evidence-discipline" in evidence
    assert "proportional" in evidence
    assert "mechanical" in evidence
    assert "Consumer and outcome" in evidence
    assert "Plausible failure" in evidence
    assert "Falsifier" in evidence


# ---------- initial derivation ----------


def test_new_task_id_is_namespaced_by_author(tmp_path: Path) -> None:
    repo = _repo(tmp_path, name="Dhruv Khatod")
    r = _run(repo, "task", "new", "--title", "wire the ingester")
    assert r.returncode == 0, r.stderr
    created = [p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md")]
    assert created == ["TASK-DK0001-wire-the-ingester.md"], created


def test_initials_ignore_leading_git_config_noise(tmp_path: Path) -> None:
    """A three-part name takes the first and last token, not the middle one."""
    repo = _repo(tmp_path, name="Ana Maria Silva")
    _run(repo, "task", "new", "--title", "t")
    created = [p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md")]
    assert created == ["TASK-AS0001-t.md"], created


def test_counter_is_per_author_not_global(tmp_path: Path) -> None:
    """Two authors on one clone never collide, which was the whole point."""
    repo = _repo(tmp_path, name="Dhruv Khatod")
    _run(repo, "task", "new", "--title", "first")
    # Same repo, different identity, as if two people shared a checkout.
    _git(repo, "config", "user.name", "Bea Chen")
    r = _run(repo, "task", "new", "--title", "second")
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md"))
    assert names == ["TASK-BC0001-second.md", "TASK-DK0001-first.md"], names


def test_counter_increments_within_one_author(tmp_path: Path) -> None:
    repo = _repo(tmp_path, name="Dhruv Khatod")
    _run(repo, "task", "new", "--title", "one")
    _run(repo, "task", "new", "--title", "two")
    names = sorted(p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md"))
    assert names == ["TASK-DK0001-one.md", "TASK-DK0002-two.md"], names


def test_author_with_unusable_name_fails_loudly(tmp_path: Path) -> None:
    """No identity is an error, not a silent fallback to a shared namespace."""
    repo = _repo(tmp_path, name="", email="")
    r = _run(repo, "task", "new", "--title", "t")
    assert r.returncode != 0
    assert "user.name" in r.stderr
    assert list((repo / "harness/tasks/active").glob("TASK-*.md")) == []


# ---------- owner is derived, not left blank ----------


def test_owner_is_filled_from_git_name(tmp_path: Path) -> None:
    repo = _repo(tmp_path, name="Dhruv Khatod", email="d@example.com")
    r = _run(repo, "task", "new", "--title", "t")
    assert r.returncode == 0, r.stderr
    f = next((repo / "harness/tasks/active").glob("TASK-DK0001-*.md"))
    text = f.read_text()
    assert 'owner: "Dhruv Khatod"' in text
    assert 'owner: ""' not in text


# ---------- backward compatibility ----------


@pytest.mark.parametrize("tid", ["TASK-0001", "TASK-DK0007"])
def test_explicit_legacy_and_namespaced_ids_both_accepted(tmp_path: Path, tid: str) -> None:
    """The six existing TASK-NNNN files must keep resolving. No migration."""
    repo = _repo(tmp_path)
    r = _run(repo, "task", "new", "--id", tid, "--title", "t")
    assert r.returncode == 0, r.stderr
    assert _run(repo, "task", "show", tid).returncode == 0


def test_legacy_id_does_not_break_lookup(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "harness/tasks/active").mkdir(parents=True, exist_ok=True)
    (repo / "harness/tasks/active/TASK-0001-foundation.md").write_text(
        '---\nid: TASK-0001\ntitle: "old"\n---\n'
    )
    r = _run(repo, "task", "show", "TASK-0001")
    assert r.returncode == 0, r.stderr
    assert "old" in r.stdout


def test_rejects_malformed_id(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    r = _run(repo, "task", "new", "--id", "TASK-nope", "--title", "t")
    assert r.returncode != 0
    assert "TASK-" in r.stderr


# ---------- duplicate detection is still worth having ----------


def test_duplicate_id_is_refused(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    assert _run(repo, "task", "new", "--id", "TASK-0001", "--title", "a").returncode == 0
    r = _run(repo, "task", "new", "--id", "TASK-0001", "--title", "b")
    assert r.returncode != 0
    assert "already exists" in r.stderr


# ---------- ids from other worktrees and branches ----------


def test_new_id_skips_untracked_ids_in_another_worktree(tmp_path: Path) -> None:
    """A sibling worktree's untracked task files must reserve their numbers."""
    repo = _repo(tmp_path)
    other = tmp_path.parent / f"{tmp_path.name}-worktree"
    _git(repo, "worktree", "add", "-q", str(other), "-b", "squatter")
    (other / "harness/tasks/active").mkdir(parents=True, exist_ok=True)
    (other / "harness/tasks/done").mkdir(parents=True, exist_ok=True)
    (other / "harness/tasks/active/TASK-DK0001-elsewhere.md").write_text("active\n")
    (other / "harness/tasks/done/TASK-DK0005-retired.md").write_text("done\n")

    r = _run(repo, "task", "new", "--title", "fresh")
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md"))
    assert names == ["TASK-DK0006-fresh.md"], names


def test_new_id_skips_ids_committed_on_a_branch_without_a_worktree(tmp_path: Path) -> None:
    """A committed id on a local branch reserves it even with no worktree checked out."""
    repo = _repo(tmp_path)
    other = tmp_path.parent / f"{tmp_path.name}-branch"
    _git(repo, "worktree", "add", "-q", str(other), "-b", "elsewhere")
    (other / "harness/tasks/active").mkdir(parents=True, exist_ok=True)
    squatter = other / "harness/tasks/active/TASK-DK0007-elsewhere.md"
    squatter.write_text("id: TASK-DK0007\n")
    _git(other, "add", "harness/tasks/active/TASK-DK0007-elsewhere.md")
    _git(other, "commit", "-q", "-m", "reserve the id")
    _git(repo, "worktree", "remove", "--force", str(other))

    r = _run(repo, "task", "new", "--title", "fresh")
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md"))
    assert names == ["TASK-DK0008-fresh.md"], names

    clash = _run(repo, "task", "new", "--id", "TASK-DK0007", "--title", "clash")
    assert clash.returncode != 0
    assert "already exists" in clash.stderr


def test_branch_ids_are_read_from_every_branch_not_only_the_first(tmp_path: Path) -> None:
    """`git ls-tree` takes one tree-ish; a branch sorting after the first must still count."""
    repo = _repo(tmp_path)
    other = tmp_path.parent / f"{tmp_path.name}-late"
    _git(repo, "worktree", "add", "-q", str(other), "-b", "zzz-late-branch")
    (other / "harness/tasks/active").mkdir(parents=True, exist_ok=True)
    (other / "harness/tasks/active/TASK-DK0009-late.md").write_text("id: TASK-DK0009\n")
    _git(other, "add", "harness/tasks/active/TASK-DK0009-late.md")
    _git(other, "commit", "-q", "-m", "reserve on a late branch")
    _git(repo, "worktree", "remove", "--force", str(other))

    r = _run(repo, "task", "new", "--title", "fresh")
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (repo / "harness/tasks/active").glob("TASK-*.md"))
    assert names == ["TASK-DK0010-fresh.md"], names
