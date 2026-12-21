"""Explicit runner and per-runner mode options for `observe run`."""

from __future__ import annotations

from dataclasses import dataclass

MODES = ("discovery", "execute")
RUNNERS = ("auto", "pytest", "playwright", "vitest", "generic")


@dataclass(frozen=True)
class RunOptions:
    runner: str = "auto"
    playwright_mode: str | None = None
    playwright_ports: tuple[int, ...] = ()
    vitest_mode: str | None = None
    #: Seconds between progress lines in `observe run`; 0 disables them.
    progress_every: float = 30.0


def parse_run_options(args: list[str]) -> tuple[list[str], RunOptions]:
    """Strip runner flags before the generic run-argument parser sees them."""
    runner = "auto"
    mode: str | None = None
    vitest_mode: str | None = None
    progress_every = 30.0
    ports: list[int] = []
    remaining: list[str] = []
    if not args:
        return [], RunOptions()
    remaining.append(args[0])
    index = 1
    while index < len(args) and args[index] != "--":
        flag = args[index]
        if flag == "--input":
            if index + 1 >= len(args):
                raise ValueError("--input needs NAME=PATH")
            remaining.extend(args[index : index + 2])
            index += 2
            continue
        if flag not in {
            "--runner",
            "--playwright-mode",
            "--playwright-port",
            "--vitest-mode",
            "--progress-every",
        }:
            raise ValueError(f"unknown run option: {flag}")
        if index + 1 >= len(args):
            raise ValueError(f"{flag} needs a value")
        value = args[index + 1]
        if flag == "--runner":
            if value not in RUNNERS:
                raise ValueError(f"unknown runner: {value}")
            runner = value
        elif flag == "--playwright-mode":
            if value not in MODES:
                raise ValueError(f"unknown playwright mode: {value}")
            mode = value
        elif flag == "--vitest-mode":
            if value not in MODES:
                raise ValueError(f"unknown vitest mode: {value}")
            vitest_mode = value
        elif flag == "--progress-every":
            try:
                progress_every = float(value)
            except ValueError as error:
                raise ValueError(f"invalid progress interval: {value}") from error
            if progress_every < 0:
                raise ValueError(f"invalid progress interval: {value}")
        else:
            try:
                port = int(value)
            except ValueError as error:
                raise ValueError(f"invalid playwright port: {value}") from error
            if not 1 <= port <= 65535:
                raise ValueError(f"invalid playwright port: {value}")
            if port not in ports:
                ports.append(port)
        index += 2
    if mode is not None and runner != "playwright":
        raise ValueError("playwright mode requires --runner playwright")
    if ports and runner != "playwright":
        raise ValueError("playwright ports require --runner playwright")
    if vitest_mode is not None and runner != "vitest":
        raise ValueError("vitest mode requires --runner vitest")
    if mode is not None and runner == "vitest":
        raise ValueError("playwright mode requires --runner playwright")
    if runner == "playwright" and mode is None:
        raise ValueError("--runner playwright requires --playwright-mode discovery|execute")
    if runner == "vitest" and vitest_mode is None:
        raise ValueError("--runner vitest requires --vitest-mode discovery|execute")
    options = RunOptions(runner, mode, tuple(ports), vitest_mode, progress_every)
    return [*remaining, *args[index:]], options
