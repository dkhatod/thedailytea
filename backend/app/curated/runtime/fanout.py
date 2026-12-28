"""Parallel fan-out for independent pure compose trials, over forked worker processes.

The curated walk composes trials that do not depend on each other: the scale steps of one
candidate (`search.best_at`), the endings the settle's fill ladder measures for one body
(`settle_ends._fill_settled`). Each is a pure function of the frozen request (style, facts,
cuts, editorial plan, frame, candidate, step), so a trial can run in a child process.

**The design, and why.** A batch forks the current (already warm) worker process — imports,
style, facts and the request's measure memo are inherited copy-on-write, so no input is
pickled and a child starts in milliseconds. Children run a slice of the batch's closures and
send their results back through a pipe; the parent collects every result by input order, so
the walk's own order is the only order that exists and no result can depend on which child
finished first. Each child exits after its slice and the parent reaps it in `finally`
(`reap`: join, then terminate and join a child still alive); children are daemons so none
outlives an abruptly killed parent. A child that raises is re-run serially in the parent,
which raises the original exception unchanged (no pickled exception loses its type). A child
that exits without a result (EOF) is not re-run: that death is not deterministic, so it
raises `RuntimeError`; a child that does not answer within `RECV_TIMEOUT_S` raises
`TimeoutError` and the `finally` cleanup still terminates and joins it.

**The width is the profile's compose rung, defaulting to serial.** `harness/harness.toml`
owns `[profile.<name>] compose_workers` under the same selection (`TDTOBS_PROFILE` > `CI` >
the owner-hold file > the table default); `max_njobs` is pytest CPU admission, not compose
width. An absent table or row composes serially. `TDT_COMPOSE_WORKERS` (declared in
`Settings`) overrides the rung for one run; `.env` or injected `Settings` reaches the
executor through `Settings.compose_workers` when the process environment is unset.

**Memory is accounted across the whole process tree.** A forked child inherits the parent's
Python heap copy-on-write, but walking objects and refcounts dirties it: each live child
carries ~250-320 MB of private physical footprint, not shared pages. Measured day-2026-11-30
fresh processes (macOS phys_footprint summed over parent and children / parent `ru_maxrss`):
A4 width 1 = 278.7/315.6 MB; width 2 = 901.7/969.3 MB; width 3 = 1033.3/1173.7 MB (parent
332.3/400.5, child 250.3/269.5); phone width 3 = 1259.7/1359.3 MB. The <=350 MB per-frame
budget holds only serial, so profiles default `compose_workers = 1`; explicit fan-out pays
that measured tree cost and stays bounded by `MAX_WORKERS = 8`.
"""

from __future__ import annotations

import contextlib
import multiprocessing as mp
import os
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol, TypeVar

T = TypeVar("T")

#: The widest fan-out any rung may ask for: 8 children cover the largest scale ladder and
#: bound the copy-on-write memory a single compose request can multiply.
MAX_WORKERS = 8
TABLE = Path(__file__).resolve().parents[4] / "harness" / "harness.toml"
ENV = "TDT_COMPOSE_WORKERS"
#: How long the parent waits for one child's result before raising `TimeoutError`.
RECV_TIMEOUT_S = 300.0
#: How long `reap` waits for a child to exit before terminating it.
JOIN_TIMEOUT_S = 10.0


class Executor(Protocol):
    """The seam the walk composes through; a test drives a fake one, never a real pool."""

    width: int

    def map(self, tasks: Sequence[Callable[[], T]]) -> list[T]: ...


class SerialExecutor:
    """The one-worker executor: the parent runs every task in order, nothing forks."""

    width = 1

    def map(self, tasks: Sequence[Callable[[], T]]) -> list[T]:
        return [task() for task in tasks]


class ProcessExecutor:
    """Fork-per-batch workers over the parent's warm memory (see the module docstring)."""

    def __init__(self, width: int, timeout: float = RECV_TIMEOUT_S) -> None:
        self.width = max(1, min(MAX_WORKERS, int(width)))
        self.timeout = timeout

    def map(self, tasks: Sequence[Callable[[], T]]) -> list[T]:
        batch = list(tasks)
        if self.width <= 1 or len(batch) <= 1:
            return [task() for task in batch]
        workers = min(self.width, len(batch))
        context = mp.get_context("fork")
        indices = slice_indices(len(batch), workers)
        chunks = [[batch[index] for index in one] for one in indices]
        arrivals: list[tuple[Sequence[int], Sequence[Any]]] = []
        processes: list[Any] = []
        connections: list[Any] = []
        try:
            for chunk in chunks:
                parent, child = context.Pipe(duplex=False)
                # daemon: a child that spawns nothing must not outlive an abruptly killed parent.
                process = context.Process(target=_run_slice, args=(child, chunk), daemon=True)
                process.start()
                child.close()
                processes.append(process)
                connections.append(parent)
            for worker, parent in enumerate(connections):
                if not parent.poll(self.timeout):
                    raise TimeoutError(
                        f"compose fan-out worker {worker} did not answer in {self.timeout}s"
                    )
                try:
                    status, *rest = parent.recv()
                except EOFError as exc:
                    # A child that died without a result is not re-run: unlike a raised
                    # exception, its death is not deterministic.
                    raise RuntimeError("compose fan-out worker exited without a result") from exc
                if status != "ok":
                    # Deterministic failure: re-run this slice serially so the parent raises
                    # the exact exception the serial walk would have raised.
                    for task in chunks[worker]:
                        task()
                    raise RuntimeError(  # pragma: no cover - serial re-run raises first
                        f"compose fan-out worker failed: {rest[0]}: {rest[1]}"
                    )
                arrivals.append((indices[worker], rest[0]))
        finally:
            for parent in connections:
                parent.close()
            reap(processes)
        return place(arrivals, len(batch))


def slice_indices(count: int, width: int) -> list[list[int]]:
    """The input indices each worker carries: strided slices (`worker`, `worker + width`, ...)."""
    workers = min(max(1, int(width)), max(1, count))
    return [list(range(worker, count, workers)) for worker in range(workers)]


def place[T](arrivals: Sequence[tuple[Sequence[int], Sequence[T]]], count: int) -> list[T]:
    """Place each `(indices, values)` arrival at its input index, in whatever order it arrived."""
    out: list[Any] = [None] * count
    for indices, values in arrivals:
        for index, value in zip(indices, values, strict=True):
            out[index] = value
    return out


def reap(processes: Sequence[Any], timeout: float = JOIN_TIMEOUT_S) -> None:
    """Join every child, then terminate and join any still alive past the timeout."""
    for process in processes:
        process.join(timeout=timeout)
        if process.is_alive():
            process.terminate()
            process.join(timeout=timeout)


def _run_slice(child: Any, chunk: Sequence[Callable[[], Any]]) -> None:
    """One child's slice: run every task in order, send the values or the failure."""
    try:
        values = [task() for task in chunk]
        child.send(("ok", values))
    except BaseException as exc:
        with contextlib.suppress(Exception):  # broken pipe: the parent re-raises serially
            child.send(("error", type(exc).__name__, str(exc), traceback.format_exc()))
    finally:
        child.close()


def resolve_width(configured: int | None = None) -> int:
    """The fan-out width for this process: explicit > env > the capacity rung.

    A `.env`/`Settings` width is the app layer's to supply (`app.compose_families.compose_workers`)
    and reaches here as `configured`: the curated engine imports no app layer, so no
    `app.config` import lives below this contract.
    """
    if configured is not None and configured > 0:
        return min(MAX_WORKERS, int(configured))
    raw = os.environ.get(ENV, "").strip()
    if raw.isdigit() and int(raw) > 0:
        return min(MAX_WORKERS, int(raw))
    return _capacity_width()


def _capacity_width() -> int:
    """Read the profile's `compose_workers` rung for this process (serial when absent)."""
    if not TABLE.is_file():
        return 1
    import tomllib

    try:
        data = tomllib.loads(TABLE.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # pragma: no cover - unreadable table composes serially
        return 1
    profiles: dict[str, Any] = dict(data.get("profile", {}))
    named = os.environ.get("TDTOBS_PROFILE", "").strip()
    if named:
        rung = named
    elif os.environ.get("CI"):
        rung = "ci"
    elif (Path.home() / ".tdt" / "owner-active").exists():
        rung = "laptop-shared"
    else:
        rung = str(data.get("capacity", {}).get("profile", "laptop-shared"))
    row = profiles.get(rung)
    if isinstance(row, dict) and "compose_workers" in row:
        return min(MAX_WORKERS, max(1, int(row["compose_workers"])))
    return 1


def executor(width: int | None = None) -> Executor:
    """One request's executor: serial at width 1, else forked workers."""
    resolved = resolve_width(width)
    return SerialExecutor() if resolved <= 1 else ProcessExecutor(resolved)
