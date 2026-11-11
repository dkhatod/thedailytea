"""The Definition gate: a framed task cannot skip the asking.

`AGENTS.md` "Before you start" names five rules, and each owns a field in the
task's `## Definition`. A rule that only lives in prose gets skimmed, so the
harness treats an unanswered field the same way it treats a seam without a
recall record: the gate fails.

A `NOT_STARTED` task is exempt. It exists before its owner has answered, and a
placeholder is honest at that moment.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

ANSWERS = {
    "Assumptions and readings": "Reading: fix the one page. Rejected: rewrite the composer.",
    "Questions asked": "none needed — one reasonable approach",
    "Beyond the ask": "Add the vertical invariant, so the class cannot return.",
    "Raw material": "The stored edition's placement rows.",
    "Method and tools": "uv run pytest, one measurement per page.",
    "Independent proof": "The renderer at 100%, not the composer's own rows.",
    "Rewritten ask": "Close the page, then prove it with the renderer.",
}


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


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    for d in ("harness/bin", "harness/memory/rules", "harness/tasks"):
        (tmp_path / d).mkdir(parents=True)
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for rel in ("harness/harness.toml", "harness/tasks/TEMPLATE.md"):
        dest = tmp_path / rel
        dest.write_text((REPO / rel).read_text())
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-m", "base")
    return tmp_path


def _task(repo: Path, status: str, *, answered: bool) -> Path:
    r = _run(repo, "task", "new", "--id", "TASK-0001", "--title", "a page that ends full")
    assert r.returncode == 0, r.stderr
    path = next(repo.glob("harness/tasks/active/TASK-0001-*.md"))
    text = path.read_text().replace("status: NOT_STARTED", f"status: {status}")
    if answered:
        for field, value in ANSWERS.items():
            text = re.sub(
                rf"^- \*\*{re.escape(field)}:\*\*.*?(?=^- \*\*|\n\n)",
                f"- **{field}:** {value}\n",
                text,
                flags=re.S | re.M,
            )
    path.write_text(text)
    return path


def test_the_template_asks_every_field_the_gate_checks(repo: Path) -> None:
    template = (repo / "harness" / "tasks" / "TEMPLATE.md").read_text()
    for field in ANSWERS:
        assert f"- **{field}:**" in template


def test_a_started_task_with_placeholders_fails_check(repo: Path) -> None:
    _task(repo, "IN_PROGRESS", answered=False)
    r = _run(repo, "check")
    assert r.returncode == 1
    assert "Definition not answered" in r.stderr
    assert "Assumptions and readings" in r.stderr


def test_an_answered_task_passes_check(repo: Path) -> None:
    _task(repo, "IN_PROGRESS", answered=True)
    r = _run(repo, "check")
    assert r.returncode == 0, r.stderr


def test_a_new_task_is_exempt_until_work_starts(repo: Path) -> None:
    _task(repo, "NOT_STARTED", answered=False)
    r = _run(repo, "check")
    assert r.returncode == 0, r.stderr


def test_ready_for_review_refuses_an_unanswered_definition(repo: Path) -> None:
    path = _task(repo, "IN_PROGRESS", answered=False)
    r = _run(repo, "task", "update", "TASK-0001", "--status", "READY_FOR_REVIEW", "--skip-verify")
    assert r.returncode == 1
    assert "status NOT changed" in r.stderr
    assert "status: IN_PROGRESS" in path.read_text()


def test_ready_for_review_accepts_an_answered_definition(repo: Path) -> None:
    path = _task(repo, "IN_PROGRESS", answered=True)
    r = _run(repo, "task", "update", "TASK-0001", "--status", "READY_FOR_REVIEW", "--skip-verify")
    assert r.returncode == 0, r.stderr
    assert "status: READY_FOR_REVIEW" in path.read_text()


def test_a_named_task_check_stays_a_seam_question(repo: Path) -> None:
    """`check --task` answers "does this diff touch a seam", nothing else."""
    _task(repo, "IN_PROGRESS", answered=False)
    r = _run(repo, "check", "--task", "TASK-0001")
    assert r.returncode == 0, r.stderr
