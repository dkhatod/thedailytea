"""Where the one lane ledger is, and who holds a path: resolution, not policy.

A claim is a fact about this clone, so the two questions this module answers are *which
directory is the ledger* and *which processes are the lanes*. Both are checkouts and
processes, not opinions: `$TDTOBS_LANES_DIR`, else `<git-common-dir>/tea-lanes`, so every
worktree of a clone shares one ledger and no claim is ever a file in a commit.

The **exit contract** lives here too, because it is the ledger's answer that exits 1: `0`
free or done, `1` a live claim held by someone else, `2` usage. A read that cannot parse a
claim row names the file instead of skipping it — a ledger that hides its own damage would
let `--check` say `free` over an unparsed claim.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import socket
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

HOST = socket.gethostname()

DEFAULT_TTL_MIN = 90.0
#: How long a claim may be quiet before `--prune` may call its owner gone. A lane reading eighty
#: branches commits nothing for an hour and looks exactly like a dead one, so silence alone is
#: never a death: the budget is the second witness.
DEFAULT_WINDOW_MIN = 90.0
#: Code paths one claim may hold. Documentation is recorded without consuming a slot.

LEDGER_NAME = "tea-lanes"
#: A claim is a promise about files. These make it a promise about a tree instead.

GIT_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
#: The processes a lane's command runs inside: a per-command `bash` exits in a second, the lane
#: does not. A claim's `pid` is the nearest ancestor that is not one of these.

WRAPPERS = frozenset({"sh", "bash", "zsh", "dash", "ksh", "fish", "make", "uv", "env"})

WRAPPER_PREFIXES = ("python",)


Claim = dict[str, Any]


class Refusal(Exception):
    """A path or lane that cannot be claimed, in the words a lane needs to fix it."""


# --- where the ledger is -----------------------------------------------------


def fail(message: str) -> int:
    print(f"[error] {message}", file=sys.stderr)
    return 2


# `scripts/` and the checkout are what this tool imports from, and neither is a package on
# this interpreter's path: a claim costs one `sys.path` insert, not an install.
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
# --- where the ledger is -----------------------------------------------------


def git_lines(*args: str) -> list[str]:
    """git's answer about `ROOT`, one line per question asked — all of them, or none."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV}
    result = proc.run(["git", "-C", str(ROOT), *args], env=env)
    if result.code != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def git_line(*args: str) -> str | None:
    """One line of git's answer about `ROOT`, or None when git cannot answer."""
    lines = git_lines(*args)
    return lines[0] if len(lines) == 1 else None


def lanes_dir() -> Path | None:
    """The one ledger this clone shares, or None when there is no clone to share it in."""
    override = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    common = git_line("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / LEDGER_NAME if common else None


def branch_name() -> str:
    """The clone's branch, or its detached commit, so a claim says where it was made."""
    return (
        git_line("symbolic-ref", "--short", "-q", "HEAD")
        or git_line("rev-parse", "--short", "HEAD")
        or ""
    )


def ledger_and_branch() -> tuple[Path | None, str]:
    """The ledger and the branch from one `git` call: a claim needs both, and pays once."""
    override = os.environ.get("TDTOBS_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser(), branch_name()
    answer = git_lines(
        "rev-parse", "--path-format=absolute", "--git-common-dir", "--abbrev-ref", "HEAD"
    )
    return (Path(answer[0]) / LEDGER_NAME, answer[1]) if len(answer) == 2 else (None, branch_name())


def process_table() -> dict[int, tuple[int, str]]:
    """One read of every process: pid -> (parent, lower-case command name).

    One call, not one per hop: the whole ancestor chain is walked in memory afterwards.
    An empty table means this host cannot be asked, and then a claim's pid proves nothing.
    """
    result = proc.run(("ps", "-axo", "pid=,ppid=,comm="))
    if result.code != 0:  # pragma: no cover - no ps on this host
        return {}
    table: dict[int, tuple[int, str]] = {}
    for line in result.stdout.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            parent, command = int(fields[1]), fields[2].rsplit("/", 1)[-1]
            table[int(fields[0])] = (parent, command.lstrip("-").lower())
    return table


def wrapper(command: str) -> bool:
    """Whether a process is one this lane's command runs inside, rather than the lane itself."""
    return command in WRAPPERS or command.startswith(WRAPPER_PREFIXES)


def owner() -> int:
    """The pid of the lane this command runs for: its nearest ancestor that is not a wrapper.

    `os.getpid()` is this `python`, dead before the next prompt, and `os.getsid(0)` is no better:
    the harness forks a fresh session leader for every command, so a claim recorded the session
    read `stale` a command later (measured: `os.getsid(0)` was 15884 in one command and 16010 in
    the next, while the agent above them was 41754 both times). The agent or terminal is the
    thing that outlives the command, so the claim asks the process table for it instead.
    """
    table = process_table()
    pid = os.getpid()
    # Never return `pid` itself: this `python` is the command, dead before the next prompt.
    # When the chain ends at init inside wrappers (a detached shell re-parents pytest to 1),
    # the outermost ancestor we saw outlives us; when the table cannot be read, the session
    # leader is the shared identity of every process in this command, and the parent is the
    # last resort. The old fallback returned `os.getpid()` and the claim read `stale`
    # (pid gone) a command later -- measured in the full scripts/tests run at 09:32.
    best = os.getppid() or pid
    if not table:
        try:
            return os.getsid(0) or best
        except (AttributeError, OSError):  # pragma: no cover - not POSIX
            return best
    for _ in range(16):
        entry = table.get(pid)
        if entry is None:
            return best
        parent, command = entry
        if not wrapper(command):
            return pid
        if parent <= 1:
            break
        best = parent
        pid = parent
    return best


# --- reading the rows --------------------------------------------------------


def ledger_files() -> tuple[Path | None, list[Path]]:
    """The ledger directory and its claim files; a missing directory is an empty ledger."""
    directory = lanes_dir()
    if directory is None or not directory.is_dir():
        return directory, []
    return directory, sorted(directory.glob("*.json"))


def read_claims(files: list[Path]) -> tuple[list[Claim], list[str]]:
    """Every readable claim, and the file names of those that are not readable.

    A claim file a lane cannot read is named rather than skipped in silence: a ledger that
    hides its own damage would let `--check` say `free` while a claim sits there unparsed.
    """
    claims: list[Claim] = []
    broken: list[str] = []
    for path in files:
        try:
            record = json.loads(path.read_text())
            if not (
                isinstance(record, dict)
                and isinstance(record.get("lane"), str)
                and isinstance(record.get("paths"), list)
                and isinstance(record.get("started"), str)
                and isinstance(record.get("pid"), int)
            ):
                raise ValueError("wrong shape")
        except (OSError, ValueError):
            broken.append(path.name)
            continue
        record["source"] = path.name
        claims.append(record)
    return claims, broken


def mine(claim: Claim, lane: str | None, me: int) -> bool:
    """Whether this claim is the caller's: by the name they gave, or by the lane they run in."""
    by_name = bool(lane) and claim["lane"] == lane
    return by_name or (claim.get("host") == HOST and claim["pid"] == me)


# --- the content behind the names -------------------------------------------


# --- how old a row is, and whether it still holds ----------------------------


def alive(pid: int) -> bool:
    """A process that exists, whether or not this user may signal it."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return True


# --- what may be claimed -----------------------------------------------------


def minutes_since(started: str) -> float:
    """How long ago a claim started; a clock that cannot be read counts as infinitely old."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return float("inf")
    return (dt.datetime.now() - start).total_seconds() / 60


def age(minutes: float) -> str:
    """The age a lane reads: how long they have held it, not only that they hold it."""
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{int(minutes)}m ago"
    if minutes < 60 * 24:
        hours, rest = divmod(int(minutes), 60)
        return f"{hours}h {rest}m ago" if rest else f"{hours}h ago"
    days, rest = divmod(int(minutes), 60 * 24)
    return f"{days}d {rest}h ago" if rest else f"{days}d ago"


def stale_reason(claim: Claim, ttl: float) -> str | None:
    """Why a claim no longer holds a path, or None while it does.

    The pid is only judged when the claim was made on this machine: another host's process
    table says nothing about this one, so its claim lives until the clock expires it.
    """
    minutes = minutes_since(claim["started"])
    if minutes > ttl:
        return f"age {age(minutes)}"
    if claim.get("host") == HOST and not alive(claim["pid"]):
        return f"pid {claim['pid']} gone"
    return None
