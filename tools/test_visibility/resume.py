"""What a killed observed run finished, and the command that finishes the rest.

`EventWriter.emit` is one unbuffered `os.write` per event, so a SIGKILL loses at most the
line in flight. The published `summary.json` does not survive: it is written only on the
finalize path, which a kill never reaches. So this reader measures from `events.jsonl`
alone — a summary is a claim, the events are the observation.

The unit is the **file**, because a shard re-runs files. A file is done-pass when every
nodeid it collected ended without a failure; done-fail when one of them failed; partial
when it started and the process died inside it; not-started when nothing of it began.
Partial is not in the incident's three buckets on purpose: a file interrupted mid-test is
neither finished nor untouched, and silently dropping it is how a resume becomes a rerun.
The resume command carries every file that is not done-pass, failed ones included: a shard
stops on no green, and the red names belong in front of the next reader too.

`13 Dec 2026`: five backend shards died at their caps and left `KILLED FOR TIMEOUT after
900s` plus dots. The events were on disk the whole time; nothing read them.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .common import RUN_DIR_NAME
from .home import run_root
from .killer import from_run_exit
from .killer import line as killer_line
from .killer import refine as refine_killer

FINISHED = "done-pass"
FAILED = "done-fail"
DONE_PARTIAL = "done-partial"
NOT_STARTED = "not-started"

USAGE_HINT = "usage: observe resume [<run-id>|current] [--write PATH] [--print-command]"

_TS = "%Y-%m-%dT%H:%M:%S.%fZ"


class ResumeError(Exception):
    """The run cannot be measured (unknown, empty or unreadable): never a pass."""


@dataclass
class FileState:
    """The nodeids a file owns, and which of them the process reached.

    Sets, not counters: one nodeid may be reported by several processes (every xdist
    worker collects the whole shard), and a count is then a different number per worker.
    """

    path: str
    nodes: set[str] = field(default_factory=set)
    ended: set[str] = field(default_factory=set)
    began: set[str] = field(default_factory=set)
    failed: bool = False

    @property
    def status(self) -> str:
        if not self.started:
            return NOT_STARTED
        if not self.nodes <= self.ended:
            return DONE_PARTIAL
        return FAILED if self.failed else FINISHED

    @property
    def started(self) -> bool:
        return bool(self.began or self.ended)

    @property
    def complete(self) -> bool:
        """The process reached the end of this file (whatever the outcome)."""
        return self.status in (FINISHED, FAILED)

    @property
    def owed(self) -> bool:
        """Still part of a resume: untouched, interrupted, or red when the run died."""
        return self.status != FINISHED


@dataclass
class Report:
    run: str
    stage: str
    files: dict[str, FileState] = field(default_factory=dict)
    elapsed_s: float = 0.0
    command: list[str] = field(default_factory=list)
    #: Who ended the run and what it cost (`killer.py`); empty only for a run that never
    #: reported an exit and has no guard receipt either.
    killer: dict[str, Any] = field(default_factory=dict)

    def named(self, status: str) -> list[str]:
        return sorted(path for path, state in self.files.items() if state.status == status)

    def remaining(self) -> list[str]:
        return sorted(path for path, state in self.files.items() if state.owed)

    @property
    def finished(self) -> int:
        return sum(1 for state in self.files.values() if state.complete)

    @property
    def rate(self) -> float | None:
        """Files per observed second; None when the window is too short to mean anything."""
        if self.elapsed_s <= 0 or not self.finished:
            return None
        return self.finished / self.elapsed_s


def load_events(path: Path) -> list[dict[str, Any]]:
    """Every parseable event; a SIGKILL may truncate the line being written."""
    events: list[dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ResumeError(f"events unreadable: {error}") from error
    for line in text.splitlines():
        with suppress(ValueError):
            event = json.loads(line)
            if isinstance(event, dict):
                events.append(event)
    return events


def _file_of(payload: dict[str, Any]) -> str | None:
    path = payload.get("file")
    if isinstance(path, str) and path:
        return path
    nodeid = payload.get("nodeid")
    if isinstance(nodeid, str) and "::" in nodeid:
        return nodeid.split("::", 1)[0]
    return None


def _nodeid(payload: dict[str, Any]) -> str | None:
    nodeid = payload.get("nodeid")
    return nodeid if isinstance(nodeid, str) and nodeid else None


def _selection_files(manifest: dict[str, Any]) -> list[str]:
    """The files the command named, for the kill that lands before collection ran."""
    found: list[str] = []
    for token in manifest.get("selection_inputs") or []:
        if not isinstance(token, str):
            continue
        path = token.split("::", 1)[0]
        if path.endswith(".py") and path not in found:
            found.append(path)
    return found


def _state(files: dict[str, FileState], path: str) -> FileState:
    return files.setdefault(path, FileState(path=path))


def measure(run_path: Path) -> Report:
    events = load_events(run_path / "events.jsonl")
    if not events:
        raise ResumeError(f"run {run_path.name} has no events")
    try:
        manifest = json.loads((run_path / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    files: dict[str, FileState] = {}
    owner: dict[str, str] = {}
    stamps: list[datetime] = []

    def state_for(path: str, nodeid: str | None) -> FileState:
        state = files.setdefault(path, FileState(path=path))
        if nodeid:
            if nodeid in owner:
                state = files.setdefault(owner[nodeid], FileState(path=owner[nodeid]))
            else:
                owner[nodeid] = path
            state.nodes.add(nodeid)
        return state

    for event in events:
        payload = event.get("payload") or {}
        if not isinstance(payload, dict):
            continue
        stamp = event.get("ts_utc")
        if isinstance(stamp, str):
            with suppress(ValueError):
                stamps.append(datetime.strptime(stamp, _TS))
        kind = event.get("kind")
        path = _file_of(payload)
        nodeid = _nodeid(payload)
        if not path:
            continue
        if kind == "collection.finish":
            state_for(path, nodeid)
        elif kind == "test.begin":
            state_for(path, nodeid).began.add(nodeid or path)
        elif kind == "test.end":
            state_for(path, nodeid).ended.add(nodeid or path)
        elif kind == "outcome" and nodeid and payload.get("outcome") == "failed":
            state_for(path, nodeid).failed = True

    for path in _selection_files(manifest):
        files.setdefault(path, FileState(path=path))

    if not files:
        raise ResumeError(f"run {run_path.name} measured no files")

    elapsed = (max(stamps) - min(stamps)).total_seconds() if len(stamps) > 1 else 0.0
    record = refine_killer(from_run_exit(_exit_payload(events)), manifest.get("memguard_receipt"))
    report = Report(
        run=run_path.name,
        stage=str(manifest.get("stage") or "unknown"),
        files=files,
        elapsed_s=elapsed,
        command=resume_command(manifest, sorted(path for path, one in files.items() if one.owed)),
        killer={**record, "elapsed_s": record.get("elapsed_s") or round(elapsed, 1)},
    )
    return report


def _exit_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    """The last `run.exit` payload, or {} — a hard kill never writes one."""
    for event in reversed(events):
        if event.get("kind") == "run.exit":
            payload = event.get("payload")
            return payload if isinstance(payload, dict) else {}
    return {}


def resume_command(manifest: dict[str, Any], remaining: list[str]) -> list[str]:
    """The recorded command with its selection replaced by the files still owed."""
    command = [str(token) for token in manifest.get("command") or []]
    drop = Counter(str(token) for token in manifest.get("selection_inputs") or [])
    kept: list[str] = []
    for token in command:
        if drop[token] > 0:
            drop[token] -= 1
            continue
        kept.append(token)
    return kept + remaining


def _named(label: str, paths: list[str]) -> str:
    if not paths:
        return f"{label}: 0 files"
    return f"{label}: {len(paths)} files ({' '.join(paths)})"


def render(report: Report) -> str:
    counts = {
        status: len(report.named(status))
        for status in (FINISHED, FAILED, DONE_PARTIAL, NOT_STARTED)
    }
    lines = [
        f"run: {report.run}  stage: {report.stage}",
        # The question the lane could not answer: cap, timeout, memory, or the child itself.
        killer_line(
            {**report.killer, "termination": report.killer.get("termination") or "unreported"}
        ),
        "files: "
        f"{len(report.files)} measured "
        f"({counts[FINISHED]} {FINISHED}, {counts[FAILED]} {FAILED}, "
        f"{counts[DONE_PARTIAL]} {DONE_PARTIAL}, {counts[NOT_STARTED]} {NOT_STARTED})",
        _named(FINISHED, report.named(FINISHED)),
        _named(FAILED, report.named(FAILED)),
        _named(DONE_PARTIAL, report.named(DONE_PARTIAL)),
        _named(NOT_STARTED, report.named(NOT_STARTED)),
    ]
    rate = report.rate
    if rate is None:
        lines.append(f"observed: {report.elapsed_s:.1f}s of events, no file finished inside it")
    else:
        lines.append(
            f"observed: {report.elapsed_s:.1f}s of events, {report.finished} files finished "
            f"({rate:.2f} files/s)"
        )
        remaining = report.remaining()
        if remaining:
            lines.append(
                f"resume: {len(remaining)} files left; at {rate:.2f} files/s that is "
                f"~{len(remaining) / rate:.0f}s of shard"
            )
    remaining = report.remaining()
    if not remaining:
        lines.append(f"nothing to resume: all {len(report.files)} files {FINISHED}")
        return "\n".join(lines) + "\n"
    lines.append("resume command:")
    lines.append(" ".join(report.command))
    return "\n".join(lines) + "\n"


def newest_run(root: Path) -> str:
    """`CURRENT` is published before the child starts, so a killed run still owns it."""
    pointer = root / "CURRENT"
    if pointer.is_file():
        candidate = pointer.read_text(encoding="utf-8").strip()
        if RUN_DIR_NAME.fullmatch(candidate) and (root / candidate).is_dir():
            return candidate
    if root.is_dir():
        named = sorted(
            path.name
            for path in root.iterdir()
            if path.is_dir() and not path.is_symlink() and RUN_DIR_NAME.fullmatch(path.name)
        )
        if named:
            return named[-1]
    raise ResumeError("no observed run: give a run id, or run something through observe first")


def _locate(reference: str | None) -> Path:
    root = run_root()
    if reference in (None, "", "current"):
        reference = newest_run(root)
    if not RUN_DIR_NAME.fullmatch(reference):
        raise ResumeError(f"invalid run id {reference!r}")
    path = root / reference
    if not path.is_dir():
        raise ResumeError(f"unknown run {reference}")
    return path


def resume_main(argv: list[str]) -> int:
    write: str | None = None
    print_command = False
    refs: list[str] = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--write":
            if index + 1 >= len(argv):
                print(USAGE_HINT, file=sys.stderr)
                return 2
            write = argv[index + 1]
            index += 2
            continue
        if arg == "--print-command":
            print_command = True
            index += 1
            continue
        if arg.startswith("-"):
            print(USAGE_HINT, file=sys.stderr)
            return 2
        refs.append(arg)
        index += 1
    if len(refs) > 1:
        print(USAGE_HINT, file=sys.stderr)
        return 2
    try:
        report = measure(_locate(refs[0] if refs else None))
    except ResumeError as error:
        print(f"observer error: {error}", file=sys.stderr)
        return 2
    remaining = report.remaining()
    if write is not None and remaining:
        try:
            Path(write).write_text("\n".join(remaining) + "\n", encoding="utf-8")
        except OSError as error:
            print(f"observer error: cannot write {write}: {error}", file=sys.stderr)
            return 2
    if print_command:
        if remaining:
            sys.stdout.write(" ".join(report.command) + "\n")
    else:
        sys.stdout.write(render(report))
    return 1 if remaining else 0
