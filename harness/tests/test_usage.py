"""Usage tracking: recall imprints and explicit `harness use` count toward
promotion significance, surfaced in `promote list` and `promotion_evidence`."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _copy(src: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest / src.name)


def _capture(repo: Path, task: str, summary: str, tags: str = "", domain: str = "frontend") -> None:
    args = [
        "capture",
        "--task",
        task,
        "--type",
        "failure",
        "--domain",
        domain,
        "--summary",
        summary,
    ]
    if tags:
        args += ["--tags", tags]
    r = _run(repo, *args)
    assert r.returncode == 0, r.stderr


def _key(repo: Path, summary: str) -> str:
    out = _run(repo, "promote", "list").stdout
    return next(ln for ln in out.splitlines() if summary in ln)[2:].split()[0]


@pytest.fixture()
def harness_repo(tmp_path: Path) -> Path:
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
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs/x.md").write_text("test evidence")
    return tmp_path


def _usage_events(repo: Path) -> list[dict]:
    p = repo / "harness-local" / "stats" / "usage.jsonl"
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def test_recall_imprints_returned_candidates(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "portable failure")
    r = _run(harness_repo, "recall", "--domain", "frontend")
    assert r.returncode == 0, r.stderr
    events = _usage_events(harness_repo)
    assert len(events) == 1
    assert events[0]["kind"] == "recall"
    key = _key(harness_repo, "portable failure")
    assert events[0]["keys"] == [key]


def test_recall_with_no_candidates_logs_nothing(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "plugins failure", domain="plugins")
    r = _run(harness_repo, "recall", "--domain", "frontend")
    assert r.returncode == 0, r.stderr
    assert _usage_events(harness_repo) == []


def test_use_records_application_and_rejects_unknown_key(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "handy failure")
    key = _key(harness_repo, "handy failure")
    r = _run(harness_repo, "use", key)
    assert r.returncode == 0, r.stderr
    events = _usage_events(harness_repo)
    assert len(events) == 1
    assert events[0]["kind"] == "use"
    assert events[0]["key"] == key
    r = _run(harness_repo, "use", "TASK-9999@1970-01-01T00:00:00")
    assert r.returncode != 0


def test_promote_list_shows_and_sorts_by_usage(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "well-used failure")
    _capture(harness_repo, "TASK-0002", "repeated but unused failure")
    _capture(harness_repo, "TASK-0003", "repeated but unused failure")
    used_key = _key(harness_repo, "well-used failure")
    assert _run(harness_repo, "use", used_key).returncode == 0
    assert _run(harness_repo, "use", used_key).returncode == 0
    out = _run(harness_repo, "promote", "list").stdout
    used = next(ln for ln in out.splitlines() if "well-used" in ln)
    repeated = next(ln for ln in out.splitlines() if "repeated" in ln)
    assert "2 uses" in used
    assert "\u00d72" in repeated
    # a used candidate outranks a merely recurring one
    assert out.index("well-used") < out.index("repeated")


def test_recall_shows_use_command_for_candidates(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "feedback failure")
    out = _run(harness_repo, "recall", "--domain", "frontend").stdout
    assert "harness use " in out


def test_accept_stores_usage_in_evidence(harness_repo: Path) -> None:
    _capture(harness_repo, "TASK-0001", "evidenced failure")
    key = _key(harness_repo, "evidenced failure")
    assert _run(harness_repo, "use", key).returncode == 0
    _run(harness_repo, "recall", "--domain", "frontend")
    r = _run(harness_repo, "promote", "accept", key, "--refs", "docs/x.md")
    assert r.returncode == 0, r.stderr
    rule = next((harness_repo / "harness/memory/rules").glob("RULE-*.json"))
    evidence = json.loads(rule.read_text())["promotion_evidence"]
    assert evidence["uses"] == 1
    assert evidence["recalls"] == 1
