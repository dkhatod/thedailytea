"""Run one selftest row command under its timeout, killing its process group on expiry."""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import time
from pathlib import Path


def run(
    command: str, cwd: Path, env: dict[str, str], limit: float
) -> tuple[subprocess.CompletedProcess[str], float]:
    started = time.monotonic()
    child = subprocess.Popen(  # noqa: S603
        shlex.split(command),
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = child.communicate(timeout=limit)
        code = child.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(child.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            child.kill()
        out, err = child.communicate()
        code = 124
    return (
        subprocess.CompletedProcess(
            args=shlex.split(command), returncode=code, stdout=out, stderr=err
        ),
        time.monotonic() - started,
    )
