"""A run in flight, as lines a human watching — and a reader after the kill — can read.

Measured 13 Dec 2026, in two lanes. A 60 s stack dump printed `dataclasses._replace` and
`<invalid frame>` with no nodeid, and a lane spent 20 minutes auditing `page_end.py`. A
second lane asked "who killed it" and nothing on disk could answer. Both are the same
absence: a run had no *current step* you could read from outside.

The one process that survives every child death is `observe run`, so it is the only
writer of `<run>/progress.txt`. It never invents an observation: every line is derived
from `<run>/events.jsonl`, which `EventWriter.emit` appends with one unbuffered
`os.write` per event — the same file `observe resume` measures a killed run from
(see `resume.py`, "a summary is a claim, the events are the observation"). So a run that
dies takes nothing with it that had not already landed here.

Two rules, both enforced by `test_visibility_progress.py`:

- **an unnamed phase is named, never blank.** A `phase.begin` without a nodeid prints
  `<unattributed>`; no path may write a phase line with an empty node while a test runs.
- **the counts are unit-stable.** `done/total` are distinct nodeids, not per-worker
  events, because under xdist every worker collects the whole selection: a count of
  events would double with the worker count and answer nothing.
"""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROGRESS_FILE = "progress.txt"
UNATTRIBUTED = "<unattributed>"


@dataclass(frozen=True)
class Progress:
    """One worker's current step, with the run's counts beside it."""

    elapsed_s: float
    worker: str
    phase: str | None
    nodeid: str | None
    done: int
    total: int
    workers: int


def worker_label(worker_id: str) -> str:
    """`gw0` (pytest-xdist's workerid) reads as `w0`, like the brief and the log."""
    return f"w{worker_id[2:]}" if worker_id.startswith("gw") else worker_id


def render(one: Progress) -> str:
    """`[progress 12s] w0 call backend/tests/test_x.py::test_y 5/60 done 2 workers`."""
    where = f"{one.worker} {one.phase} {one.nodeid}" if one.phase else f"{one.worker} idle"
    plural = "worker" if one.workers == 1 else "workers"
    return (
        f"[progress {int(one.elapsed_s)}s] {where} "
        f"{one.done}/{one.total} done {one.workers} {plural}"
    )


class Reader:
    """Incremental tail of `events.jsonl`: never rewinds, never raises, never invents."""

    def __init__(self, events: Path, *, started: float | None = None) -> None:
        self.path = events
        self.started = time.monotonic() if started is None else started
        self._offset = 0
        self._rest = ""
        self._worker_by_pid: dict[int, str] = {}
        self._open: dict[int, tuple[str, str]] = {}
        self._collected: set[str] = set()
        self._ended: set[str] = set()

    def update(self) -> list[Progress]:
        self._consume()
        return self._lines()

    def _consume(self) -> None:
        try:
            with self.path.open("rb") as handle:
                handle.seek(self._offset)
                chunk = handle.read()
                self._offset = handle.tell()
        except OSError:
            return  # not created yet, or unreadable: the next tick tries again
        if not chunk:
            return
        text = self._rest + chunk.decode("utf-8", "replace")
        lines = text.split("\n")
        self._rest = lines.pop()  # a kill can cut the line being written; keep it
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                self._apply(event)

    def _apply(self, event: dict[str, Any]) -> None:
        pid = event.get("pid")
        payload = event.get("payload") or {}
        if not isinstance(pid, int) or not isinstance(payload, dict):
            return
        kind = event.get("kind")
        nodeid = payload.get("nodeid")
        if kind == "worker.identity":
            self._worker_by_pid[pid] = worker_label(str(payload.get("worker_id") or "?"))
        elif kind == "collection.finish":
            if isinstance(nodeid, str) and nodeid:
                self._collected.add(nodeid)
        elif kind == "phase.begin":
            named = nodeid.strip() if isinstance(nodeid, str) else ""
            self._open[pid] = (str(event.get("phase") or "?"), named or UNATTRIBUTED)
        elif kind == "phase.end":
            if (self._open.get(pid) or (None,))[0] == event.get("phase"):
                self._open.pop(pid, None)
        elif kind == "test.end":
            if isinstance(nodeid, str) and nodeid:
                self._ended.add(nodeid)
            self._open.pop(pid, None)

    def _lines(self) -> list[Progress]:
        elapsed = time.monotonic() - self.started
        done, total = len(self._ended), len(self._collected)
        workers = sorted(set(self._worker_by_pid.values()))
        # Under xdist the controller receives every worker's logstart/logreport, so its own
        # `phase.begin` names a test another worker is running: printing it would put one
        # test on two workers. The controller executes nothing, so it is dropped - and it is
        # not a worker in the count either. A plain run has no `w` identity and keeps its
        # `master` line.
        real = {label for label in workers if label.startswith("w")}
        count = len(real) if real else len(workers)
        busy = [
            (pid, state)
            for pid, state in sorted(
                self._open.items(), key=lambda item: self._worker_by_pid.get(item[0], "~")
            )
            if not (real and self._worker_by_pid.get(pid) not in real)
        ]
        if not busy:
            return [Progress(elapsed, "master", None, None, done, total, count or 1)]
        return [
            Progress(
                elapsed,
                self._worker_by_pid.get(pid, f"pid{pid}"),
                phase,
                nodeid,
                done,
                total,
                count or 1,
            )
            for pid, (phase, nodeid) in busy
        ]


class Reporter:
    """Print the current block every `every` seconds, to stderr and to `progress.txt`.

    Both writes are one `os.write` on an fd, so the SIGTERM handler in `run_core` can
    append the same line while the tick thread sleeps: there is no buffered encoder and
    no lock for a signal to arrive inside.
    """

    def __init__(
        self,
        run_path: Path,
        *,
        every: float,
        started: float | None = None,
        stream_fd: int = 2,
    ) -> None:
        self.every = every
        self.reader = Reader(run_path / "events.jsonl", started=started)
        self.path = run_path / PROGRESS_FILE
        self._stream_fd = stream_fd
        self._fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._current = ""
        self._stopped_for_kill = False
        self._finished = False

    def start(self) -> None:
        if self.every <= 0:
            return
        self._thread = threading.Thread(target=self._loop, name="tdt-progress", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.every):
            self.tick()

    def tick(self) -> str:
        """Read the tail, render every busy worker, publish the block. Never raises."""
        if self._stopped_for_kill:
            # The signal handler wrote the last observation, marked. A tick after it would
            # leave a bare line below the kill line, and `tail -1` would stop naming the
            # test that was running when the run died.
            return self._current
        try:
            self._current = "\n".join(render(one) for one in self.reader.update())
        except Exception:  # a reader bug must never turn an observed run unknown
            return self._current
        self.write(self._current)
        return self._current

    def write(self, text: str) -> None:
        if not text:
            return
        data = (text + "\n").encode("utf-8", "replace")
        for fd in (self._fd, self._stream_fd):
            with suppress(OSError):
                os.write(fd, data)

    def current(self) -> str:
        return self._current

    def kill_line(self, name: str) -> str:
        """The last observation, marked. One line, so `tail -1` names the test."""
        self._stopped_for_kill = True
        last = (self._current.splitlines() or ["[progress] no line written yet"])[-1]
        return f"{last} <- killed: {name}"

    def finish(self) -> None:
        """Close without a parting line.

        A final tick was written here, and it printed `[progress 0s] master idle 1/1 done` for
        every fast run -- a line that says nothing a lane asked for, on stderr, in a suite whose
        contract is "one line on stdout, nothing on stderr" (test_cli_split caught it, 13 Dec).
        The observation a reader needs already exists: `stop()` leaves `_current` for the summary,
        and a kill writes its own marked line. So: nothing to say, nothing printed.
        """
        if self._finished:
            return
        self._finished = True
        self.stop()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None
        with suppress(OSError):
            os.close(self._fd)


def start(run_path: Path, every: float, started: float | None, enabled: bool) -> Reporter | None:
    """`None` when the run is not pytest or progress is off: one line at every call site."""
    if not enabled or every <= 0:
        return None
    reporter = Reporter(run_path, every=every, started=started)
    reporter.start()
    return reporter


def note_kill(reporter: Reporter | None, name: str) -> None:
    """Mark the last observation with the signal that ended the run. Safe on None."""
    if reporter is not None:
        reporter.write(reporter.kill_line(name))


def finish(reporter: Reporter | None) -> None:
    if reporter is not None:
        reporter.finish()
