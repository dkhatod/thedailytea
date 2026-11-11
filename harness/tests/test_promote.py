"""Part C defect fixes: promotion types, refs, promoted.json, stale rules."""

from __future__ import annotations

import json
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
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest / src.name)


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
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-m", "base")
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs/x.md").write_text("test evidence")
    return tmp_path


def test_failure_and_success_are_promotable(harness_repo: Path) -> None:
    for t in ("failure", "success"):
        r = _run(
            harness_repo,
            "capture",
            "--task",
            "TASK-0001",
            "--type",
            t,
            "--domain",
            "plugins",
            "--summary",
            f"a {t} happened",
        )
        assert r.returncode == 0, r.stderr
    r = _run(harness_repo, "promote", "list")
    assert r.returncode == 0
    assert "a failure happened" in r.stdout
    assert "a success happened" in r.stdout


def test_accept_requires_refs(harness_repo: Path) -> None:
    r = _run(
        harness_repo,
        "capture",
        "--task",
        "TASK-0001",
        "--type",
        "lesson",
        "--domain",
        "plugins",
        "--summary",
        "a lesson happened",
    )
    assert r.returncode == 0, r.stderr
    out = _run(harness_repo, "promote", "list").stdout
    key = next(ln for ln in out.splitlines() if ln.startswith("- "))[2:].split()[0]
    r = _run(harness_repo, "promote", "accept", key)
    assert r.returncode != 0  # --refs required
    # --by is explicit: the accept is attributed to a person, and a machine with
    # no git identity (a CI runner) must not record an empty author.
    r = _run(harness_repo, "promote", "accept", key, "--refs", "docs/x.md", "--by", "Test Agent")
    assert r.returncode == 0, r.stderr
    rule = next((harness_repo / "harness/memory/rules").glob("RULE-*.json"))
    assert json.loads(rule.read_text())["source_refs"] == ["docs/x.md"]


def test_list_shows_occurrence_counts_and_sorts(harness_repo: Path) -> None:
    for task, summary in (
        ("TASK-0001", "repeated failure"),
        ("TASK-0002", "one-off failure"),
        ("TASK-0003", "repeated failure"),
    ):
        r = _run(
            harness_repo,
            "capture",
            "--task",
            task,
            "--type",
            "failure",
            "--domain",
            "plugins",
            "--summary",
            summary,
        )
        assert r.returncode == 0, r.stderr
    out = _run(harness_repo, "promote", "list").stdout
    repeated = next(ln for ln in out.splitlines() if "repeated failure" in ln)
    one_off = next(ln for ln in out.splitlines() if "one-off failure" in ln)
    assert "\u00d72" in repeated
    assert "\u00d71" in one_off
    # high-impact candidates sort first
    assert out.index("repeated failure") < out.index("one-off failure")
    # accept keeps recording the count in the rule's promotion evidence
    key = repeated[2:].split()[0]
    # --by is explicit: the accept is attributed to a person, and a machine with
    # no git identity (a CI runner) must not record an empty author.
    r = _run(harness_repo, "promote", "accept", key, "--refs", "docs/x.md", "--by", "Test Agent")
    assert r.returncode == 0, r.stderr
    rule = next((harness_repo / "harness/memory/rules").glob("RULE-*.json"))
    assert json.loads(rule.read_text())["promotion_evidence"]["occurrences"] == 2


def test_notes_are_not_promotable(harness_repo: Path) -> None:
    _run(
        harness_repo,
        "capture",
        "--task",
        "TASK-0001",
        "--type",
        "note",
        "--domain",
        "plugins",
        "--summary",
        "just a note",
    )
    r = _run(harness_repo, "promote", "list")
    assert "just a note" not in r.stdout


def test_stale_flag_and_permanent(harness_repo: Path) -> None:
    base = {
        "domain": "plugins",
        "subproject": "",
        "tags": [],
        "rule": "r",
        "rationale": "",
        "source_refs": ["docs/x.md"],
        "status": "active",
        "supersedes": None,
        "added": "2025-01-01",
        "added_by": "t",
    }
    stale = dict(base, id="RULE-001")
    permanent = dict(base, id="RULE-002", permanent=True)
    rd = harness_repo / "harness" / "memory" / "rules"
    (rd / "RULE-001-a.json").write_text(json.dumps(stale))
    (rd / "RULE-002-b.json").write_text(json.dumps(permanent))
    out = _run(harness_repo, "rules").stdout
    stale_line = next(ln for ln in out.splitlines() if "RULE-001" in ln)
    perm_line = next(ln for ln in out.splitlines() if "RULE-002" in ln)
    assert "stale" in stale_line
    assert "stale" not in perm_line


def test_promoted_json_committed() -> None:
    """The promoted set is committed and shaped for idempotent re-promotion."""
    p = REPO / "harness" / "memory" / "promoted.json"
    assert p.exists()
    data = json.loads(p.read_text())
    assert isinstance(data.get("promoted"), list)
    for entry in data["promoted"]:
        # Keyed by (task, ts): re-promotion is idempotent only if both are present.
        assert {"task", "ts"} <= set(entry)


def test_digest_recurring_and_grouping(harness_repo) -> None:
    """Digest dedupes by summary, flags recurring, groups singles by domain."""
    from datetime import UTC, datetime

    inbox = harness_repo / "harness-local" / "inbox"
    inbox.mkdir(parents=True)
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    entries = [
        {
            "ts": f"{today}T08:00:00Z",
            "task": "TASK-AAA0001",
            "type": "failure",
            "domain": "ci",
            "tags": [],
            "summary": "broken thing broke",
            "resolution": "fixed",
            "promoted": False,
        },
        {
            "ts": f"{today}T09:00:00Z",
            "task": "TASK-BBB0002",
            "type": "failure",
            "domain": "ci",
            "tags": [],
            "summary": "broken thing broke",
            "resolution": "fixed again",
            "promoted": False,
        },
        {
            "ts": f"{today}T10:00:00Z",
            "task": "TASK-AAA0001",
            "type": "lesson",
            "domain": "docs",
            "tags": [],
            "summary": "one-off insight",
            "resolution": "",
            "promoted": False,
        },
    ]
    (inbox / f"{today}.jsonl").write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    r = _run(harness_repo, "digest")
    assert r.returncode == 0
    out = r.stdout
    assert "## Recurring" in out
    assert "\u00d72" in out
    # Recurring summary appears exactly once (deduped), in the recurring section.
    assert out.count("broken thing broke") == 1
    # Singles group under their domain header; the all-recurring domain gets none.
    assert "### docs (1 captures)" in out
    assert "one-off insight" in out
    assert "### ci" not in out


def test_issue_tag_counts_across_wordings(harness_repo) -> None:
    """The issue: tag is the count key, so same-issue captures merge regardless of wording."""
    for task, summary, tag in (
        ("TASK-0001", "psql refuses drop in a txn", "issue:psql-txn"),
        ("TASK-0002", "DROP DATABASE failed in transaction block", "issue:psql-txn"),
        ("TASK-0003", "unrelated one-off", None),
    ):
        args = [
            "capture",
            "--task",
            task,
            "--type",
            "failure",
            "--domain",
            "ci",
            "--summary",
            summary,
        ]
        if tag:
            args += ["--tags", tag]
        r = _run(harness_repo, *args)
        assert r.returncode == 0, r.stderr
    out = _run(harness_repo, "promote", "list").stdout
    for s in ("psql refuses drop in a txn", "DROP DATABASE failed in transaction block"):
        line = next(ln for ln in out.splitlines() if s in ln)
        assert "\u00d72" in line
    # digest shows the issue once, with the merged count
    d = _run(harness_repo, "digest").stdout
    lines = [ln for ln in d.splitlines() if "psql" in ln or "DROP DATABASE" in ln]
    assert len(lines) == 1 and "\u00d72" in lines[0]
    # accept records the merged count in the rule evidence
    key = next(ln for ln in out.splitlines() if "psql refuses" in ln)[2:].split()[0]
    # --by is explicit: the accept is attributed to a person, and a machine with
    # no git identity (a CI runner) must not record an empty author.
    r = _run(harness_repo, "promote", "accept", key, "--refs", "docs/x.md", "--by", "Test Agent")
    assert r.returncode == 0, r.stderr
    rule = next((harness_repo / "harness" / "memory" / "rules").glob("RULE-*.json"))
    assert json.loads(rule.read_text())["promotion_evidence"]["occurrences"] == 2
