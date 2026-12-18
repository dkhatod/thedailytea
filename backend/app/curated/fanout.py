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

**The width is the machine's rung, not a constant here.** `harness/harness.toml` owns the
capacity rungs (`[profile.<name>] max_njobs`); this module reads that same table under the
same selection (`TDTOBS_PROFILE` > `CI` > the owner-hold file > the table default) so a
shared laptop keeps its two workers and `ci` uses its cores (capped at `MAX_WORKERS`). A
backend deployed without the harness table composes serially: one worker, the honest
default. `TDT_COMPOSE_WORKERS` (declared in `Settings`) overrides the rung for one run; a
value in `.env` or an injected `Settings` reaches the executor through
`Settings.compose_workers` when the process environment is unset.

**Memory is accounted per worker.** Each child is a copy-on-write fork that only writes its
own measure memo (bounded at `memo.MAX_MEASURED` entries) and one composed paper; the parent
pays one page-table copy per child. Peak RSS per worker was measured on the frozen bench pool
(`pool_sha 3227f638`, 17 Dec 2026, `TDT_COMPOSE_WORKERS` 1/2/4/8, n=1 warm issue, 50 ms poll):
the parent peaks at 428-469 MB, a fan-out child at 297-302 MB at widths 2/4/8 (the 8-worker
worst case is therefore parent + 8 x ~300 MB if every child touches its whole memo); the width
cap `MAX_WORKERS = 8` bounds that product. Measured data:
`records/studies/data/compose-prefix-cache-1/c5_rss.json`; the shared study is
`records/studies/compose-prefix-cache-1-2026-12-17.md`.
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
    """The fan-out width for this process: explicit > env > Settings > the capacity rung."""
    if configured is not None and configured > 0:
        return min(MAX_WORKERS, int(configured))
    raw = os.environ.get(ENV, "").strip()
    if raw.isdigit() and int(raw) > 0:
        return min(MAX_WORKERS, int(raw))
    from_settings = _settings_width()
    if from_settings > 0:
        return from_settings
    return _capacity_width()


def _settings_width() -> int:
    """`Settings.compose_workers` (0 when unset, or when configuration cannot load).

    The setting is declared with `TDT_COMPOSE_WORKERS` as its alias and reads `.env`; the
    environment check above already covers a live variable, so this is how a value in `.env`
    or an injected `Settings` reaches the executor.
    """
    try:
        from app.config import load_settings

        return min(MAX_WORKERS, max(0, int(load_settings().compose_workers)))
    except Exception:
        return 0


def _capacity_width() -> int:
    """Read the repo's capacity table for the rung this process is on (1 when absent)."""
    table = Path(__file__).resolve().parents[3] / "harness" / "harness.toml"
    if not table.is_file():
        return 1
    import tomllib

    try:
        data = tomllib.loads(table.read_text(encoding="utf-8"))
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
    if isinstance(row, dict) and "max_njobs" in row:
        return min(MAX_WORKERS, max(1, int(row["max_njobs"])))
    cores = os.cpu_count() or 1
    return min(MAX_WORKERS, max(1, cores))


def executor(width: int | None = None) -> Executor:
    """One request's executor: serial at width 1, else forked workers."""
    resolved = resolve_width(width)
    return SerialExecutor() if resolved <= 1 else ProcessExecutor(resolved)
