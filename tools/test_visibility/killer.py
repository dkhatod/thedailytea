"""Who ended a run, and what it cost — one owner, stdlib only.

A lane asked, in as many words: *"who killed it: my cap, the manager's timeout, memory,
or the child itself?"* Nothing on disk answered. `observe run` sees only the child's
wait status, which is enough to say `exit` or `signal:9` and nothing more — because a
memory cap and a timeout are both SIGKILL, and so is a stray `kill -9`.

One process does know: the guard that killed it. `scripts/memguard.sh` appends a receipt
line naming the cap, the peak and the reason (`KILLED FOR MEMORY … peak 4123 MB > cap
4000 MB`, `KILLED FOR TIMEOUT after 900s (peak 1188 MB)`). `run_core` records the
`MEMGUARD_RECEIPT` path on the manifest at start; this module reads that file's tail.

Two rules, because a receipt is appended across runs and never truncated:

- **a receipt may only refine a kill, never invent one.** A run that exited is `exit`
  however stale the receipt beside it, so a log left over from an earlier shard can
  never turn tonight's green into a kill.
- **only the numbers are printed**, never the receipt's raw text (it carries the command
  line of whatever run it last described).

`termination` is the brief's vocabulary: `exit | signal:<n> | cap | memory`.
"""

from __future__ import annotations

import os
import re
import resource
import signal
import sys
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any

CAPACITY = "cap"
MEMORY = "memory"
EXIT = "exit"
UNREPORTED = "unreported"

# The two lines `scripts/memguard.sh` writes, parsed for their numbers only. Kept as
# patterns rather than an import so this module stays stdlib-only for `resume.py`.
_MEMORY_RE = re.compile(
    r"MEMGUARD: KILLED FOR MEMORY .*?peak (?P<peak>\d+) MB > cap (?P<cap>\d+) MB"
)
_CAP_RE = re.compile(r"MEMGUARD: KILLED FOR TIMEOUT after (?P<cap>\d+)s")
_PEAK_RE = re.compile(r"peak (?P<peak>\d+) MB")
_RECEIPT_LIMIT = 8192


def peak_kb() -> int | None:
    """Peak RSS of everything this process reaped, in kB (macOS reports bytes)."""
    with suppress(Exception):
        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        return round(peak / 1024 if sys.platform == "darwin" else peak)
    return None


def observe_child(returncode: int, maxrss_kb: int | None) -> dict:
    """What `observe run` saw itself: a normal exit, or a number that names a signal."""
    peak = round(maxrss_kb / 1024) if maxrss_kb else None
    if returncode < 0:
        number = abs(returncode)
        try:
            reason = signal.Signals(number).name
        except ValueError:
            reason = f"signal {number}"
        return {
            "termination": f"signal:{number}",
            "signal": number,
            "reason": reason,
            "peak_mb": peak,
        }
    return {"termination": EXIT, "exit": returncode, "peak_mb": peak}


def for_child(returncode: int, wall_ms: int, receipt: object) -> dict:
    """The killer record for a child this process watched die, cost included."""
    record = observe_child(returncode, peak_kb())
    record["elapsed_s"] = round(wall_ms / 1000, 1)
    return refine(record, receipt if isinstance(receipt, str) else None)


def for_summary(
    payload: dict,
    receipt: str | None,
    *,
    killed: bool,
    wall_ms: int = 0,
    events: list[dict[str, Any]] | tuple[()] = (),
) -> dict:
    """What a summary publishes: an exit, or a killed record with its elapsed time."""
    record = from_run_exit(payload)
    if not killed:
        return record if record else {}
    if not record or record.get("termination") == EXIT:
        record = {**record, "termination": UNREPORTED}
    record = refine(record, receipt)
    if not isinstance(record.get("elapsed_s"), (int, float)) or isinstance(
        record.get("elapsed_s"), bool
    ):
        elapsed = _event_elapsed_s(events)
        if elapsed is None and wall_ms > 0:
            elapsed = round(wall_ms / 1000, 1)
        if elapsed is not None:
            record["elapsed_s"] = elapsed
    return record


def for_receipt(row: dict[str, Any]) -> dict:
    """The killer record a guarded command row carries, from its measured exit."""
    exit_code = _int(row.get("exit"))
    peak = _int(row.get("peak_mb"))
    seconds = _number(row.get("seconds"))
    base: dict[str, Any] = {"exit": exit_code, "peak_mb": peak, "elapsed_s": seconds}
    if exit_code == 124:
        return {**base, "termination": CAPACITY, "cap_s": _int(row.get("timeout_s"))}
    if exit_code == 137:
        return {**base, "termination": MEMORY, "cap_mb": _int(row.get("cap_mb"))}
    return {**base, "termination": EXIT}


def is_kill(record: object) -> bool:
    termination = record.get("termination") if isinstance(record, dict) else None
    return isinstance(termination, str) and bool(termination) and termination != EXIT


def stored(
    record: object,
    *,
    killed: bool,
    killed_count: int | None = None,
    wall_ms: int = 0,
) -> dict[str, Any]:
    """The run columns that persist who ended a run, its cap, and its lost seconds."""
    record = record if isinstance(record, dict) else {}
    term = record.get("termination") if isinstance(record.get("termination"), str) else None
    reason = record.get("reason") if isinstance(record.get("reason"), str) else None
    peak = _int(record.get("peak_mb"))
    if not killed:
        count = killed_count if isinstance(killed_count, int) else (0 if term == EXIT else None)
        return {
            "killer": term,
            "killer_reason": reason,
            "killer_cap_s": None,
            "killer_cap_mb": None,
            "killer_peak_mb": peak,
            "killed_s": None,
            "killed_count": count,
        }
    term = term if term and term != EXIT else UNREPORTED
    elapsed = _number(record.get("elapsed_s"))
    if elapsed is None and wall_ms > 0:
        elapsed = round(wall_ms / 1000, 1)
    count = killed_count if isinstance(killed_count, int) and killed_count > 0 else 1
    return {
        "killer": term,
        "killer_reason": reason,
        "killer_cap_s": _int(record.get("cap_s")) if term == CAPACITY else None,
        "killer_cap_mb": _int(record.get("cap_mb")) if term == MEMORY else None,
        "killer_peak_mb": peak,
        "killed_s": float(elapsed) if elapsed is not None else None,
        "killed_count": count,
    }


def fresh_heartbeat(events: list[dict[str, Any]]) -> bool:
    stamps: list[datetime] = []
    for event in events:
        if event.get("kind") != "heartbeat":
            continue
        stamp = _event_utc(event)
        if stamp is not None:
            stamps.append(stamp)
    if not stamps:
        return False
    age = (datetime.now(UTC) - max(stamps)).total_seconds()
    return 0 <= age < 6


def observer_dead(events: list[dict[str, Any]]) -> bool:
    pids = {
        event.get("pid")
        for event in events
        if event.get("kind") in {"run.begin", "stage.begin"} and isinstance(event.get("pid"), int)
    }
    return bool(pids) and all(pid_alive(pid) is False for pid in pids)


def pid_alive(pid: object) -> bool | None:
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return None
    return True


def _event_utc(event: dict[str, Any]) -> datetime | None:
    stamp = event.get("ts_utc")
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _event_elapsed_s(events: list[dict[str, Any]] | tuple[()]) -> float | None:
    stamps: list[datetime] = []
    for event in events:
        stamp = event.get("ts_utc") if isinstance(event, dict) else None
        if not isinstance(stamp, str):
            continue
        with suppress(ValueError):
            stamps.append(datetime.fromisoformat(stamp.replace("Z", "+00:00")))
    if len(stamps) < 2:
        return None
    return round((max(stamps) - min(stamps)).total_seconds(), 1)


def from_run_exit(payload: dict) -> dict:
    """The recorded killer, or one rebuilt from the exit code alone (runs before this)."""
    record = payload.get("killer")
    if isinstance(record, dict) and record.get("termination"):
        return record
    exit_code = payload.get("exit")
    return observe_child(exit_code, None) if isinstance(exit_code, int) else {}


def _receipt_line(path: str | None) -> str | None:
    """The last run-ending MEMGUARD line, or None. Reads a bounded tail, never raises."""
    if not path:
        return None
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - _RECEIPT_LIMIT))
            text = handle.read().decode("utf-8", "replace")
    except OSError:
        return None
    for line in reversed(text.splitlines()):
        if line.startswith("MEMGUARD:") and "KILLED FOR" in line:
            return line
    return None


def refine(record: dict, receipt: str | None) -> dict:
    """Name the cap or the memory that killed this run. Never re-attributes a clean exit."""
    record = dict(record)
    if record.get("termination") == EXIT:
        return record
    line = _receipt_line(receipt)
    if line is None:
        return record
    peak = _PEAK_RE.search(line)
    if match := _MEMORY_RE.search(line):
        record.update(
            termination=MEMORY,
            cap_mb=int(match.group("cap")),
            peak_mb=int(match.group("peak")) or record.get("peak_mb"),
        )
    elif match := _CAP_RE.search(line):
        record.update(
            termination=CAPACITY,
            cap_s=int(match.group("cap")),
            peak_mb=(int(peak.group("peak")) if peak else record.get("peak_mb")),
        )
    else:
        return record
    record["evidence"] = "memguard receipt"
    return record


def line(record: dict) -> str:
    """One line, for `observe show` and `observe resume` (`killed: cap 900s, peak 1188 MB`)."""
    termination = record.get("termination")
    if termination == EXIT:
        return f"ended: exit {record.get('exit', '?')}{_peak(record)}{_elapsed(record)}"
    if termination == MEMORY:
        return f"killed: memory {record.get('cap_mb', '?')} MB cap{_peak(record)}{_elapsed(record)}"
    if termination == CAPACITY:
        return f"killed: cap {record.get('cap_s', '?')}s{_peak(record)}{_elapsed(record)}"
    if isinstance(termination, str) and termination.startswith("signal:"):
        reason = record.get("reason")
        label = termination if not reason else f"{termination} ({reason})"
        return f"killed: {label}{_peak(record)}{_elapsed(record)}"
    if termination == UNREPORTED or not termination:
        return "killed: unreported (no exit event and no guard receipt)"
    return f"killed: {termination}{_peak(record)}{_elapsed(record)}"


def _peak(record: dict) -> str:
    peak = record.get("peak_mb")
    return f", peak {peak} MB" if isinstance(peak, int) and peak > 0 else ""


def _elapsed(record: dict) -> str:
    elapsed = record.get("elapsed_s")
    return f", {elapsed:.1f}s" if isinstance(elapsed, (int, float)) else ""
