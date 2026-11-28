"""Local pytest adapter: discovery, phases and worker identity as raw events.

The plugin writes only to the run's append-only event file. It never changes
selection, outcome, exit status or reporter configuration.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .common import EventWriter


class VisibilityPlugin:
    def __init__(self, config: Any, writer: EventWriter) -> None:
        self.config = config
        self.writer = writer
        self.open_phases: dict[tuple[str, str], str] = {}

    def pytest_configure(self, config: Any) -> None:
        worker = (
            config.workerinput.get("workerid", "master")
            if hasattr(config, "workerinput")
            else "master"
        )
        self.writer.emit(
            "worker.identity",
            payload={
                "worker_id": worker,
                "role": "worker" if worker != "master" else "master",
            },
        )

    def pytest_collection_finish(self, session: Any) -> None:
        for item in session.items:
            file_name, line, _ = item.location
            self.writer.emit(
                "collection.finish",
                payload={"nodeid": item.nodeid, "file": file_name, "line": line},
            )

    def _begin(self, nodeid: str, phase: str, file_name: str, line: int | None) -> None:
        event = self.writer.emit(
            "phase.begin",
            phase=phase,
            payload={"nodeid": nodeid, "file": file_name, "line": line},
        )
        self.open_phases[(nodeid, phase)] = event["phase_id"]

    def pytest_runtest_logstart(self, nodeid: str, location: Any) -> None:
        file_name, line, _ = location
        self.writer.emit(
            "test.begin", payload={"nodeid": nodeid, "file": file_name, "line": line}
        )
        self._begin(nodeid, "setup", file_name, line)

    def _reason_code(self, report: Any) -> str:
        if report.outcome == "skipped":
            return "xfail" if hasattr(report, "wasxfail") else "skip"
        if report.outcome == "failed":
            return f"{report.when}_error" if report.when != "call" else "assertion"
        return "ok"

    def pytest_runtest_logreport(self, report: Any) -> None:
        nodeid = report.nodeid
        file_name, line, _ = report.location
        phase_id = self.open_phases.pop((nodeid, report.when), None)
        if phase_id:
            self.writer.emit(
                "phase.end",
                phase=report.when,
                phase_id=phase_id,
                payload={
                    "nodeid": nodeid,
                    "outcome": report.outcome,
                    "reason_code": self._reason_code(report),
                    "duration_ms": int(report.duration * 1000),
                },
            )
        self.writer.emit(
            "outcome",
            phase=report.when,
            payload={
                "nodeid": nodeid,
                "outcome": report.outcome,
                "reason_code": self._reason_code(report),
            },
        )
        # A setup that fails or skips goes straight to teardown. Only a
        # passing setup opens a call phase.
        if report.when == "setup":
            next_phase = "call" if report.outcome == "passed" else "teardown"
        else:
            next_phase = "teardown" if report.when == "call" and phase_id else None
        if next_phase:
            self._begin(nodeid, next_phase, file_name, line)

    def pytest_runtest_logfinish(self, nodeid: str, location: Any) -> None:
        file_name, line, _ = location
        self.writer.emit(
            "test.end", payload={"nodeid": nodeid, "file": file_name, "line": line}
        )

    def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
        self.writer.emit("stage.exit", payload={"pytest_exit": int(exitstatus)})


_registered_plugin: VisibilityPlugin | None = None


def pytest_configure(config: Any) -> None:
    global _registered_plugin
    run_dir = os.environ.get("TDTOBS_RUN_DIR")
    run_id = os.environ.get("TDTOBS_RUN_ID")
    binding_id = os.environ.get("TDTOBS_BINDING_ID")
    if not (run_dir and run_id and binding_id):
        return
    events_path = Path(run_dir) / "events.jsonl"
    writer = EventWriter(
        events_path,
        run=run_id,
        stage=os.environ.get("TDTOBS_STAGE", "pytest"),
        attempt=int(os.environ.get("TDTOBS_ATTEMPT", "1")),
        binding_id=binding_id,
        source="pytest-plugin",
    )
    plugin = VisibilityPlugin(config, writer)
    config.pluginmanager.register(plugin, "tdt_test_visibility_plugin")
    _registered_plugin = plugin


def pytest_unconfigure(config: Any) -> None:
    global _registered_plugin
    if _registered_plugin is not None:
        _registered_plugin.writer.close()
        _registered_plugin = None
