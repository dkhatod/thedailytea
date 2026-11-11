"""Stable capture identity and editorial promotion regressions."""

from __future__ import annotations

import datetime
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import UUID

import pytest

REPO = Path(__file__).resolve().parents[2]


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.fixture()
def harness_repo(tmp_path):
    for directory in ("harness/bin", "harness/memory/rules", "harness/tasks"):
        (tmp_path / directory).mkdir(parents=True)
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    assert _run(tmp_path, "task", "list").stdout == ""
    shutil.copy(REPO / "harness/harness.toml", tmp_path / "harness")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test Reviewer")):
        subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True, timeout=60)
    return tmp_path


def seed(repo: Path, entries: list[dict]) -> Path:
    inbox = repo / "harness-local/inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    path = inbox / f"{datetime.datetime.now(datetime.UTC).date()}.jsonl"
    path.write_text("".join(json.dumps(e) + "\n" for e in entries))
    return path


def capture(summary: str, **kw) -> dict:
    return dict(
        ts=datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        task="TASK-DK0042",
        type="failure",
        domain="frontend",
        tags=[],
        summary=summary,
        resolution="original fix",
        **kw,
    )


def keys(repo: Path) -> list[str]:
    return [
        line[2:].split()[0]
        for line in _run(repo, "promote", "list").stdout.splitlines()
        if line.startswith("- ")
    ]


def refs(repo: Path) -> str:
    (repo / "proof.md").write_text("proof")
    return "proof.md#evidence"


def rules(repo: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in (repo / "harness/memory/rules").glob("*.json")]


def test_collision_selectors_and_independent_use_resolution(harness_repo):
    a = capture("SSR surface test")
    b = dict(a, summary="dead-module test")
    path = seed(harness_repo, [a, b])
    original = path.read_bytes()
    ids = keys(harness_repo)
    assert len(set(ids)) == 2
    assert all(UUID(key) for key in ids)
    alias = f"{a['task']}@{a['ts']}"
    for command in (("use",), ("resolve",), ("promote", "accept")):
        extra = ["--refs", refs(harness_repo)] if command[0] == "promote" else []
        result = _run(harness_repo, *command, alias, *extra)
        assert result.returncode != 0 and "ambiguous" in result.stderr
    assert not (harness_repo / "harness-local/stats").exists()
    assert _run(harness_repo, "use", ids[0]).returncode == 0
    assert _run(harness_repo, "resolve", ids[1]).returncode == 0
    out = _run(harness_repo, "promote", "list").stdout
    assert ids[0] in out and ids[1] not in out and "1 uses" in out
    assert path.read_bytes() == original


def test_editorial_dry_run_amend_and_idempotency(harness_repo):
    seed(harness_repo, [capture("SSR surface test")])
    key = keys(harness_repo)[0]
    args = [
        "promote",
        "accept",
        key,
        "--refs",
        refs(harness_repo),
        "--rule",
        "Test live surface",
        "--rationale",
        "Prevent dead tests",
        "--domain",
        "testing",
        "--tags",
        "surface,regression",
    ]
    result = _run(harness_repo, *args, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert not rules(harness_repo)
    assert not (harness_repo / "harness/memory/promoted.json").exists()
    assert _run(harness_repo, *args).returncode == 0
    rule = rules(harness_repo)[0]
    assert rule["rule"] == "Test live surface" and rule["domain"] == "testing"
    assert rule["tags"] == ["surface", "regression"]
    assert rule["evidence"][0]["summary"] == "SSR surface test"
    assert rule["evidence"][0]["id"] == key
    result = _run(
        harness_repo,
        "promote",
        "amend",
        rule["id"],
        "--rule",
        "New wording",
        "--domain",
        "tooling",
        "--refs",
        "proof.md",
        "--by",
        "Reviewer",
    )
    assert result.returncode == 0, result.stderr
    amended = rules(harness_repo)[0]
    assert amended["evidence"] == rule["evidence"]
    assert amended["promotion_evidence"] == rule["promotion_evidence"]
    assert amended["rule"] == "New wording"
    assert amended["added_by"] == "Reviewer"
    assert amended["source_refs"] == ["proof.md"]
    assert _run(harness_repo, *args).returncode == 0
    assert len(rules(harness_repo)) == 1


@pytest.mark.parametrize("rid,summary", [("RULE-005", "SSR"), ("RULE-006", "dead-module")])
def test_legacy_marker_uses_rule_evidence(harness_repo, rid, summary):
    a = capture("SSR")
    seed(harness_repo, [a, dict(a, summary="dead-module")])
    rd = harness_repo / "harness/memory/rules"
    (rd / f"{rid}-old.json").write_text(
        json.dumps({"id": rid, "evidence": [dict(a, summary=summary)]})
    )
    marker = harness_repo / "harness/memory/promoted.json"
    marker.write_text(json.dumps({"promoted": [{"task": a["task"], "ts": a["ts"], "rule": rid}]}))
    result = _run(harness_repo, "promote", "list")
    assert len(keys(harness_repo)) == 1
    assert summary not in result.stdout


def test_group_evidence_and_aggregate_usage(harness_repo):
    a = capture("first wording")
    a["tags"] = ["issue:ssr"]
    b = dict(a, summary="second wording", task="TASK-DK0043")
    seed(harness_repo, [a, b])
    ids = keys(harness_repo)
    for key in ids:
        assert _run(harness_repo, "use", key).returncode == 0
    result = _run(harness_repo, "promote", "accept", ids[0], "--refs", refs(harness_repo))
    assert result.returncode == 0, result.stderr
    rule = rules(harness_repo)[0]
    assert {e["id"] for e in rule["evidence"]} == set(ids)
    assert rule["promotion_evidence"]["occurrences"] == len(rule["evidence"]) == 2
    assert rule["promotion_evidence"]["uses"] == 2
    assert keys(harness_repo) == []
    assert _run(harness_repo, "promote", "accept", ids[1], "--refs", "proof.md").returncode == 0
    assert len(rules(harness_repo)) == 1


@pytest.mark.parametrize(
    "extra", [["--domain", "nonsense"], ["--refs", ""], ["--refs", "missing.md"]]
)
def test_invalid_editorial_input_no_writes(harness_repo, extra):
    seed(harness_repo, [capture("test")])
    result = _run(
        harness_repo,
        "promote",
        "accept",
        keys(harness_repo)[0],
        "--refs",
        refs(harness_repo),
        *extra,
    )
    assert result.returncode != 0
    assert not rules(harness_repo)


def test_corrupt_marker_is_not_overwritten(harness_repo):
    seed(harness_repo, [capture("test")])
    key = keys(harness_repo)[0]
    marker = harness_repo / "harness/memory/promoted.json"
    marker.write_text("{broken")
    result = _run(harness_repo, "promote", "accept", key, "--refs", refs(harness_repo))
    assert result.returncode != 0
    assert marker.read_text() == "{broken"
    assert not rules(harness_repo)


def test_ambiguous_historical_events_are_excluded(harness_repo):
    a = capture("SSR")
    seed(harness_repo, [a, dict(a, summary="dead-module")])
    stats = harness_repo / "harness-local/stats"
    stats.mkdir(parents=True)
    alias = f"{a['task']}@{a['ts']}"
    (stats / "usage.jsonl").write_text(json.dumps({"kind": "use", "key": alias}) + "\n")
    (stats / "resolved.jsonl").write_text(json.dumps({"key": alias}) + "\n")
    result = _run(harness_repo, "promote", "list")
    assert len(keys(harness_repo)) == 2
    assert "1 uses" not in result.stdout
    assert "ambiguous" in result.stderr


def test_views_share_window_and_success_pool(harness_repo):
    a = capture("recent success")
    a["type"] = "success"
    path = seed(harness_repo, [a])
    old = datetime.datetime.now(datetime.UTC).date() - datetime.timedelta(days=10)
    (path.parent / f"{old}.jsonl").write_text(
        json.dumps(dict(a, summary="old lesson", type="lesson")) + "\n"
    )
    for command in [("promote", "list"), ("digest",)]:
        result = _run(harness_repo, *command)
        assert "recent success" in result.stdout and "old lesson" not in result.stdout
        assert "old lesson" in _run(harness_repo, *command, "--all").stdout
        assert "old lesson" in _run(harness_repo, *command, "--days", "14").stdout
    assert "recent success" in _run(harness_repo, "recall").stdout


def test_new_capture_has_persisted_uuid(harness_repo):
    result = _run(
        harness_repo, "capture", "--task", "TASK-DK0051", "--domain", "tooling", "--summary", "new"
    )
    assert result.returncode == 0
    path = next((harness_repo / "harness-local/inbox").glob("*.jsonl"))
    assert UUID(json.loads(path.read_text())["id"])


def test_marker_write_failure_rolls_back_rule(harness_repo, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "reliability_harness", harness_repo / "harness/bin/harness.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seed(harness_repo, [capture("test")])
    key = keys(harness_repo)[0]
    marker = harness_repo / "harness/memory/promoted.json"
    marker.write_text('{"promoted": [], "retained": "history"}')
    before = marker.read_bytes()
    original = Path.write_text

    def fail_marker(self, *args, **kwargs):
        if self.name.startswith("promoted.json"):
            original(self, "partial write")
            raise OSError("marker unavailable")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_marker)
    monkeypatch.setattr(
        "sys.argv", ["harness", "promote", "accept", key, "--refs", refs(harness_repo)]
    )
    assert module.main() != 0
    assert not rules(harness_repo)
    assert marker.read_bytes() == before


def test_notes_do_not_inflate_lifetime_evidence(harness_repo):
    a = capture("same issue")
    seed(harness_repo, [a, dict(a, type="note", task="TASK-DK0043")])
    out = _run(harness_repo, "promote", "list").stdout
    assert "\u00d71" in out and "1 distinct tasks" in out


def test_newest_first_and_independent_tasks_before_occurrences(harness_repo):
    a = capture("old", ts_override="unused")
    a.pop("ts_override")
    a["ts"] = "2026-10-21T01:00:00Z"
    b = dict(a, summary="new", ts="2026-10-21T02:00:00Z")
    seed(harness_repo, [a, b])
    out = _run(harness_repo, "promote", "list").stdout
    assert out.index("new") < out.index("old")
    c = dict(a, summary="independent", task="TASK-DK0043")
    seed(
        harness_repo,
        [
            a,
            dict(a, ts="2026-10-21T03:00:00Z"),
            dict(a, ts="2026-10-21T04:00:00Z"),
            c,
            dict(c, task="TASK-DK0044"),
        ],
    )
    out = _run(harness_repo, "promote", "list").stdout
    assert out.index("independent") < out.index("old")


def test_unresolvable_legacy_marker_warns_without_suppression(harness_repo):
    a = capture("SSR")
    seed(harness_repo, [a, dict(a, summary="dead-module")])
    marker = harness_repo / "harness/memory/promoted.json"
    marker.write_text(
        json.dumps({"promoted": [{"task": a["task"], "ts": a["ts"], "rule": "RULE-099"}]})
    )
    result = _run(harness_repo, "promote", "list")
    assert len(keys(harness_repo)) == 2
    assert "cannot resolve" in result.stderr


def test_recall_exposes_identity_resolution_and_lifetime_stats(harness_repo):
    seed(harness_repo, [capture("SSR")])
    key = keys(harness_repo)[0]
    assert _run(harness_repo, "use", key).returncode == 0
    result = _run(harness_repo, "recall", "--format", "json")
    candidate = json.loads(result.stdout)[0]
    assert candidate["capture_id"] == key
    assert candidate["resolution"] == "original fix"
    assert candidate["lifetime"]["occurrences"] == 1
    assert candidate["uses"] == 1


def test_selected_collision_keeps_exact_metadata(harness_repo):
    a = capture("SSR surface behavior")
    b = dict(
        a,
        summary="dead-module deletion",
        domain="tooling",
        tags=["dead-code"],
        resolution="remove module",
        subproject="harness",
    )
    seed(harness_repo, [a, b])
    out = _run(harness_repo, "promote", "list").stdout
    key = next(line[2:].split()[0] for line in out.splitlines() if "dead-module" in line)
    result = _run(harness_repo, "promote", "accept", key, "--refs", refs(harness_repo))
    assert result.returncode == 0, result.stderr
    rule = rules(harness_repo)[0]
    assert rule["domain"] == b["domain"]
    assert rule["tags"] == b["tags"]
    assert rule["subproject"] == b["subproject"]
    assert rule["rule"] == b["summary"]
    assert rule["rationale"] == b["resolution"]
    assert rule["evidence"] == [dict(b, id=key)]
    assert "SSR surface behavior" in _run(harness_repo, "promote", "list").stdout


def test_newest_sort_uses_instant_not_timezone_spelling(harness_repo):
    a = capture("earlier instant")
    a["ts"] = "2026-10-21T04:00:00+04:00"
    b = dict(a, summary="later instant", ts="2026-10-21T01:00:00Z")
    seed(harness_repo, [a, b])
    out = _run(harness_repo, "promote", "list").stdout
    assert out.index("later instant") < out.index("earlier instant")


def load_cli(repo):
    spec = importlib.util.spec_from_file_location(
        "snapshot_harness", repo / "harness/bin/harness.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("command", [("promote", "list"), ("digest",), ("recall",)])
def test_ambiguous_alias_warns_once_per_command(harness_repo, command):
    a = capture("SSR")
    seed(harness_repo, [a, dict(a, summary="dead-module"), dict(a, summary="third")])
    alias = f"{a['task']}@{a['ts']}"
    stats = harness_repo / "harness-local/stats"
    stats.mkdir(parents=True)
    events = [{"kind": "recall", "keys": [alias, alias]}, {"kind": "use", "key": alias}]
    (stats / "usage.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events * 8))
    (stats / "resolved.jsonl").write_text((json.dumps({"key": alias}) + "\n") * 3)
    result = _run(harness_repo, *command)
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("ambiguous capture alias") == 1
    assert result.stderr.count(alias) == 1


@pytest.mark.parametrize("command", [("promote", "list"), ("digest",), ("recall",)])
def test_command_reads_inbox_and_statistics_once(harness_repo, monkeypatch, capsys, command):
    a = capture("one")
    entries = [a, *(dict(a, summary=summary) for summary in ("two", "three", "four", "five"))]
    seed(harness_repo, entries)
    stats = harness_repo / "harness-local/stats"
    stats.mkdir(parents=True)
    alias = f"{a['task']}@{a['ts']}"
    (stats / "usage.jsonl").write_text((json.dumps({"kind": "use", "key": alias}) + "\n") * 9)
    (stats / "resolved.jsonl").write_text(json.dumps({"key": alias}) + "\n")
    rd = harness_repo / "harness/memory/rules"
    for number, entry in enumerate([a, dict(a, summary="two")], 5):
        rid = f"RULE-{number:03}"
        (rd / f"{rid}.json").write_text(json.dumps({"id": rid, "evidence": [entry]}))
    marker = harness_repo / "harness/memory/promoted.json"
    marker.write_text(
        json.dumps(
            {
                "promoted": [
                    {"task": a["task"], "ts": a["ts"], "rule": f"RULE-{n:03}"} for n in (5, 6)
                ]
            }
        )
    )
    module = load_cli(harness_repo)
    counts = {}
    read_counts = {}
    for name in (
        "_iter_inbox",
        "_occurrence_stats",
        "_usage_stats",
        "_load_promoted",
        "_resolved_keys",
    ):
        original = getattr(module, name)

        def counted(*args, _name=name, _original=original, **kwargs):
            counts[_name] = counts.get(_name, 0) + 1
            return _original(*args, **kwargs)

        monkeypatch.setattr(module, name, counted)
    original_read = Path.read_text

    def count_read(path, *args, **kwargs):
        read_counts[path] = read_counts.get(path, 0) + 1
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", count_read)
    args = [*command, "--limit", "20"] if command[0] == "recall" else command
    monkeypatch.setattr("sys.argv", ["harness", *args])
    assert module.main() == 0
    assert counts == dict.fromkeys(counts, 1)
    assert read_counts and max(read_counts.values()) == 1
    first = capsys.readouterr()
    assert all(summary in first.out for summary in ("three", "four", "five"))
    assert "six" not in first.out
    # The same loaded module must see new data on its next command.
    seed(harness_repo, [*entries, dict(a, summary="six")])
    assert module.main() == 0
    assert counts == dict.fromkeys(counts, 2)
    assert "six" in capsys.readouterr().out


@pytest.mark.parametrize("legacy", [False, True])
def test_partly_promoted_group_blocks_duplicate_rule_without_writes(harness_repo, legacy):
    a = capture("first wording")
    a["tags"] = ["issue:ssr"]
    b = dict(a, summary="second wording")
    unrelated = dict(a, summary="unrelated collision", tags=[])
    seed(harness_repo, [a, b, unrelated])
    entries = load_cli(harness_repo)._iter_inbox()
    prior = entries[0]
    rd = harness_repo / "harness/memory/rules/RULE-005-old.json"
    rd.write_text(json.dumps({"id": "RULE-005", "evidence": [a]}))
    marker = {"task": a["task"], "ts": a["ts"], "rule": "RULE-005"}
    if not legacy:
        marker["id"] = prior["id"]
    store = harness_repo / "harness/memory/promoted.json"
    store.write_text(json.dumps({"promoted": [marker]}))
    before = {p: p.read_bytes() for p in (rd, store)}
    for extra in ([], ["--dry-run"]):
        result = _run(
            harness_repo,
            "promote",
            "accept",
            entries[1]["id"],
            "--refs",
            refs(harness_repo),
            *extra,
        )
        assert result.returncode != 0
        assert "group" in result.stderr and "already" in result.stderr
        assert {p: p.read_bytes() for p in before} == before
        assert len(rules(harness_repo)) == 1
    assert entries[2]["id"] in keys(harness_repo)


def test_promotion_retains_resolved_group_evidence(harness_repo):
    a = capture("first wording")
    a["tags"] = ["issue:ssr"]
    seed(harness_repo, [a, dict(a, summary="second wording")])
    entries = load_cli(harness_repo)._iter_inbox()
    assert _run(harness_repo, "resolve", entries[0]["id"]).returncode == 0
    assert _run(harness_repo, "use", entries[0]["id"]).returncode == 0
    result = _run(harness_repo, "promote", "accept", entries[1]["id"], "--refs", refs(harness_repo))
    assert result.returncode == 0, result.stderr
    rule = rules(harness_repo)[0]
    assert {e["id"] for e in rule["evidence"]} == {e["id"] for e in entries}
    assert rule["promotion_evidence"]["occurrences"] == 2
    assert rule["promotion_evidence"]["uses"] == 1


@pytest.mark.parametrize("summary", ["", " ", "\t\n "])
@pytest.mark.parametrize("existing", [False, True])
def test_capture_rejects_blank_summary_without_writes(harness_repo, summary, existing):
    path = seed(harness_repo, [capture("healthy")]) if existing else None
    before = path.read_bytes() if path else None
    result = _run(
        harness_repo,
        "capture",
        "--task",
        "TASK-DK0051",
        "--domain",
        "tooling",
        "--summary",
        summary,
    )
    assert result.returncode == 2
    assert "summary" in result.stderr and "blank" in result.stderr
    if path:
        assert path.read_bytes() == before
    else:
        assert not (harness_repo / "harness-local/inbox").exists()


@pytest.mark.parametrize("command", [("promote", "list"), ("digest",), ("recall",)])
def test_legacy_blank_summaries_do_not_break_healthy_candidates(harness_repo, command):
    healthy = capture("healthy candidate")
    missing = dict(healthy)
    missing.pop("summary")
    path = seed(
        harness_repo, [capture(""), capture(" \t"), dict(healthy, summary=None), missing, healthy]
    )
    before = path.read_bytes()
    result = _run(harness_repo, *command)
    assert result.returncode == 0, result.stderr
    assert "healthy candidate" in result.stdout
    assert "blank summary" in result.stderr
    assert path.read_bytes() == before
    assert len(keys(harness_repo)) == 1


@pytest.mark.parametrize("selected", [0, 1])
def test_issue_tag_and_literal_summary_have_separate_namespaces(harness_repo, selected):
    tagged = capture("SSR behavior lesson")
    tagged["tags"] = ["issue:ssr"]
    literal = dict(tagged, summary="issue:ssr", tags=[])
    seed(harness_repo, [tagged, literal])
    entries = load_cli(harness_repo)._iter_inbox()
    assert _run(harness_repo, "use", entries[selected]["id"]).returncode == 0
    listed = _run(harness_repo, "promote", "list").stdout
    assert listed.count("1 lifetime occurrences") == 2
    digest = _run(harness_repo, "digest").stdout
    assert entries[0]["id"] in digest and entries[1]["id"] in digest
    result = _run(
        harness_repo, "promote", "accept", entries[selected]["id"], "--refs", refs(harness_repo)
    )
    assert result.returncode == 0, result.stderr
    rule = rules(harness_repo)[0]
    assert [e["id"] for e in rule["evidence"]] == [entries[selected]["id"]]
    assert rule["promotion_evidence"]["occurrences"] == 1
    assert rule["promotion_evidence"]["uses"] == 1
    assert keys(harness_repo) == [entries[1 - selected]["id"]]
    assert (
        _run(
            harness_repo, "promote", "accept", entries[1 - selected]["id"], "--refs", "proof.md"
        ).returncode
        == 0
    )
    assert len(rules(harness_repo)) == 2


def test_accept_and_amend_subproject_override_preserves_evidence(harness_repo):
    seed(harness_repo, [capture("general lesson", subproject="reader")])
    key = keys(harness_repo)[0]
    args = ["promote", "accept", key, "--refs", refs(harness_repo), "--subproject", "harness"]
    preview = _run(harness_repo, *args, "--dry-run")
    assert preview.returncode == 0, preview.stderr
    assert json.loads(preview.stdout)["subproject"] == "harness"
    assert not rules(harness_repo)
    assert _run(harness_repo, *args).returncode == 0
    rule = rules(harness_repo)[0]
    assert rule["subproject"] == "harness"
    assert rule["evidence"][0]["subproject"] == "reader"
    amend = ["promote", "amend", rule["id"], "--subproject", ""]
    preview = _run(harness_repo, *amend, "--dry-run")
    assert preview.returncode == 0, preview.stderr
    assert json.loads(preview.stdout)["subproject"] == ""
    assert rules(harness_repo)[0] == rule
    assert _run(harness_repo, *amend).returncode == 0
    amended = rules(harness_repo)[0]
    assert amended["subproject"] == ""
    assert amended["evidence"] == rule["evidence"]
    assert amended["promotion_evidence"] == rule["promotion_evidence"]
