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
finished first. Each child exits after its slice and the parent reaps it in `finally`;
a child that dies is joined and terminated. A child that raises is re-run serially in the
parent, which raises the original exception unchanged (no pickled exception loses its type).

**The width is the machine's rung, not a constant here.** `harness/harness.toml` owns the
capacity rungs (`[profile.<name>] max_njobs`); this module reads that same table under the
same selection (`TDTOBS_PROFILE` > `CI` > the owner-hold file > the table default) so a
shared laptop keeps its two workers and `ci` uses its cores (capped at `MAX_WORKERS`). A
backend deployed without the harness table composes serially: one worker, the honest
default. `TDT_COMPOSE_WORKERS` (declared in `Settings`) overrides the rung for one run.

**Memory is accounted per worker.** Each child is a copy-on-write fork that only writes its
own measure memo (bounded at `memo.MAX_MEASURED` entries) and one composed paper; the parent
pays one page-table copy per child. The study records peak RSS per worker on the bench.
"""

from __future__ import annotations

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

    def __init__(self, width: int) -> None:
        self.width = max(1, min(MAX_WORKERS, int(width)))

    def map(self, tasks: Sequence[Callable[[], T]]) -> list[T]:
        batch = list(tasks)
        if self.width <= 1 or len(batch) <= 1:
            return [task() for task in batch]
        workers = min(self.width, len(batch))
        context = mp.get_context("fork")
        chunks = [batch[index::workers] for index in range(workers)]
        result: list[Any] = [None] * len(batch)
        processes: list[Any] = []
        connections: list[Any] = []
        try:
            for chunk in chunks:
                parent, child = context.Pipe(duplex=False)
                process = context.Process(target=_run_slice, args=(child, chunk), daemon=False)
                process.start()
                child.close()
                processes.append(process)
                connections.append(parent)
            for worker, parent in enumerate(connections):
                try:
                    status, *rest = parent.recv()
                except EOFError as exc:  # pragma: no cover - a child killed mid-batch
                    raise RuntimeError("compose fan-out worker exited without a result") from exc
                if status != "ok":
                    # Deterministic failure: re-run this slice serially so the parent raises
                    # the exact exception the serial walk would have raised.
                    for task in chunks[worker]:
                        task()
                    raise RuntimeError(  # pragma: no cover - serial re-run raises first
                        f"compose fan-out worker failed: {rest[0]}: {rest[1]}"
                    )
                for offset, value in enumerate(rest[0]):
                    result[worker + offset * workers] = value
        finally:
            for parent in connections:
                parent.close()
            for process in processes:
                process.join(timeout=10)
                if process.is_alive():  # pragma: no cover - a child stuck past its slice
                    process.terminate()
                    process.join(timeout=10)
        return result


def _run_slice(child: Any, chunk: Sequence[Callable[[], Any]]) -> None:
    """One child's slice: run every task in order, send the values or the failure."""
    try:
        values = [task() for task in chunk]
        child.send(("ok", values))
    except BaseException as exc:  # noqa: BLE001 - the parent re-runs to raise the exact type
        try:
            child.send(("error", type(exc).__name__, str(exc), traceback.format_exc()))
        except Exception:  # pragma: no cover - broken pipe: the parent re-raises serially
            pass
    finally:
        child.close()


def resolve_width(configured: int | None = None) -> int:
    """The fan-out width for this process: configured > env > the capacity rung > serial."""
    if configured is not None and configured > 0:
        return min(MAX_WORKERS, int(configured))
    raw = os.environ.get(ENV, "").strip()
    if raw.isdigit() and int(raw) > 0:
        return min(MAX_WORKERS, int(raw))
    return _capacity_width()


def _capacity_width() -> int:
    """Read the repo's capacity table for the rung this process is on (1 when absent)."""
    table = Path(__file__).resolve().parents[4] / "harness" / "harness.toml"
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
