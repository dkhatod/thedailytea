"""Indeterminate-vs-green observer classification for duplicate xdist reporters.

The historical lake rows show exit-0 indeterminate verify-changed runs whose passing row
set is identical to a later green run at the same sha. Raw run dirs were pruned. These
fixtures reproduce the one event-shaped cause that leaves every result row intact: xdist's
controller and worker both report the same test phases, and one reporter's orphaned
phase.begin is paired by the same execution reported complete by its peer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility.summary import build_summary  # noqa: E402


def _event(
    events: list[dict],
    pid: int,
    kind: str,
    *,
    phase: str | None = None,
    payload: dict | None = None,
    phase_id: str | None = None,
) -> dict:
    seq = sum(1 for event in events if event["pid"] == pid) + 1
    run = "20260101T100000-aaaa0001"
    event = {
        "ts_utc": f"2026-01-01T10:00:{seq:02d}.000000Z",
        "mono_ms": seq,
        "kind": kind,
        "run": run,
        "stage": "verify",
        "attempt": 1,
        "pid": pid,
        "ppid": 1,
        "phase": phase,
        "phase_id": phase_id or (f"{run}:verify:1:{pid}:{seq}" if phase else None),
        "binding_id": "binding-1",
        "source": "test-seed",
        "local_sequence": seq,
        "payload": payload or {},
    }
    events.append(event)
    return event


def _reporter(events: list[dict], pid: int, *, drop: set[tuple[str, str]] | None = None) -> None:
    dropped = drop or set()

    def phase(nodeid: str, name: str, outcome: str, reason: str, duration: int) -> None:
        begin = _event(
            events,
            pid,
            "phase.begin",
            phase=name,
            payload={"nodeid": nodeid, "file": "tests/test_a.py", "line": 10},
        )["phase_id"]
        if (nodeid, name) in dropped:
            return
        payload = {
            "nodeid": nodeid,
            "outcome": outcome,
            "reason_code": reason,
            "duration_ms": duration,
        }
        if reason == "skip":
            payload["skip_reason"] = "private material absent"
        _event(events, pid, "phase.end", phase=name, phase_id=begin, payload=payload)
        _event(
            events,
            pid,
            "outcome",
            phase=name,
            payload={"nodeid": nodeid, "outcome": outcome, "reason_code": reason},
        )

    phase("tests/test_a.py::test_pass", "setup", "passed", "ok", 2)
    phase("tests/test_a.py::test_pass", "call", "passed", "ok", 10)
    phase("tests/test_a.py::test_pass", "teardown", "passed", "ok", 1)
    phase("tests/test_a.py::test_skip", "setup", "passed", "ok", 2)
    phase("tests/test_a.py::test_skip", "call", "skipped", "skip", 5)
    phase("tests/test_a.py::test_skip", "teardown", "passed", "ok", 1)


def _write_run(
    base: Path,
    *,
    reporters: tuple[int, ...] = (100, 200),
    drop: dict[int, set[tuple[str, str]]] | None = None,
    extra_events: list[dict] | None = None,
    junit_extra: str = "",
    junit_counts: tuple[int, int, int, int] = (2, 0, 0, 1),
    omit_case: str | None = None,
    all_skipped: bool = False,
    exit_code: int = 0,
    termination: str | None = None,
    remove_collected: str | None = None,
) -> Path:
    run_id = "20260101T100000-aaaa0001"
    run_dir = base / run_id
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir()
    events: list[dict] = []
    _event(events, 1, "run.begin", payload={"command_shape": "pytest"})
    _event(events, 1, "stage.begin")
    for nodeid, line in (
        ("tests/test_a.py::test_pass", 10),
        ("tests/test_a.py::test_skip", 20),
    ):
        if nodeid == remove_collected:
            continue
        _event(
            events,
            1,
            "collection.finish",
            payload={"nodeid": nodeid, "file": "tests/test_a.py", "line": line},
        )
    drops = drop or {}
    for pid in reporters:
        _reporter(events, pid, drop=drops.get(pid, set()))
    if extra_events:
        events.extend(extra_events)
    if exit_code is not None:
        _event(events, 1, "stage.end", payload={"exit": exit_code, "wall_ms": 100})
        _event(
            events,
            1,
            "run.exit",
            payload={
                "exit": exit_code,
                "termination": termination,
                "wall_ms": 100,
            },
        )
        _event(events, 1, "run.end", payload={"exit": exit_code})
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "run": run_id,
                "stage": "verify",
                "attempt": 1,
                "binding_id": "binding-1",
                "git_sha": "a" * 40,
                "runner": "pytest",
                "is_pytest": True,
                "started_utc": "2026-01-01T10:00:00.000000Z",
                "runner_versions": {},
            }
        ),
        encoding="utf-8",
    )
    tests, failures, errors, skipped = junit_counts
    pass_case = (
        '<testcase classname="tests.test_a" name="test_pass" time="0.01" '
        'file="tests/test_a.py" line="10"><skipped type="pytest.skip" '
        'message="private material absent"/></testcase>'
        if all_skipped
        else '<testcase classname="tests.test_a" name="test_pass" time="0.01" '
        'file="tests/test_a.py" line="10"/>'
    )
    cases = [
        case
        for case in (
            pass_case,
            '<testcase classname="tests.test_a" name="test_skip" time="0.01" '
            'file="tests/test_a.py" line="20"><skipped type="pytest.skip" '
            'message="private material absent"/></testcase>',
        )
        if omit_case is None or f'name="{omit_case}"' not in case
    ]
    (run_dir / "native" / "pytest.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" '
        f'tests="{tests}" failures="{failures}" errors="{errors}" skipped="{skipped}" time="0.1">'
        + "".join(cases)
        + junit_extra
        + "</testsuite></testsuites>",
        encoding="utf-8",
    )
    return run_dir


def _summary(run_dir: Path) -> dict:
    return build_summary(run_dir, cwd=run_dir.parent, require_published=False)


def test_duplicate_reporter_orphan_phase_is_green_when_peer_completed_it(tmp_path: Path) -> None:
    run_dir = _write_run(
        tmp_path,
        drop={100: {("tests/test_a.py::test_pass", "teardown")}},
    )
    summary = _summary(run_dir)
    assert summary["issues"] == []
    assert summary["counts"]["not_run"] == 0
    assert summary["verdict"] == "green", summary["last_open"]


def test_single_reporter_partial_phase_stays_indeterminate(tmp_path: Path) -> None:
    run_dir = _write_run(
        tmp_path,
        reporters=(100,),
        drop={100: {("tests/test_a.py::test_pass", "teardown")}},
    )
    summary = _summary(run_dir)
    assert summary["issues"] == []
    assert summary["verdict"] == "indeterminate"
    assert summary["last_open"]["phase"] == "teardown"


def test_missing_junit_row_stays_not_green(tmp_path: Path) -> None:
    run_dir = _write_run(tmp_path, junit_counts=(1, 0, 0, 0), omit_case="test_skip")
    summary = _summary(run_dir)
    assert summary["verdict"] != "green"
    assert summary["counts"]["not_run"] == 1


def test_all_skipped_exit_zero_stays_indeterminate(tmp_path: Path) -> None:
    run_dir = _write_run(tmp_path, junit_counts=(2, 0, 0, 2), all_skipped=True)
    summary = _summary(run_dir)
    assert summary["verdict"] == "indeterminate"


def test_killed_stays_killed(tmp_path: Path) -> None:
    run_dir = _write_run(tmp_path, exit_code=143, termination="SIGTERM")
    assert _summary(run_dir)["verdict"] == "killed"


def test_red_stays_red(tmp_path: Path) -> None:
    run_dir = _write_run(
        tmp_path,
        junit_counts=(3, 1, 0, 1),
        junit_extra=(
            '<testcase classname="tests.test_a" name="test_fail" time="0.01">'
            '<failure message="x"/></testcase>'
        ),
        exit_code=1,
    )
    assert _summary(run_dir)["verdict"] == "red"


def test_duplicate_phase_end_without_begin_is_unknown(tmp_path: Path) -> None:
    stray = []
    _event(
        stray,
        300,
        "phase.end",
        phase="call",
        phase_id="missing-begin",
        payload={
            "nodeid": "tests/test_a.py::test_pass",
            "outcome": "passed",
            "reason_code": "ok",
            "duration_ms": 10,
        },
    )
    run_dir = _write_run(tmp_path, extra_events=stray)
    summary = _summary(run_dir)
    assert summary["verdict"] == "unknown"
    assert "orphan_phase_end" in summary["issues"]


def test_two_complete_reporters_stay_green(tmp_path: Path) -> None:
    run_dir = _write_run(tmp_path)
    assert _summary(run_dir)["verdict"] == "green"


def _plugin_config(numprocesses: int | None, workerinput: dict | None = None):
    from types import SimpleNamespace

    class Manager:
        def __init__(self) -> None:
            self.registered: list[tuple[object, str]] = []

        def register(self, plugin: object, name: str) -> None:
            self.registered.append((plugin, name))

    config = SimpleNamespace(
        option=SimpleNamespace(numprocesses=numprocesses), pluginmanager=Manager()
    )
    if workerinput is not None:
        config.workerinput = workerinput
    return config


def test_xdist_master_emits_no_duplicate_phase_reports(tmp_path: Path, monkeypatch) -> None:
    from tdt_test_visibility import pytest_plugin

    monkeypatch.setenv("TDTOBS_RUN_DIR", str(tmp_path))
    monkeypatch.setenv("TDTOBS_RUN_ID", "20260101T100000-aaaa0001")
    monkeypatch.setenv("TDTOBS_BINDING_ID", "binding-1")
    monkeypatch.setattr(pytest_plugin, "_registered_plugin", None)
    config = _plugin_config(2)
    pytest_plugin.pytest_configure(config)
    assert config.pluginmanager.registered == []
    assert pytest_plugin._registered_plugin is None


def test_xdist_worker_still_registers_its_phase_reporter(tmp_path: Path, monkeypatch) -> None:
    from tdt_test_visibility import pytest_plugin

    monkeypatch.setenv("TDTOBS_RUN_DIR", str(tmp_path))
    monkeypatch.setenv("TDTOBS_RUN_ID", "20260101T100000-aaaa0001")
    monkeypatch.setenv("TDTOBS_BINDING_ID", "binding-1")
    monkeypatch.setattr(pytest_plugin, "_registered_plugin", None)
    config = _plugin_config(2, {"workerid": "gw0"})
    pytest_plugin.pytest_configure(config)
    assert len(config.pluginmanager.registered) == 1
    pytest_plugin.pytest_unconfigure(config)
    assert pytest_plugin._registered_plugin is None
