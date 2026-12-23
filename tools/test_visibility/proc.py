"""Run a child process with one documented exit contract for product tests."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TIMEOUT = 124
MISSING = 127
UNAVAILABLE = 126


@dataclass(frozen=True)
class Ran:
    code: int
    stdout: str | bytes
    stderr: str | bytes
    argv: tuple[str, ...] = ()
    text: bool = True

    @property
    def ok(self) -> bool:
        return self.code == 0

    @property
    def timed_out(self) -> bool:
        return self.code == TIMEOUT

    @property
    def missing(self) -> bool:
        return self.code == MISSING

    @property
    def unavailable(self) -> bool:
        return self.code in (MISSING, UNAVAILABLE)

    @property
    def text_out(self) -> str | None:
        if not self.text or not isinstance(self.stdout, str):
            return None
        return self.stdout

    @property
    def output(self) -> str:
        if isinstance(self.stdout, bytes) or isinstance(self.stderr, bytes):
            raise TypeError("output is for text runs; read .stdout and .stderr")
        return f"{self.stdout}{self.stderr}"


def run(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float | None = None,
    to_log: Path | None = None,
    input: bytes | str | None = None,
    text: bool = True,
) -> Ran:
    command = [str(word) for word in argv]
    empty: str | bytes = "" if text else b""
    streams: dict[str, Any] = {"capture_output": True, "text": text}
    handle = None
    if to_log is not None:
        handle = to_log.open("w" if text else "wb")
        streams = {"stdout": handle, "stderr": subprocess.STDOUT, "text": text}
    if input is not None:
        streams["input"] = input
    try:
        done = subprocess.run(
            command,
            cwd=cwd,
            env=None if env is None else dict(env),
            timeout=timeout,
            check=False,
            **streams,
        )
    except subprocess.TimeoutExpired:
        return Ran(TIMEOUT, empty, empty, tuple(command), text=text)
    except OSError as exc:
        absent = f"no such tool: {command[0]}\n"
        if isinstance(exc, FileNotFoundError):
            mode_absent = absent if text else absent.encode()
            return Ran(MISSING, empty, mode_absent, tuple(command), text=text)
        detail = f"could not run {command[0]}: {exc}\n"
        mode_detail = detail if text else detail.encode()
        return Ran(UNAVAILABLE, empty, mode_detail, tuple(command), text=text)
    finally:
        if handle is not None:
            handle.close()
    return Ran(
        done.returncode, done.stdout or empty, done.stderr or empty, tuple(command), text=text
    )
