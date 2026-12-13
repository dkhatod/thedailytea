"""Local pytest adapter: discovery, phases and worker identity as raw events.

The plugin writes only to the run's append-only event file. It never changes
selection, outcome, exit status or reporter configuration.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .common import EventWriter

_ABS_PATH_RE = re.compile(r"(?<![\w.:/])/(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_WIN_PATH_RE = re.compile(r"(?<![\w.:/])[A-Za-z]:\\(?:[^\s\\/'\"()\[\]]+\\)+([^\s\\/'\"()\[\]]+)")
_FILE_URL_RE = re.compile(r"file://+(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_EXC_LINE_RE = re.compile(
    r"^[A-Za-z_][\w.]*?(?:Error|Exception|Interrupt|Exit|Failure|Failed|Timeout)(?::\s|$)"
)
_LOCATION_LINE_RE = re.compile(r"^(\S+?\.py):(\d+):")
_BARE_MESSAGE_RE = re.compile(r"^[\w.]+$")


def _scrub_excerpt_text(text: str) -> str:
    """Shared path/secret scrub (lake_ingest owns the canonical patterns).

    Imported lazily inside the excerpt try so a capture failure can never
    break the run; falls back to the local path patterns if unavailable.
    """
    try:
        from .lake_ingest import _redact_secrets, _scrub_paths

        return _redact_secrets(_scrub_paths(text))
    except Exception:
        text = _FILE_URL_RE.sub(lambda match: match.group(1), text)
        text = _WIN_PATH_RE.sub(lambda match: match.group(1), text)
        return _ABS_PATH_RE.sub(lambda match: match.group(1), text)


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
            payload={"worker_id": worker, "role": "worker" if worker != "master" else "master"},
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
            "phase.begin", phase=phase, payload={"nodeid": nodeid, "file": file_name, "line": line}
        )
        self.open_phases[(nodeid, phase)] = event["phase_id"]

    def pytest_runtest_logstart(self, nodeid: str, location: Any) -> None:
        file_name, line, _ = location
        self.writer.emit("test.begin", payload={"nodeid": nodeid, "file": file_name, "line": line})
        self._begin(nodeid, "setup", file_name, line)

    def _failure_excerpt(self, report: Any) -> str | None:
        """Best-effort failed-report excerpt; ``None`` when nothing is usable.

        Reads ``reprcrash`` defensively (message plus basename path) so a
        report shape without it can never break the run. The text is
        path-scrubbed, whitespace-collapsed and capped at 500 chars.
        """
        try:
            crash = getattr(report, "reprcrash", None)
            message = getattr(crash, "message", None) if crash is not None else None
            longrepr = getattr(report, "longreprtext", None)
            lines: list[str] = []
            if isinstance(longrepr, str) and longrepr.strip():
                lines = [
                    line.strip()[2:].strip() if line.strip().startswith("E ") else line.strip()
                    for line in longrepr.splitlines()
                    if line.strip()
                ]
            # Some pytest versions leave reprcrash unset at logreport time and
            # rewritten asserts carry a bare crash message ("AssertionError");
            # the longrepr exception line ("AssertionError: boom") is the detail.
            exc_line = next((line for line in reversed(lines) if _EXC_LINE_RE.match(line)), None)
            if not isinstance(message, str) or not message.strip():
                message = exc_line or (lines[-1] if lines else None)
            elif _BARE_MESSAGE_RE.match(message.strip()):
                for line in reversed(lines):
                    if line.startswith(message.strip()) and line != message.strip():
                        message = line
                        break
                else:
                    message = exc_line or message
            elif lines:
                match = next(
                    (line for line in reversed(lines) if line.startswith(message.strip())),
                    None,
                )
                if match and match != message.strip():
                    message = match
            if not isinstance(message, str) or not message.strip():
                return None
            location = ""
            if crash is not None:
                crash_path = getattr(crash, "path", None)
                crash_line = getattr(crash, "lineno", None)
                if isinstance(crash_path, str) and crash_path:
                    location = Path(crash_path).name
                    if isinstance(crash_line, int):
                        location += f":{crash_line}"
            if not location:
                for line in reversed(lines):
                    found = _LOCATION_LINE_RE.match(line)
                    if found:
                        location = f"{Path(found.group(1)).name}:{found.group(2)}"
                        break
            # Bound the message body: at most 120 chars of any long prose
            # (e.g. item body text inside an assertion) survives capture.
            body = re.sub(r"\s+", " ", _scrub_excerpt_text(message.strip())).strip()[:120]
            text = f"{location}: {body}" if location and body else body
            return text[:500] or None
        except Exception:
            return None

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
            payload: dict[str, Any] = {
                "nodeid": nodeid,
                "outcome": report.outcome,
                "reason_code": self._reason_code(report),
                "duration_ms": int(report.duration * 1000),
            }
            if report.outcome == "failed":
                excerpt = self._failure_excerpt(report)
                if excerpt:
                    payload["failure"] = excerpt
            self.writer.emit("phase.end", phase=report.when, phase_id=phase_id, payload=payload)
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
        self.writer.emit("test.end", payload={"nodeid": nodeid, "file": file_name, "line": line})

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
