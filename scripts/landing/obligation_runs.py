"""Run verify-changed's derived obligation checks: one child each, its own exit code."""

from __future__ import annotations

import shlex
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _run_command(command: str, run: Callable[..., Any], *, root: Path) -> tuple[int, float]:
    argv = tuple(shlex.split(command))
    started = time.monotonic()
    done = run(argv, cwd=root, check=False)
    return done.returncode, time.monotonic() - started


def run_obligation_checks(
    commands: tuple[str, ...], run: Callable[..., Any], *, root: Path = ROOT
) -> int:
    worst = 0
    for command in commands:
        code, seconds = _run_command(command, run, root=root)
        if code < 0:
            code = 128 - code
        state = "green" if code == 0 else f"red, exit {code}"
        print(f"verify-changed: derived check {command} — {state} · {seconds:.1f} s")
        worst = max(worst, code)
    return worst
