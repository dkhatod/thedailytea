"""The operator can query a live recorder without opening its DuckDB file."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from app.telemetry import PerformanceRecorder
from app.telemetry_cli import query_report
from app.worker import _Job, _run_compose


def request(path: str, payload: dict[str, object]) -> dict[str, object]:
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(3)
        client.connect(path)
        client.sendall(json.dumps(payload).encode() + b"\n")
        data = b""
        while not data.endswith(b"\n"):
            chunk = client.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data)


def test_live_report_through_owner(monkeypatch):
    monkeypatch.setattr("app.telemetry._SAMPLE_INTERVAL_SECONDS", 0.01)
    directory = tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp"))
    recorder = PerformanceRecorder(Path(directory.name), worker_id="test")
    recorder.start()
    try:
        recorder.span("123", "compose", 123, "ok")
        source_id = str(uuid.uuid4())
        recorder.span("123", "source", 50, "ok", source_id=source_id)
        recorder.span("private-article", "compose", 123, "ok")
        recorder.span("123", "password=secret", 123, "ok")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            result = query_report(recorder.socket_path, "123")
            if len(result.get("spans", [])) == 2 and result.get("resource_samples"):
                break
            time.sleep(0.02)
        assert {span["stage"] for span in result["spans"]} == {"compose", "source"}
        source = next(span for span in result["spans"] if span["stage"] == "source")
        assert source["source_id"] == source_id
        assert result["resource_scope"] == "worker_process"
        assert result["worker_rss_bytes"] > 0
        assert result["worker_cpu_percent"] is not None
        assert result["cpu_window_ms"] >= 0
        assert result["resource_samples"][0]["rss_bytes"] > 0
        assert result["resource_samples"][0]["cpu_percent"] >= 0
        assert result["dropped"] >= 2
        assert "private-article" not in json.dumps(result)
        assert "password=secret" not in json.dumps(result)
        command = [sys.executable, "-m", "app.telemetry_cli", str(recorder.socket_path), "123"]
        cli = subprocess.run(  # noqa: S603 -- fixed interpreter and test-owned socket
            command, check=True, capture_output=True, text=True, timeout=5
        )
        assert json.loads(cli.stdout)["spans"] == result["spans"]
        assert (
            request(str(recorder.socket_path), {"command": "sql", "sql": "select 1"})["error"]
            == "unsupported_command"
        )
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(str(recorder.socket_path))
            client.sendall(b"[]\n")
            client.recv(4096)
        assert request(str(recorder.socket_path), {"command": "report", "job_id": "123"})["spans"]
    finally:
        recorder.close()
        directory.cleanup()


async def test_real_compose_consumer_records_the_compose_stage(monkeypatch):
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()
    job = _Job(123, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    stages = [(call.args[0], call.args[1], call.args[3]) for call in recorder.span.call_args_list]
    assert ("123", "compose", "ok") in stages
    assert ("123", "job", "ok") in stages


async def test_first_edition_connects_source_spans_to_job(monkeypatch):
    source_id = uuid.uuid4()

    async def refresh(*args, **kwargs):
        kwargs["on_source"](source_id, 42, "ok")
        kwargs["on_stage"](source_id, "fetch", 20, "ok")

    monkeypatch.setattr("app.worker._refresh", refresh)
    monkeypatch.setattr("app.worker.pay_owed_for_paper", AsyncMock())
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()
    job = _Job(124, "compose", uuid.uuid4(), "manual", None, first_edition=True)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        {},
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    recorder.span.assert_any_call("124", "source", 42, "ok", source_id=str(source_id))
    recorder.span.assert_any_call("124", "fetch", 20, "ok", source_id=str(source_id))


async def test_first_edition_reports_failed_refresh_without_content(monkeypatch):
    async def fail(*args, **kwargs):
        raise RuntimeError("private content")

    monkeypatch.setattr("app.worker._refresh", fail)
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()
    job = _Job(124, "compose", uuid.uuid4(), "manual", None, first_edition=True)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        {},
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    recorded = [(call.args[0], call.args[1], call.args[3]) for call in recorder.span.call_args_list]
    assert ("124", "refresh", "failed") in recorded
    assert ("124", "job", "failed") in recorded
    assert "private content" not in repr(recorder.span.call_args_list)


async def test_telemetry_failure_does_not_fail_real_compose_consumer(monkeypatch):
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    finish = AsyncMock(return_value=True)
    monkeypatch.setattr("app.services.jobs.finish_job", finish)
    recorder = MagicMock()
    recorder.span.side_effect = OSError("sensitive data")
    job = _Job(123, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    assert finish.await_args is not None
    assert finish.await_args.kwargs["ok"] is True


def test_live_report_survives_rotation(monkeypatch):
    monkeypatch.setattr("app.telemetry._SEGMENT_BYTES", 1)
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as directory:
        recorder = PerformanceRecorder(Path(directory), worker_id="test")
        recorder.start()
        try:
            recorder.span("123", "compose", 10, "ok")
            recorder.span("123", "persist", 5, "ok")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                result = query_report(recorder.socket_path, "123")
                if len(result["spans"]) == 2:
                    break
                time.sleep(0.02)
            assert {span["stage"] for span in result["spans"]} == {"compose", "persist"}
            assert len(list(Path(directory).glob("*.duckdb"))) >= 2
        finally:
            recorder.close()


def test_report_survives_worker_restart():
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as directory:
        first = PerformanceRecorder(Path(directory), worker_id="old")
        first.start()
        first.span("123", "compose", 10, "ok")
        first.close()
        second = PerformanceRecorder(Path(directory), worker_id="new")
        second.start()
        try:
            result = query_report(second.socket_path, "123")
            assert any(span["stage"] == "compose" for span in result["spans"])
        finally:
            second.close()


def test_resource_only_traffic_rotates(monkeypatch):
    monkeypatch.setattr("app.telemetry._SEGMENT_BYTES", 1)
    monkeypatch.setattr("app.telemetry._SAMPLE_INTERVAL_SECONDS", 0.01)
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as directory:
        recorder = PerformanceRecorder(Path(directory), worker_id="test")
        recorder.start()
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if len(list(Path(directory).glob("*.duckdb"))) >= 2:
                    break
                time.sleep(0.02)
            assert len(list(Path(directory).glob("*.duckdb"))) >= 2
        finally:
            recorder.close()


def test_soft_budget_drops_spans_without_stopping_reports(monkeypatch):
    monkeypatch.setattr("app.telemetry._MAX_BYTES", 1)
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as directory:
        recorder = PerformanceRecorder(Path(directory), worker_id="test")
        recorder.start()
        try:
            recorder.span("123", "compose", 123, "ok")
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                result = query_report(recorder.socket_path, "123")
                if result["dropped"]:
                    break
                time.sleep(0.02)
            assert result["dropped"] == 1
            assert result["spans"] == []
        finally:
            recorder.close()


def test_recorder_refuses_directory_accessible_to_other_users(tmp_path):
    tmp_path.chmod(0o755)
    recorder = PerformanceRecorder(tmp_path, worker_id="test")
    recorder.start()
    try:
        assert not recorder.socket_path.exists()
        assert not recorder.database_path.exists()
    finally:
        recorder.close()


def test_unwritable_path_never_raises(tmp_path):
    path = tmp_path / "file"
    path.write_text("not a directory")
    recorder = PerformanceRecorder(path, worker_id="test")
    recorder.start()
    recorder.span("123", "compose", 2, "ok")
    recorder.close()
