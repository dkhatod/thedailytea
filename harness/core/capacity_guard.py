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
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from harness.core.capacity import (  # pyrefly: ignore[missing-import]
    DEFAULT_WEIGHT,
    EXIT_UNKNOWN,
    CapacityRefused,
    Policy,
    clamp_weight,
    is_gate,
    load1,
    njobs_of,
    nproc,
    reserve,
    rewrite_njobs,
)
from harness.core.capacity_profile import load_profile  # pyrefly: ignore[missing-import]
from harness.core.guard_env import (  # pyrefly: ignore[missing-import]
    popped_tdt_names,
    scrub_environ,
)
from harness.core.home import run_root  # pyrefly: ignore[missing-import]
from harness.core.proc import run as run_argv  # pyrefly: ignore[missing-import]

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
    "workers",
    "nproc",
    "nice",
    "load1_start",
)

#: How often the census loop asks whether the child has exited, and (every `CENSUS_EVERY` ticks, so
#: once a second) how many processes are under it. `children_peak` is the number that was invisible
#: while nine lanes each quietly held eighteen workers, so a receipt that never measured it would
#: be honest and useless. A census costs 12 ms of `ps` on a machine with 800 processes, so once a
#: second is 1 % of one core; `EARLY_TICKS` samples the window a suite's workers actually start in,
#: which is the only reason a one-second run can report a width at all.
TICK_S = 0.2
CENSUS_EVERY = 5
EARLY_TICKS = (2, 4)  # 0.4 s and 0.8 s after the fork: where xdist brings its workers up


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
    # What the lane *asked for*, before the guard's rewrite: the row already carries `njobs` (what
    # ran), and the pair is the story -- `workers: 18, njobs: 2` is a clamped run, and `workers: 18,
    # children_peak: 2` is one the child clamped again at the source (root `conftest.py`).
    asked = njobs_of(argv)
    if capped:
        # Both channels, because they answer two different questions: stderr is the guard's
        # explanation (`capped`), stdout is the run's log, where a person looks for the command
        # that actually ran. max_njobs is data, so the line names where the number came from.
        print(
            f"capacity: capped -n {njobs_of(argv)} to -n {jobs} (max_njobs {jobs} "
            f"({policy.origin('max_njobs')})); raise [capacity] max_njobs to run more workers",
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
        "workers": "null" if asked is None else asked,
        "nproc": nproc(),
        "nice": policy.nice,
        "load1_start": f"{lead:.2f}",
    }
    if plan is not None:
        write_plan(plan, decided)
    queued = time.monotonic()
    try:
        with reserve(weight, label, policy=policy, root=root, nowait=nowait) as state:
            decided.update(
                weight=state.weight,
                gate="true" if state.gate else "false",
                bypass="true" if state.bypass else "false",
                capacity=state.capacity,
                wait_s=int(time.monotonic() - queued),
            )
            if plan is not None:
                write_plan(plan, decided)
            return _spawn(command, policy=policy, stats=stats)
    except CapacityRefused:
        decided.update(capacity="refused", wait_s=int(time.monotonic() - queued))
        if plan is not None:
            write_plan(plan, decided)
        raise


def _descendants(pid: int) -> int:
    """How many live processes sit under `pid` right now, from one `ps` table.

    Every descendant, not only the children: a `uv run pytest -n 18` is one child with eighteen
    grandchildren, and the grandchildren are the width the machine actually pays for. Failures
    return 0 rather than raising -- a census that cannot look must not kill a run.
    """
    try:
        got = run_argv(("ps", "-Ao", "pid=,ppid="), timeout=10)
    except (OSError, RuntimeError):  # pragma: no cover - no ps on this host
        return 0
    if got.code != 0:  # pragma: no cover - no ps on this host
        return 0
    kids: dict[int, list[int]] = {}
    for line in str(got.stdout).splitlines():
        fields = line.split()
        if len(fields) != 2 or not fields[0].isdigit() or not fields[1].isdigit():
            continue
        kids.setdefault(int(fields[1]), []).append(int(fields[0]))
    total, stack = 0, [pid]
    while stack:
        for kid in kids.get(stack.pop(), ()):
            total += 1
            stack.append(kid)
    return total


def _spawn(command: Sequence[str], *, policy: Policy, stats: Path | None) -> int:
    """fork+exec `command` at the policy's niceness, `wait4` it, and return its code unchanged.

    `fork` rather than `subprocess` because `os.wait4` on a `Popen` competes with `Popen`'s own
    reaper; and the child's code is returned exactly, signals included (`128 + signal`), because a
    guard that turned a SIGKILL into 0 is the failure three lanes could not diagnose.

    `wait4` with `WNOHANG` in a loop rather than one blocking call, so a census can run while the
    child lives: `children_peak` is the only witness of the width a run really held. The cost is
    one `ps` per second and up to `TICK_S` before the run is reported done.
    """
    popped = popped_tdt_names()
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:  # pragma: no cover - the child
        try:
            scrub_environ(os.environ, popped)
            if policy.nice:
                os.nice(policy.nice)
            os.execvp(command[0], list(command))  # noqa: S606 - argv, never a shell
        except OSError as error:
            print(f"capacity: cannot run {command[0]}: {error.strerror}", file=sys.stderr)
        finally:
            os._exit(127)
    peak = 0
    ticks = 0
    usage = None
    while True:
        try:
            reaped, status, usage = os.wait4(pid, os.WNOHANG)
        except InterruptedError:  # pragma: no cover - a signal must not lose the rusage
            continue
        if reaped:
            break
        ticks += 1
        if ticks in EARLY_TICKS or ticks % CENSUS_EVERY == 0:
            peak = max(peak, _descendants(pid))
        time.sleep(TICK_S)
    cpu_s = float(usage.ru_utime + usage.ru_stime) if usage is not None else 0.0
    if stats is not None:
        _atomic(
            stats,
            f"cpu_s={cpu_s:.3f}\nload1_end={load1():.2f}\nchildren_peak={peak}\n",
        )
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
    plan = Path(options["plan"]) if "plan" in options else None
    environ = dict(os.environ)
    if options.get("policy"):
        # A `--policy` file outranks personal env rungs the same way `MEMGUARD_CAPACITY_POLICY`
        # does: `load_profile` is the one policy loader and it resolves the explicit file.
        environ["MEMGUARD_CAPACITY_POLICY"] = str(options["policy"])
    try:
        policy = load_profile(environ=environ).policy
    except (TypeError, ValueError) as malformed:
        print(f"capacity: policy: {malformed}", file=sys.stderr)
        if plan is not None:
            write_plan(plan, {"capacity": "refused", "bypass": "false"})
        return EXIT_UNKNOWN
    root = Path(options.get("root") or run_root())
    try:
        weight = int(options.get("weight") or os.environ.get("MEMGUARD_WEIGHT") or DEFAULT_WEIGHT)
    except ValueError:
        weight = DEFAULT_WEIGHT
    label = options.get("label") or os.environ.get("MEMGUARD_LABEL") or ""
    stats = Path(options["stats"]) if "stats" in options else None
    nowait = "--nowait" in flags or os.environ.get("MEMGUARD_CAPACITY_NOWAIT", "").strip() == "1"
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
