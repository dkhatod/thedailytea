"""Gate behaviour: seam touches require a recall record or a passing sensor.

The harness resolves ``ROOT`` from its own file location, so each test builds
a fixture repository with a copy of the real script and config, then drives
the CLI through subprocess. This tests the real entry point, not a reimport.
"""

from __future__ import annotations

import json
import re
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


def _origin_remote(repo: Path, bare: Path) -> None:
    """Point the fixture at a bare origin so `origin/main...HEAD` works.

    Loose check mode scans `origin/main...HEAD`; production (CI and a pushed
    main) always has that base, so the fixture must too.
    """
    subprocess.run(["git", "init", "-q", "-b", "main", "--bare", str(bare)], check=True)
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "push", "-q", "origin", "main")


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


@pytest.fixture()
def harness_repo(tmp_path: Path) -> Path:
    """A git repo with the harness, config, template and a pushed base."""
    for d in ("harness/bin", "harness/memory/rules", "harness/tasks"):
        (tmp_path / d).mkdir(parents=True)
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    # ROOT comes from the harness's own location: prove it is this repo.
    assert _run(tmp_path, "task", "list").stdout == ""
    _copy(REPO / "harness" / "harness.toml", tmp_path / "harness")
    _copy(REPO / "harness" / "tasks" / "TEMPLATE.md", tmp_path / "harness" / "tasks")
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-m", "base")
    _origin_remote(tmp_path, tmp_path / "origin.git")
    return tmp_path


# A framed task: the seam gate is not the first question a task answers. The
# Definition gate (harness/tests/test_definition_gate.py) refuses a gate status
# while any field is a placeholder, so this fixture answers them.
_DEFINITION = {
    "Assumptions and readings": "Reading: the seam rule under test. No ambiguity.",
    "Questions asked": "none needed — one reasonable approach",
    "Beyond the ask": "Not a product change: a harness fixture.",
    "Raw material": "harness/harness.toml and the rule files.",
    "Method and tools": "subprocess against the real entry point.",
    "Independent proof": "The gate's exit code, not its log line.",
    "Rewritten ask": "Prove the seam gate's behaviour with the real CLI.",
}


def _answer_definition(repo: Path, tid: str) -> None:
    f = next(repo.glob(f"harness/tasks/active/{tid}-*.md"))
    text = f.read_text()
    for field, value in _DEFINITION.items():
        text = re.sub(
            rf"^- \*\*{re.escape(field)}:\*\*.*?(?=^- \*\*|\n\n)",
            f"- **{field}:** {value}\n",
            text,
            flags=re.S | re.M,
        )
    f.write_text(text)


def _make_task(repo: Path) -> str:
    r = _run(repo, "task", "new", "--id", "TASK-0001", "--title", "t")
    assert r.returncode == 0, r.stderr
    _answer_definition(repo, "TASK-0001")
    return "TASK-0001"


def _touch_seam(repo: Path) -> None:
    p = repo / "backend" / "app" / "plugins" / "foo.py"
    p.parent.mkdir(parents=True)
    p.write_text("# seam file\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "touch seam")


def test_task_new_records_base_commit(harness_repo: Path) -> None:
    _make_task(harness_repo)
    f = next(harness_repo.glob("harness/tasks/active/TASK-0001-*.md"))
    base = _git(harness_repo, "rev-parse", "HEAD")
    assert f'base: "{base}"' in f.read_text()


def test_task_new_can_pin_a_base_other_than_head(harness_repo: Path) -> None:
    """A lane can frame a task at its own pin even from the shared checkout."""
    pinned = _git(harness_repo, "rev-parse", "HEAD")
    (harness_repo / "README.md").write_text("next commit\n")
    _git(harness_repo, "add", "README.md")
    _git(harness_repo, "commit", "-m", "next")
    assert _git(harness_repo, "rev-parse", "HEAD") != pinned

    result = _run(
        harness_repo,
        "task",
        "new",
        "--id",
        "TASK-0002",
        "--title",
        "pinned",
        "--base",
        pinned[:12],
    )
    assert result.returncode == 0, result.stderr
    task_file = next(harness_repo.glob("harness/tasks/active/TASK-0002-*.md"))
    assert f'base: "{pinned}"' in task_file.read_text()


def test_task_new_refuses_an_unknown_base(harness_repo: Path) -> None:
    result = _run(harness_repo, "task", "new", "--id", "TASK-0002", "--base", "deadbeefdeadbeef")
    assert result.returncode == 2
    assert "--base" in result.stderr
    assert list(harness_repo.glob("harness/tasks/active/TASK-0002-*.md")) == []


def test_seam_without_recall_fails(harness_repo: Path) -> None:
    tid = _make_task(harness_repo)
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check", "--task", tid, "--fail-on-seam")
    assert r.returncode == 1
    assert "plugins" in r.stderr


def test_seam_with_recall_passes(harness_repo: Path) -> None:
    tid = _make_task(harness_repo)
    _touch_seam(harness_repo)
    r = _run(harness_repo, "recall", "--domain", "plugins", "--for", tid)
    assert r.returncode == 0, r.stderr
    f = next(harness_repo.glob("harness/tasks/active/TASK-0001-*.md"))
    text = f.read_text()
    assert "## Recall" in text and "plugins" in text.split("## Recall")[1]
    assert _run(harness_repo, "check", "--task", tid, "--fail-on-seam").returncode == 0


def test_recall_for_is_idempotent(harness_repo: Path) -> None:
    tid = _make_task(harness_repo)
    _run(harness_repo, "recall", "--domain", "plugins", "--for", tid)
    _run(harness_repo, "recall", "--domain", "plugins", "--for", tid)
    f = next(harness_repo.glob("harness/tasks/active/TASK-0001-*.md"))
    lines = [
        ln for ln in f.read_text().splitlines() if ln.strip().startswith("###") and "plugins" in ln
    ]
    assert len(lines) == 1


def test_sensor_satisfies_domain_without_recall(harness_repo: Path) -> None:
    rule = {
        "id": "RULE-001",
        "domain": "plugins",
        "subproject": "",
        "tags": [],
        "rule": "x",
        "rationale": "",
        "source_refs": ["docs/x.md"],
        "status": "active",
        "supersedes": None,
        "sensor": {"command": "true", "expect": 0},
        "added": "2026-10-08",
        "added_by": "t",
    }
    (harness_repo / "harness" / "memory" / "rules" / "RULE-001-x.json").write_text(json.dumps(rule))
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check", "--fail-on-seam")
    assert r.returncode == 0, r.stderr


def test_failing_sensor_fails_gate(harness_repo: Path) -> None:
    rule = {
        "id": "RULE-001",
        "domain": "plugins",
        "subproject": "",
        "tags": [],
        "rule": "x",
        "rationale": "",
        "source_refs": ["docs/x.md"],
        "status": "active",
        "supersedes": None,
        "sensor": {"command": "false", "expect": 0},
        "added": "2026-10-08",
        "added_by": "t",
    }
    (harness_repo / "harness" / "memory" / "rules" / "RULE-001-x.json").write_text(json.dumps(rule))
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check", "--fail-on-seam")
    assert r.returncode == 1
    assert "sensor" in r.stderr


def test_loose_mode_accepts_record_in_any_active_task(harness_repo: Path) -> None:
    _make_task(harness_repo)
    _touch_seam(harness_repo)
    _run(harness_repo, "recall", "--domain", "plugins", "--for", "TASK-0001")
    r = _run(harness_repo, "check", "--fail-on-seam")
    assert r.returncode == 0, r.stderr


def test_no_seam_touch_passes(harness_repo: Path) -> None:
    _make_task(harness_repo)
    r = _run(harness_repo, "check", "--task", "TASK-0001", "--fail-on-seam")
    assert r.returncode == 0


def test_advisory_mode_never_fails(harness_repo: Path) -> None:
    _make_task(harness_repo)
    _touch_seam(harness_repo)
    r = _run(harness_repo, "check")
    assert r.returncode == 0
    assert "seam touches detected" in r.stderr


@pytest.mark.parametrize("configured", [None, "", "false", "true"])
def test_docs_gate_selection_and_failure_preserves_status(
    harness_repo: Path, configured: str | None
) -> None:
    tid = _make_task(harness_repo)
    config = harness_repo / "harness/harness.toml"
    text = config.read_text()
    text = text.replace('docs          = "make verify-docs"\n', "")
    if configured is not None:
        text = text.replace("[verify]", f'[verify]\ndocs = "{configured}"')
    config.write_text(text)
    task = next(harness_repo.glob("harness/tasks/active/TASK-0001-*.md"))
    before = task.read_text()
    result = _run(
        harness_repo, "task", "update", tid, "--status", "READY_FOR_REVIEW", "--docs-only"
    )
    if configured == "true":
        assert result.returncode == 0
        assert "docs" in result.stderr and "true" in result.stderr
        assert "status: READY_FOR_REVIEW" in task.read_text()
    else:
        assert result.returncode != 0
        assert task.read_text() == before
        assert "docs" in result.stderr.lower()


def test_docs_and_full_are_mutually_exclusive(harness_repo: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "harness/bin/harness.py",
            "task",
            "update",
            "TASK-0001",
            "--full",
            "--docs-only",
        ],
        cwd=harness_repo,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "not allowed" in result.stderr
