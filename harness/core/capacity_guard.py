"""The one process between `scripts/memguard.sh` and the command it guards.

The shell cannot do two of the three things admission needs: it cannot hold a `flock` for a child's
lifetime without a second process, and `wait` gives it no rusage, so a receipt could not say what a
run cost in CPU. This module is that process: it reserves, then forks and execs the command at the
policy's niceness, `wait4`s it, and writes both decisions to a flat `KEY=VALUE` side-channel the
shell reads back:

* `plan` -- argv (already capped by `max_njobs`), weight, label, gate, bypass, capacity, njobs,
  nproc, nice, `load1_start`. Written twice: `capacity=pending` before the reservation, so the
  guard can read the argv it is about to run *and* does not bill the child for time spent in the
  queue; then the decided state, or `refused`.
* `stats` -- `cpu_s` and `load1_end`, after the child ends. Absent when the guard killed the child,
  and then the row says `cpu_s: null` rather than 0.

`KEY=VALUE` rather than JSON because the reader is a POSIX shell and a command line full of quotes
is not JSON's business. The child's exit code is returned untouched (`128 + signal` for a signal),
because a guard that turned a SIGKILL into 0 is the failure three lanes could not diagnose.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from harness.bin.tdt_test_visibility.home import run_root  # pyrefly: ignore[missing-import]
from harness.core.capacity import (  # pyrefly: ignore[missing-import]
    DEFAULT_WEIGHT,
    EXIT_UNKNOWN,
    CapacityRefused,
    Policy,
    clamp_weight,
    is_gate,
    load1,
    load_policy,
    njobs_of,
    nproc,
    reserve,
    rewrite_njobs,
)

# --- the guard's side of it: one process between memguard.sh and the child --------------------

#: Where the guard's helper writes what it decided and what the child cost. `KEY=VALUE` lines, not
#: JSON: the reader is a POSIX shell, and a command line full of quotes and commas is exactly the
#: text a `sed`-based reader would cut in half.
PLAN_KEYS = (
    "cmd",
    "weight",
    "label",
    "gate",
    "bypass",
    "capacity",
    "njobs",
    "nproc",
    "nice",
    "load1_start",
)


def _flat(value: Any) -> str:
    """One line, whatever the value: a newline in a command must not forge a second key."""
    return str(value).replace("\r", " ").replace("\n", " ")


def write_plan(path: Path, plan: dict[str, Any]) -> None:
    """Write the plan file the shell reads back: `KEY=VALUE`, in a fixed order, atomically."""
    body = "".join(f"{key}={_flat(plan.get(key, ''))}\n" for key in PLAN_KEYS if key in plan)
    text = "".join(f"{key}={_flat(value)}\n" for key, value in plan.items() if key not in PLAN_KEYS)
    _atomic(path, body + text)


def _atomic(path: Path, text: str) -> None:
    """Write through a sibling and rename: a reader never sees half a plan."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        scratch = path.with_name(path.name + f".{os.getpid()}.tmp")
        scratch.write_text(text, encoding="utf-8")
        scratch.replace(path)
    except OSError:  # pragma: no cover - the plan is advice to the guard, never a reason to fail
        pass


def guard(
    argv: Sequence[str],
    *,
    policy: Policy,
    root: Path,
    weight: int = DEFAULT_WEIGHT,
    label: str = "",
    nowait: bool = False,
    plan: Path | None = None,
    stats: Path | None = None,
) -> int:
    """Reserve, then run `argv` as our own child, measuring it with `wait4`.

    This is the one process `scripts/memguard.sh` inserts between itself and the command. It holds
    the slot for the child's whole life (the lock dies with this process, including on SIGKILL),
    and it is the only place that can see `ru_utime + ru_stime`: the shell's `wait` cannot, which is
    why the receipt could not tell a run asleep on IO from one burning four cores.

    The plan file is written twice: once as `capacity=pending` before the reservation, so the
    guard can read the argv it is about to run (and does not bill the child for time spent in the
    queue), and once when the reservation is decided. A refusal rewrites it as `refused`.
    """
    command, jobs, capped = rewrite_njobs(argv, policy)
    if capped:
        # Both channels, because they answer two different questions: stderr is the guard's
        # explanation (`capped`), stdout is the run's log, where a person looks for the command
        # that actually ran. max_njobs is data, so the line names where the number came from.
        print(
            f"capacity: capped -n {njobs_of(argv)} to -n {jobs} (max_njobs in "
            f"{policy.source or 'the policy'}); raise [capacity] max_njobs to run more workers",
            file=sys.stderr,
        )
        print(f"capacity: running: {' '.join(command)}")
    lead = load1()
    decided: dict[str, Any] = {
        "cmd": " ".join(command),
        "weight": clamp_weight(weight, policy),
        "label": label,
        "gate": "true" if is_gate(label, policy) else "false",
        "bypass": "false",
        "capacity": "pending",
        "njobs": "null" if jobs is None else jobs,
        "nproc": nproc(),
        "nice": policy.nice,
        "load1_start": f"{lead:.2f}",
    }
    if plan is not None:
        write_plan(plan, decided)
    try:
        with reserve(weight, label, policy=policy, root=root, nowait=nowait) as state:
            decided.update(
                weight=state.weight,
                gate="true" if state.gate else "false",
                bypass="true" if state.bypass else "false",
                capacity=state.capacity,
            )
            if plan is not None:
                write_plan(plan, decided)
            return _spawn(command, policy=policy, stats=stats)
    except CapacityRefused:
        decided.update(capacity="refused")
        if plan is not None:
            write_plan(plan, decided)
        raise


def _spawn(command: Sequence[str], *, policy: Policy, stats: Path | None) -> int:
    """fork+exec `command` at the policy's niceness, `wait4` it, and return its code unchanged.

    `fork` rather than `subprocess` because `os.wait4` on a `Popen` competes with `Popen`'s own
    reaper; and the child's code is returned exactly, signals included (`128 + signal`), because a
    guard that turned a SIGKILL into 0 is the failure three lanes could not diagnose.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:  # pragma: no cover - the child
        try:
            if policy.nice:
                os.nice(policy.nice)
            os.execvp(command[0], list(command))  # noqa: S606 - argv, never a shell
        except OSError as error:
            print(f"capacity: cannot run {command[0]}: {error.strerror}", file=sys.stderr)
        finally:
            os._exit(127)
    while True:
        try:
            _, status, usage = os.wait4(pid, 0)
            break
        except InterruptedError:  # pragma: no cover - a signal must not lose the rusage
            continue
    cpu_s = float(usage.ru_utime + usage.ru_stime)
    if stats is not None:
        _atomic(stats, f"cpu_s={cpu_s:.3f}\nload1_end={load1():.2f}\n")
    return os.waitstatus_to_exitcode(status)


def main(argv: Sequence[str]) -> int:
    """`guard --plan P --stats S --root R --weight N --label L [--nowait] [--policy F] -- CMD...`.

    Called by `scripts/memguard.sh` and by nothing else. A refusal is exit `EXIT_UNKNOWN` and the
    reason is already on stderr from `reserve` -- never 0, because nothing ran and nothing may
    report a verdict.
    """
    words = [str(word) for word in argv]
    options: dict[str, str] = {}
    flags: set[str] = set()
    command: list[str] = []
    index = 0
    while index < len(words):
        word = words[index]
        if word == "--":
            command = words[index + 1 :]
            break
        if word in ("--nowait", "--permit"):
            flags.add(word)
            index += 1
            continue
        if word.startswith("--") and index + 1 < len(words):
            options[word[2:]] = words[index + 1]
            index += 2
            continue
        index += 1
    if not command:
        print("capacity: guard needs a command after --", file=sys.stderr)
        return 2
    path = options.get("policy") or os.environ.get("TDT_CAPACITY_POLICY") or None
    policy = load_policy(path)
    root = Path(options.get("root") or run_root())
    try:
        weight = int(options.get("weight") or os.environ.get("TDT_WEIGHT") or DEFAULT_WEIGHT)
    except ValueError:
        weight = DEFAULT_WEIGHT
    label = options.get("label") or os.environ.get("TDT_LABEL") or ""
    plan = Path(options["plan"]) if "plan" in options else None
    stats = Path(options["stats"]) if "stats" in options else None
    nowait = "--nowait" in flags or os.environ.get("TDT_CAPACITY_NOWAIT", "").strip() == "1"
    try:
        return guard(
            command,
            policy=policy,
            root=root,
            weight=weight,
            label=label,
            nowait=nowait,
            plan=plan,
            stats=stats,
        )
    except CapacityRefused:
        return EXIT_UNKNOWN
