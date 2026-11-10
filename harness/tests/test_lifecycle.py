"""Lifecycle tests: resolve, recall window, capture validation, digest expiring."""

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TZ = UTC


def _run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        capture_output=True,
        text=True,
        cwd=root,
        timeout=60,
    )


@pytest.fixture()
def harness_repo(tmp_path: Path) -> Path:
    (tmp_path / "harness" / "bin").mkdir(parents=True)
    shutil.copytree(
        ROOT / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    assert _run(tmp_path, "task", "list").stdout == ""
    return tmp_path


def _write_harness_toml(root: Path, extra: str = "") -> None:
    (root / "harness" / "harness.toml").write_text(
        f"{extra}"
        f'[paths]\nrules = "{root}/rules"\n'
        f'digests = "{root}/digests"\ntasks = "{root}/tasks"\n'
        f'inbox = "{root}/inbox"\nstats = "{root}/stats"\ncorpus = "{root}/corpus"\n'
        f'promoted = "{root}/promoted.json"\n'
        '\n[verify]\nfast = "true"\n' + '\n[domains]\nvalues = ["frontend", "tooling", "ci"]\n'
    )


def _add_entry(root: Path, date: datetime, summary: str) -> None:
    inbox = root / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    path = inbox / f"{date.strftime('%Y-%m-%d')}.jsonl"
    record: dict[str, object] = {
        "ts": date.strftime("%Y-%m-%dT%H:%M:%S+00:00"),
        "task": "TASK-DK0099",
        "type": "lesson",
        "domain": "frontend",
        "summary": summary,
        "resolution": "r",
    }
    with path.open("a") as fh:
        fh.write(json.dumps(record) + "\n")


def test_resolve_excludes_from_recall(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)
    now = datetime.now(TZ).replace(microsecond=0)
    _add_entry(root, now, "a lesson to resolve")
    key = f"TASK-DK0099@{now.strftime('%Y-%m-%dT%H:%M:%S+00:00')}"

    proc = _run(root, "resolve", key)
    assert proc.returncode == 0, proc.stderr

    recall = _run(root, "recall", "--domain", "frontend")
    assert "a lesson to resolve" not in recall.stdout
    resolved = (root / "stats" / "resolved.jsonl").read_text()
    from uuid import UUID

    stable_key = json.loads(resolved)["key"]
    assert UUID(stable_key)
    assert _run(root, "resolve", key).returncode == 0
    assert (root / "stats" / "resolved.jsonl").read_text() == resolved


def test_resolve_rejects_unknown_key(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)
    (root / "inbox").mkdir()

    proc = _run(root, "resolve", "TASK-DK0099@1999-01-01T00:00:00+00:00")
    assert proc.returncode != 0
    assert "no inbox capture" in proc.stderr.lower()


def test_window_from_config(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root, "recall_window_days = 60\n")
    old = datetime.now(TZ) - timedelta(days=45)
    old = old.replace(hour=12, minute=0, second=0, microsecond=0)
    _add_entry(root, old, "old but still within a wide window")

    recall = _run(root, "recall", "--domain", "frontend")
    assert "old but still within a wide window" in recall.stdout


def test_window_default_excludes_old_entries(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)  # no recall_window_days: default 30
    old = datetime.now(TZ) - timedelta(days=45)
    old = old.replace(hour=12, minute=0, second=0, microsecond=0)
    _add_entry(root, old, "old entry beyond the default window")

    recall = _run(root, "recall", "--domain", "frontend")
    assert "old entry beyond the default window" not in recall.stdout


def test_digest_lists_expiring_soon(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)  # default window 30
    near = datetime.now(TZ) - timedelta(days=26)
    near = near.replace(hour=12, minute=0, second=0, microsecond=0)
    _add_entry(root, near, "lesson about to age out")

    digest = _run(root, "digest")
    assert "Expiring soon" in digest.stdout
    assert "lesson about to age out" in digest.stdout


def test_capture_rejects_unknown_domain(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)

    proc = _run(
        root,
        "capture",
        "--task",
        "TASK-DK0099",
        "--type",
        "lesson",
        "--domain",
        "harness",
        "--summary",
        "s",
        "--resolution",
        "r",
    )
    assert proc.returncode != 0
    assert "not in" in proc.stderr and "tooling" in proc.stderr


def test_capture_tooling_domain_accepted(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)

    proc = _run(
        root,
        "capture",
        "--task",
        "TASK-DK0099",
        "--type",
        "lesson",
        "--domain",
        "tooling",
        "--summary",
        "tooling lesson",
        "--resolution",
        "r",
    )
    assert proc.returncode == 0, proc.stderr
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    assert "tooling lesson" in (root / "inbox" / f"{today}.jsonl").read_text()


def test_capture_warns_on_bad_task_id(harness_repo: Path) -> None:
    root = harness_repo
    _write_harness_toml(root)

    proc = _run(
        root,
        "capture",
        "--task",
        "GARBAGE",
        "--type",
        "lesson",
        "--domain",
        "frontend",
        "--summary",
        "recorded anyway",
        "--resolution",
        "r",
    )
    assert proc.returncode == 0, proc.stderr
    assert "task id" in proc.stderr.lower()
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    assert "recorded anyway" in (root / "inbox" / f"{today}.jsonl").read_text()
