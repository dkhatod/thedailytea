"""What a red selected run prints beside its counts: pytest's own failing lines, nothing rebuilt.
A bare `make tests` streams the child's output, so pytest's `FAILED …` short summary is in it; the
observed path (`verify-changed` wraps the child in `observe run`) writes that output into the run's
`logs/` instead and names the run on its last stderr line, so both are read here. Before this a red
gate printed one counts line, named no test, and `land_check` showed `selected 20 of 827`.
"""

from __future__ import annotations

import contextlib
import re
from pathlib import Path

#: How many failing tests a red run prints: enough to name the red, bounded so a suite with
#: hundreds of failures cannot bury the one line that carries the counts.
RED_SHOWN = 10
#: pytest's short-summary line: `FAILED <nodeid> - <reason>` or `ERROR <nodeid> …`.
SUMMARY = re.compile(r"^(?:FAILED|ERROR)\s+\S+")
#: `observe run`'s last stderr line, naming the run whose `logs/` hold the child's output.
RUN_PATH = re.compile(r"^summary=(\S+)/summary\.json$", re.M)
#: How much of an observer log to read: the short summary sits at its end.
TAIL_BYTES = 200_000
# why: a red selected run prints bounded excerpts beside its FAILED lines · tests_reds
ASSERTION_SHOWN = 4
# why: a giant repr must not bury the counts line · tests_reds
ASSERTION_WIDTH = 180
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
E_LINE = re.compile(r"^\s*E\s+(?P<body>.+?)\s*$")
EXC_LINE = re.compile(r"^\s*[A-Za-z_][\w.]*(?:Error|Exception)\s*:\s*(?P<body>.+?)\s*$")


def assertion_lines(
    text: str, limit: int = ASSERTION_SHOWN, width: int = ASSERTION_WIDTH
) -> list[str]:
    """Bounded pytest assertion/exception excerpts from the failure blocks."""
    found: list[str] = []
    for raw in text.splitlines():
        line = ANSI.sub("", raw).strip()
        body = ""
        for pattern in (E_LINE, EXC_LINE):
            match = pattern.match(line)
            if match:
                body = str(match.groupdict().get("body") or match.group(0)).strip()
                break
        if body and body[:width] not in found:
            found.append(body[:width])
        if len(found) >= limit:
            break
    return found


def red_lines(text: str, limit: int = RED_SHOWN) -> list[str]:
    """pytest's `FAILED`/`ERROR` lines plus bounded assertion excerpts, indented."""
    found: list[str] = []
    for line in text.splitlines():
        said = line.strip()
        if SUMMARY.match(said) and said not in found:
            found.append(said)
    lines = [f"   {one}" for one in found[:limit]]
    return lines + [f"   {one}" for one in assertion_lines(text)]


def with_observer_logs(text: str) -> str:
    """*text* plus the observer's child logs, when `observe run` wrapped the child and hid them."""
    named = RUN_PATH.search(text)
    if not named:
        return text
    logs = Path(named.group(1)) / "logs"
    for name in ("stdout.log", "stderr.log"):
        with contextlib.suppress(OSError), (logs / name).open("rb") as handle:
            handle.seek(max(0, logs.joinpath(name).stat().st_size - TAIL_BYTES))
            text += "\n" + handle.read().decode("utf-8", errors="replace")
    return text
