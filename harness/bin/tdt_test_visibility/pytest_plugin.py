"""Local pytest adapter: discovery, phases and worker identity as raw events.

The plugin writes only to the run's append-only event file. It never changes
selection, outcome, exit status or reporter configuration.
"""

from __future__ import annotations

import os
import re
from contextlib import suppress
from pathlib import Path
from typing import Any, Protocol

from .collection import payload as collection_payload
from .common import EventWriter
from .coverage_collect import CoverageCollector, coverage_requested
from .evidence_scrub import _redact_secrets, _scrub_paths


class Writer(Protocol):
    """The emit surface the plugin actually uses (EventWriter satisfies it;
    test fakes implement it structurally instead of inheriting plumbing)."""

    def emit(
        self,
        kind: str,
        *,
        phase: str | None = None,
        payload: dict[str, Any] | None = None,
        source: str | None = None,
        phase_id: str | None = None,
    ) -> Any: ...


_EXC_LINE_RE = re.compile(
    r"^[A-Za-z_][\w.]*?(?:Error|Exception|Interrupt|Exit|Failure|Failed|Timeout)(?::\s|$)"
)
_LOCATION_LINE_RE = re.compile(r"^(\S+?\.py):(\d+):")
_BARE_MESSAGE_RE = re.compile(r"^[\w.]+$")


def _scrub_excerpt_text(text: str) -> str:
    """A captured excerpt through the one owned scrub (`evidence_scrub`).

    This used to keep a local copy of the path patterns as a fallback, and that copy
    scrubbed paths but not secrets: any failure of the import would have carried a token
    into the event file. One owner, imported at module load, has no such branch.
    """
    return _redact_secrets(_scrub_paths(text))


class VisibilityPlugin:
    def __init__(
        self,
        config: Any,
        writer: Writer,
        *,
        coverage_collector: CoverageCollector | None = None,
    ) -> None:
        self.config = config
        self.writer = writer
        self.coverage_collector = coverage_collector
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

    def pytest_collectreport(self, report: Any) -> None:
        """A file that could not be collected is NOT MEASURED — 15 Dec: 18 workers died
        importing `backend/app/config.py` and the page read `not_run: 6569`, `passed: 0`.
        `collection.py` owns the wording; this hook says only *that* it happened."""
        if report.failed:
            self.writer.emit("collection.error", payload=collection_payload(report))

    def _begin(self, nodeid: str, phase: str, file_name: str, line: int | None) -> None:
        event = self.writer.emit(
            "phase.begin", phase=phase, payload={"nodeid": nodeid, "file": file_name, "line": line}
        )
        self.open_phases[(nodeid, phase)] = event["phase_id"]

    def pytest_runtest_logstart(self, nodeid: str, location: Any) -> None:
        if self.coverage_collector is not None:
            # Fail-soft by construction; the guard keeps even a collector
            # bug from ever changing the observed run.
            with suppress(Exception):
                self.coverage_collector.start_for_test(nodeid)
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

    def _skip_reason(self, report: Any) -> str | None:
        """Best-effort verbatim skip/xfail reason; ``None`` when unusable.

        Sources in priority order: ``wasxfail`` text (an xfail's longrepr is
        the expected-failure traceback, never the reason), the ``longrepr``
        tuple's message (``(path, lineno, "Skipped: ...")`` for plain,
        decorator and fixture skips), a ``Skipped:`` line in ``longreprtext``,
        then any crash message. Scrubbed exactly like failure excerpts and
        capped at 120 chars with no location prefix, so identical reasons
        group together in the skip census.
        """
        try:
            text: str | None = None
            wasxfail = getattr(report, "wasxfail", None)
            if isinstance(wasxfail, str) and wasxfail.strip():
                text = wasxfail
            if text is None:
                longrepr = getattr(report, "longrepr", None)
                if isinstance(longrepr, (tuple, list)) and longrepr:
                    part = longrepr[2] if len(longrepr) > 2 else longrepr[-1]
                    if isinstance(part, str) and part.strip():
                        text = part
            if text is None:
                longreprtext = getattr(report, "longreprtext", None)
                if isinstance(longreprtext, str):
                    for line in longreprtext.splitlines():
                        match = re.search(r"Skipped:\s*(.+)", line)
                        if match:
                            text = match.group(1).strip().removesuffix("')")
                            break
            if text is None:
                crash = getattr(report, "reprcrash", None)
                message = getattr(crash, "message", None) if crash is not None else None
                if isinstance(message, str) and message.strip():
                    text = message
            if not isinstance(text, str) or not text.strip():
                return None
            text = text.strip()
            if text.startswith("Skipped:"):
                text = text[len("Skipped:") :].strip()
            body = re.sub(r"\s+", " ", _scrub_excerpt_text(text)).strip()[:120]
            return body or None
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
        skip_reason = self._skip_reason(report) if report.outcome == "skipped" else None
        if phase_id:
            payload: dict[str, Any] = {
                "nodeid": nodeid,
                "outcome": report.outcome,
                "reason_code": self._reason_code(report),
                "duration_ms": int(report.duration * 1000),
                "duration_us": round(report.duration * 1_000_000),
            }
            if report.outcome == "failed":
                excerpt = self._failure_excerpt(report)
                if excerpt:
                    payload["failure"] = excerpt
            if skip_reason:
                payload["skip_reason"] = skip_reason
            self.writer.emit("phase.end", phase=report.when, phase_id=phase_id, payload=payload)
        outcome: dict[str, Any] = {
            "nodeid": nodeid,
            "outcome": report.outcome,
            "reason_code": self._reason_code(report),
            "duration_us": round(report.duration * 1_000_000),
        }
        if skip_reason:
            outcome["skip_reason"] = skip_reason
        self.writer.emit("outcome", phase=report.when, payload=outcome)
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
        if self.coverage_collector is not None:
            with suppress(Exception):
                self.coverage_collector.finish()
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
    collector = None
    if coverage_requested():
        workerinput = getattr(config, "workerinput", None)
        # The xdist master receives logstart hooks for remote reports but
        # executes no test code; collecting there would trace the
        # controller itself. Workers carry workerinput, a plain run has
        # no numprocesses, and only an xdist master has both absences.
        is_xdist_master = workerinput is None and bool(
            getattr(getattr(config, "option", None), "numprocesses", None)
        )
        if not is_xdist_master:
            worker = workerinput.get("workerid", "master") if workerinput else "master"
            collector = CoverageCollector(Path(run_dir), str(worker))
    plugin = VisibilityPlugin(config, writer, coverage_collector=collector)
    config.pluginmanager.register(plugin, "tdt_test_visibility_plugin")
    _registered_plugin = plugin


def pytest_unconfigure(config: Any) -> None:
    global _registered_plugin
    if _registered_plugin is not None:
        # EventWriter owns an fd to close; a structural writer (test double)
        # may not — closing is the real writer's lifecycle, not the protocol's.
        close = getattr(_registered_plugin.writer, "close", None)
        if callable(close):
            close()
        _registered_plugin = None
