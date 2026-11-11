"""`harness task done`: the author closes the task at PR creation, so the
reviewer never has to touch the branch. Rework moves the file back with a
plain `task update --status IN_PROGRESS`."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        capture_output=True,
        text=True,
        cwd=root,
        timeout=60,
    )


TASK_MD = """---
id: TASK-DK0099
title: "t"
owner: "Dhruv Khatod"
branch: "feat/t"
base: "abc"
status: {status}
subproject: "harness"
depends_on: []
created: "2026-10-17"
updated: "2026-10-17"
---

## Goal

g

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**
"""


@pytest.fixture()
def task_repo(tmp_path: Path) -> Path:
    (tmp_path / "harness" / "bin").mkdir(parents=True)
    (tmp_path / "tasks" / "active").mkdir(parents=True)
    shutil.copytree(
        ROOT / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (tmp_path / "harness" / "harness.toml").write_text(
        f'[paths]\nrules = "{tmp_path}/rules"\ndigests = "{tmp_path}/digests"\n'
        f'tasks = "{tmp_path}/tasks"\ninbox = "{tmp_path}/inbox"\n'
        f'stats = "{tmp_path}/stats"\ncorpus = "{tmp_path}/corpus"\n'
        f'promoted = "{tmp_path}/promoted.json"\n'
        '\n[verify]\nfast = "true"\n'
        '\n[domains]\nvalues = ["frontend"]\n'
    )
    # ROOT comes from the harness's own location: prove it is this repo.
    assert _run(tmp_path, "task", "list").stdout == ""
    return tmp_path


def _write_task(root: Path, status: str) -> Path:
    f = root / "tasks" / "active" / "TASK-DK0099-demo.md"
    f.write_text(TASK_MD.format(status=status))
    return f


def test_done_moves_file_and_sets_status(task_repo: Path) -> None:
    _write_task(task_repo, "READY_FOR_REVIEW")
    proc = _run(task_repo, "task", "done", "TASK-DK0099", "--pr", "https://pr.example/1")
    assert proc.returncode == 0, proc.stderr
    done = task_repo / "tasks" / "done" / "TASK-DK0099-demo.md"
    assert done.exists()
    assert not (task_repo / "tasks" / "active" / "TASK-DK0099-demo.md").exists()
    text = done.read_text()
    assert "status: DONE" in text
    assert "- **PR:** https://pr.example/1" in text


def test_done_refuses_not_ready(task_repo: Path) -> None:
    f = _write_task(task_repo, "IN_PROGRESS")
    proc = _run(task_repo, "task", "done", "TASK-DK0099")
    assert proc.returncode != 0
    assert "READY_FOR_REVIEW" in proc.stderr
    assert f.exists()  # still in active/


def test_done_is_idempotent(task_repo: Path) -> None:
    _write_task(task_repo, "READY_FOR_REVIEW")
    assert _run(task_repo, "task", "done", "TASK-DK0099").returncode == 0
    proc = _run(task_repo, "task", "done", "TASK-DK0099")
    assert proc.returncode == 0, proc.stderr
    assert len(list((task_repo / "tasks" / "done").glob("TASK-DK0099-*.md"))) == 1


def test_update_reopens_moves_file_back(task_repo: Path) -> None:
    _write_task(task_repo, "READY_FOR_REVIEW")
    assert _run(task_repo, "task", "done", "TASK-DK0099").returncode == 0
    proc = _run(task_repo, "task", "update", "TASK-DK0099", "--status", "IN_PROGRESS")
    assert proc.returncode == 0, proc.stderr
    active_file = task_repo / "tasks" / "active" / "TASK-DK0099-demo.md"
    assert active_file.exists()
    assert not (task_repo / "tasks" / "done" / "TASK-DK0099-demo.md").exists()
    assert "status: IN_PROGRESS" in active_file.read_text()
