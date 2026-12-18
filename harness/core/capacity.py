"""Capacity: one CPU rung for heavy runs, and a queue that never lies about why it waits.

**The measured problem.** On the night of 13-14 Dec eight or nine lanes ran at once: load averages
of **31-33** on 18 cores, peaks of 2 359 MB for a single suite, three runs killed at 500/900 s, and
lanes waiting 100-400 s on a shared suite. The peaks never hurt anyone; the CPU did, because the
owner's own work was competing with four pytest processes per lane. So the rung is CPU, and RAM
stays a per-run *guard* (`scripts/memguard.sh` still kills at the cap).

**A slot is a file, and the kernel is the truth.** A reservation takes `flock(LOCK_EX|LOCK_NB)` on
`<runs>/.capacity/slot-<n>.lock` -- one unit slot per core of `cpu_budget` -- and holds it for the
life of the child. There is no daemon, no socket and no process to die: the kernel releases the
lock when the holder exits, **including on SIGKILL**, which is why this is safe where a scheduler
daemon (which fails closed on a stale owner) is not. Holder metadata (`pid`, `label`, `weight`) is
written *inside* the locked file so a waiting line can name who it waits for, and that prose is
**never** consulted to decide the lock's state: every decision here asks the kernel by trying the
lock. A killed holder therefore frees its core immediately, and the leftover prose is overwritten
by the next holder.

**Weights, not counts.** A `pytest -n 4` run is four cores for its whole duration; booking it as
one run would admit four of them on a four-core rung and reproduce exactly the slowdown this file
exists to prevent. `weight_for` reads the worker count out of an argv, `clamp_weight` keeps a
weight at or below the rung (a weight above it never fits, so every such lane would bypass the
queue forever), and admission is `free unit slots >= my weight`.

**A gate gets a rung of its own.** A merge gate queued behind a lane's suite is a gate that gets
bypassed, so `gate_priority` (data) names the gate commands and they compete for `gate_slots`
reserved cores instead. A gate that cannot start says so and exits `unknown`, never `pass`.

**The load ceiling is a rung that ships off.** `load_ceiling` queues a reservation even when a
core is free, because four free cores at load 7.8 is still a saturated machine. It is an *absolute*
`load1` number, and this machine's load1 was **31.13 at 18 cores** while this file was written: at
`0.35 x nproc = 6.3` every guarded run on the board would have refused, and a queue that refuses
everything is deleted by its own kill criterion. So the mechanism is implemented and tested, the
default is `0` (**off**), and `harness/harness.toml` `[capacity] load_ceiling` turns it on when the
fleet you run is the load you see. The suggested number is printed beside the policy.

**Everything here is a rung the owner turns**, and it is data in `harness/harness.toml`
`[capacity]`: `cpu_budget`, `wait_s`, `max_njobs`, `nice`, `load_ceiling`, `gate_slots`,
`gate_priority`, `tier_overrides`. `load_policy` names the file it read, defaults every key the file
does not mention (one rung, not a schema), and `MEMGUARD_CAPACITY_POLICY` names another file for a
one-off measurement. A person overrides any scalar rung from the shell with one readable
`MEMGUARD_<RUNG>` env var (`MEMGUARD_CPU_BUDGET=5`, `ENV_RUNG_KEYS`), and admission plus `conftest.py`
read the active profile through `capacity_profile.load_profile(...).policy`.

**What this cannot do, said here so nobody assumes it:** it cannot stop a lane that bypasses
`scripts/memguard.sh` (only the guard is admission-controlled), it cannot see another user's
processes (`reserve_mb` is a promise, not a fence), and it does not make a run cheaper -- 37 % of
a compose was an unasked frame that `--frames` already fixed.

Two siblings, because admission, accounting and the shell boundary are three responsibilities:
`harness/core/capacity_report.py` prices the classes the receipts measured (`make capacity-report`),
and `harness/core/capacity_guard.py` is the one process between `scripts/memguard.sh` and the child
(the lock holder and the `wait4` that produces `cpu_s`).
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, TextIO, get_type_hints

from harness.core.capacity_report import (  # pyrefly: ignore[missing-import]
    CLASS_NAMES,
    Report,
    command_class,
    kill_rule,
    report,
)
from harness.core.home import run_root  # pyrefly: ignore[missing-import]

#: The public surface, in one module. Admission, accounting and the shell boundary are three
#: responsibilities and live in three files (`capacity_guard.py` is imported only by its verb,
#: because it needs `fcntl` and reserves), but a caller -- and the test that specifies this
#: behaviour -- should never have to know which file owns a name.
__all__ = [
    "CLASS_NAMES",
    "DEFAULT_WEIGHT",
    "ENV_RUNG_KEYS",
    "EXIT_UNKNOWN",
    "CapacityRefused",
    "Policy",
    "Report",
    "Reservation",
    "clamp_weight",
    "command_class",
    "is_gate",
    "kill_rule",
    "load1",
    "apply_env_rungs",
    "env_rungs",
    "load_policy",
    "njobs_of",
    "nproc",
    "policy_from_table",
    "policy_target",
    "read_tables",
    "report",
    "reserve",
    "rewrite_njobs",
    "weight_for",
]

#: A reservation that cannot start exits this, never 0: `75` is sysexits' EX_TEMPFAIL, and a gate
#: that says `pass` because it could not get a core is the exact failure this file prevents.
EXIT_UNKNOWN = 75

#: How often a waiting reservation asks the kernel again. Half a second: a slot freed by a suite
#: that just ended is picked up before a person notices, without a spin.
POLL_S = 0.5

#: The ceiling the design suggests (`0.35 x nproc`), printed beside the policy so the number the
#: owner would set is visible rather than folklore. It is NOT the default: see the docstring.
LOAD_FRACTION = 0.35

#: Where a policy comes from when nobody names a file.
POLICY_PATH = Path(__file__).resolve().parents[1] / "harness.toml"

#: The guard's own default when `MEMGUARD_WEIGHT` is unset: two cores of four, a suite that is
#: neither free nor the whole machine. Data, and printed by `reserve` when it decides.
DEFAULT_WEIGHT = 2

#: The keys `[capacity]` may set. Anything else in the table is ignored rather than fatal: a rung
#: another lane adds should not stop this one from reading the file.
POLICY_KEYS = (
    "cpu_budget",
    "ram_mb",
    "reserve_mb",
    "wait_s",
    "load_ceiling",
    "max_njobs",
    "nice",
    "gate_slots",
    "gate_priority",
    "wait_refresh_s",
    "tier_overrides",
)

#: The scalar owner rungs a person may set from the environment: ONE mapping table, policy key ->
#: readable env var under the guard's existing `MEMGUARD_` prefix (never `TDT_`: the app's
#: `Settings` refuses unknown names in that namespace). Structured keys (`gate_priority`,
#: `tier_overrides`) and the internal refresh cadence (`wait_refresh_s`) are not personal rungs
#: and are absent on purpose. Derived here so no per-key code exists.
ENV_RUNG_KEYS: dict[str, str] = {
    key: f"MEMGUARD_{key.upper()}"
    for key in POLICY_KEYS
    if key not in ("gate_priority", "tier_overrides", "wait_refresh_s")
}

#: `MEMGUARD_*` names the guard already uses per run. They are caller parameters, not rungs, and
#: an unknown `MEMGUARD_*` outside both sets is refused rather than quietly ignored.
GUARD_ENV_NAMES = frozenset(
    {
        "MEMGUARD_CAPACITY",
        "MEMGUARD_CAPACITY_NOWAIT",
        "MEMGUARD_CAPACITY_POLICY",
        "MEMGUARD_CLASS",
        "MEMGUARD_KIT",
        "MEMGUARD_LABEL",
        "MEMGUARD_LANE",
        "MEMGUARD_QUIET",
        "MEMGUARD_RECEIPT",
        "MEMGUARD_RECEIPTS",
        "MEMGUARD_WEIGHT",
    }
)

_RUNG_ENV_TO_KEY = {name: key for key, name in ENV_RUNG_KEYS.items()}


def nproc() -> int:
    """Cores this machine has; the denominator of every rung here."""
    return os.cpu_count() or 1


def load1() -> float:
    """The one load number admission reads: the 1-minute average, or 0 where there is none."""
    try:
        return float(os.getloadavg()[0])
    except OSError:  # pragma: no cover - a platform without getloadavg
        return 0.0


# --- the rung, as data ------------------------------------------------------------------------


def whole(key: str, value: object) -> int:
    """`value` as a positive whole number, or a refusal that **names the key**.

    The name is the fix: `int("two")` raised `invalid literal for int() ...` from a line inside
    `__post_init__`, which never says *which* rung is wrong. `max_njobs = "two"` then turned the
    clamp off with no line printed (§64). One spelling, three rungs.
    """
    try:
        return max(1, int(value))  # pyrefly: ignore[bad-argument-type] - int() is the check
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a whole number, not {value!r}") from None


@dataclass
class Policy:
    """Admission and reporting rungs, defaulted so `Policy()` is a working queue.

    Every field is a number or a name the owner can turn; none of them is read from a constant
    somewhere else. `source` is the file they came from (empty for a hand-built policy) and exists
    so a printed decision can say *which* file it obeyed.
    """

    cpu_budget: int = 4
    ram_mb: int = 6000
    reserve_mb: int = 2000
    wait_s: float = 900.0
    load_ceiling: float = 0.0  # 0 = off (module docstring: 31.13 measured at 18 cores)
    max_njobs: int = 2
    nice: int = 10
    gate_slots: int = 1
    gate_priority: tuple[str, ...] = ("verdict", "static_delta", "verify-docs")
    wait_refresh_s: float = 2.0
    tier_overrides: dict[str, int] = field(default_factory=dict)
    source: str = ""
    #: Per-rung provenance: which layer set each key (a `MEMGUARD_*` env var, `profile <name>`,
    #: the file, or absent = code default). Kept beside `source` so a decision shows its why.
    origins: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.cpu_budget = whole("cpu_budget", self.cpu_budget)
        self.gate_slots = whole("gate_slots", self.gate_slots)
        self.max_njobs = whole("max_njobs", self.max_njobs)
        self.wait_refresh_s = max(0.05, float(self.wait_refresh_s))
        self.gate_priority = tuple(str(name) for name in self.gate_priority)

    def origin(self, key: str) -> str:
        """Which layer set `key`: a `MEMGUARD_*` rung, `profile <name>`, the file, or default."""
        return self.origins.get(key, "default")

    def note(self) -> str:
        """One line saying which policy, and which layer set each rung the decision reads."""
        ceiling = (
            f"off ({LOAD_FRACTION:g} x {nproc()} cores = {round(LOAD_FRACTION * nproc(), 1)} "
            "is the suggested rung)"
            if self.load_ceiling <= 0
            else f"{self.load_ceiling:g}"
        )
        came_from = self.source or "(defaults, no file)"
        return (
            f"capacity: policy from {came_from} · "
            f"cpu_budget {self.cpu_budget} ({self.origin('cpu_budget')}) · "
            f"wait_s {self.wait_s:g} ({self.origin('wait_s')}) · "
            f"max_njobs {self.max_njobs} ({self.origin('max_njobs')}) · "
            f"nice {self.nice} ({self.origin('nice')}) · "
            f"gate_slots {self.gate_slots} ({self.origin('gate_slots')}) · "
            f"load_ceiling {ceiling} ({self.origin('load_ceiling')})"
        )


def read_tables(target: Path | str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """`[capacity]` and `[profile]` from ONE file read, or two empty tables when unreadable.

    One read is the point: both loaders use this, so a reader that opens the file twice cannot
    disagree with itself between the opens, and every pytest process / guarded run pays one open.
    """
    path = Path(target) if target is not None else POLICY_PATH
    try:
        import tomllib

        with path.open("rb") as handle:
            read = tomllib.load(handle)
    except (OSError, ValueError):
        return {}, {}
    capacity = read.get("capacity")
    profiles = read.get("profile")
    return (
        capacity if isinstance(capacity, dict) else {},
        profiles if isinstance(profiles, dict) else {},
    )


def policy_from_table(
    section: Mapping[str, Any], source: Path | str, *, origin: str | None = None
) -> Policy:
    """A `Policy` from one raw `[capacity]` table, with the source of every key it set.

    One owner of filtering and conversion (`gate_priority` tuple, `tier_overrides` dict), so
    `load_policy` and `load_profile` cannot disagree about what a table means. Keys the table does
    not mention stay code defaults, which `Policy.origin` reports as `default`.
    """
    table = {key: value for key, value in section.items() if key in POLICY_KEYS}
    if "gate_priority" in table:
        table["gate_priority"] = tuple(table["gate_priority"])
    if "tier_overrides" in table:
        table["tier_overrides"] = dict(table["tier_overrides"])
    label = origin if origin is not None else Path(source).name
    origins = {key: label for key in table}
    return Policy(**table, source=str(source), origins=origins)


def policy_target(
    path: Path | str | None, environ: Mapping[str, str] | None = None
) -> tuple[Path, bool]:
    """The policy file to read and whether it was named explicitly (`--policy` / env var).

    An explicit file outranks personal `MEMGUARD_<RUNG>` env vars: a one-off measurement names its
    whole policy so the shell's tuning cannot contaminate the number it prints.
    """
    env = os.environ if environ is None else environ
    env_path = str(env.get("MEMGUARD_CAPACITY_POLICY", "") or "").strip()
    if path is not None:
        return Path(path), bool(env_path)
    if env_path:
        return Path(env_path), True
    return POLICY_PATH, False


def env_rungs(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The personal rungs from `MEMGUARD_*` env vars, typed by `Policy`'s own fields.

    Unset or empty is no change. A malformed value and an unknown `MEMGUARD_*` rung-like name are
    both refused naming the env var and the accepted rungs: a typo refused beats a quiet default.
    Values are converted with the field's own type and validated by `Policy` (one owner).
    """
    env = os.environ if environ is None else environ
    accepted = ", ".join(ENV_RUNG_KEYS.values())
    hints = get_type_hints(Policy)
    chosen: dict[str, Any] = {}
    for name in sorted(env):
        if name in _RUNG_ENV_TO_KEY:
            raw = str(env[name]).strip()
            if not raw:
                continue
            key = _RUNG_ENV_TO_KEY[name]
            kind = hints.get(key, int)
            try:
                chosen[key] = kind(raw)
            except (TypeError, ValueError):
                raise ValueError(
                    f"{name}={raw!r} is not a valid {getattr(kind, '__name__', 'number')} for "
                    f"capacity rung {key}; accepted rungs: {accepted}"
                ) from None
        elif name.startswith("MEMGUARD_") and name not in GUARD_ENV_NAMES:
            raise ValueError(
                f"unknown capacity rung env {name}; accepted rungs are {accepted}"
            )
    return chosen


def apply_env_rungs(policy: Policy, environ: Mapping[str, str] | None = None) -> Policy:
    """`policy` with the personal `MEMGUARD_*` rungs applied above it, provenance named."""
    overrides = env_rungs(environ)
    if not overrides:
        return policy
    origins = {**policy.origins, **{key: ENV_RUNG_KEYS[key] for key in overrides}}
    return replace(policy, **overrides, origins=origins)


def load_policy(path: Path | str | None = None, *, environ: Mapping[str, str] | None = None) -> Policy:
    """The rung from `path` (default `harness/harness.toml`), with every unmentioned key defaulted.

    A missing file, a missing `[capacity]` table or an unparseable file all yield the defaults with
    `source` still naming the file that was looked at: a reader must be able to tell "the file says
    4" from "nothing said anything and the default is 4", and the printed `source` is that
    distinction. A malformed value is a `TypeError`/`ValueError` from `Policy`, which is the honest
    failure -- quietly using a default where the owner wrote `cpu_budget = "four"` hides a typo.
    Personal `MEMGUARD_<RUNG>` env vars layer above the file unless an explicit policy file
    (`path` / `MEMGUARD_CAPACITY_POLICY`) outranks them; the active profile lives in
    `capacity_profile.load_profile`, which every admission/pytest reader uses.
    """
    env = os.environ if environ is None else environ
    target, explicit = policy_target(path, env)
    capacity, _ = read_tables(target)
    base = policy_from_table(capacity, target)
    # An explicit file path is the same precedence layer as `MEMGUARD_CAPACITY_POLICY`: the file
    # wins over personal env rungs, so a one-off measurement cannot be contaminated by the shell.
    return base if explicit or path is not None else apply_env_rungs(base, env)


def is_gate(label: str, policy: Policy) -> bool:
    """Whether a label names a gate. `gate_priority` is data, so this is not a command list.

    A gate is never queued behind a lane's suite and takes its own reserved rung; the owner names
    the gates (`verdict`, `static_delta`, `verify-docs`) instead of the code learning them.
    """
    text = str(label or "")
    return any(name in text for name in policy.gate_priority)


# --- weights, from the argv a person typed ----------------------------------------------------


def _positive(word: str) -> int | None:
    text = str(word).strip()
    return int(text) if text.isdigit() and int(text) > 0 else None


def njobs_of(argv: Sequence[str]) -> int | None:
    """The pytest worker count an argv asks for, or `None` when it is not a pytest run.

    Only a `pytest` invocation is read: `make -n 4 tests` is a dry run, and a guard that turns
    every `-n` into a worker count rewrites the wrong runs. `-n 4`, `-n4`, `--numprocesses 3` and
    `--numprocesses=3` all count; the first one wins, as xdist itself does.
    """
    words = [str(word) for word in argv]
    if "pytest" not in words and "py.test" not in words:
        return None
    for index, word in enumerate(words):
        if word in ("-n", "--numprocesses", "--num-processes"):
            return _positive(words[index + 1]) if index + 1 < len(words) else None
        for flag in ("--numprocesses=", "--num-processes="):
            if word.startswith(flag):
                return _positive(word.split("=", 1)[1])
        if word.startswith("-n") and len(word) > 2:
            got = _positive(word[2:])
            if got is not None:
                return got
    return None


def weight_for(argv: Sequence[str]) -> int:
    """A run's weight in cores: its pytest worker count, else one core.

    A `-n 4` suite holds four cores for its whole duration -- four processes for four hours are
    four processes -- so it is booked as four. Everything else, including a background `sleep`, is
    one; a command that costs more than its workers says so with `MEMGUARD_WEIGHT`.
    """
    return max(1, njobs_of(argv) or 1)


def clamp_weight(weight: int | None, policy: Policy) -> int:
    """`weight` kept inside `1..cpu_budget`: a weight above the rung would never fit."""
    try:
        wanted = int(weight or 0)
    except (TypeError, ValueError):
        wanted = 0
    return max(1, min(wanted, policy.cpu_budget))


def rewrite_njobs(argv: Sequence[str], policy: Policy) -> tuple[list[str], int | None, bool]:
    """The argv to actually run, the worker count it carries, and whether it was capped.

    `max_njobs` is a rung (`-n 4` on a two-core rung is the whole machine), so the cap is applied
    to the argv before the child starts and reported: `(argv, njobs, capped)`. Nothing here edits a
    non-pytest command, and the original spelling (`-n4` stays `-n2`) is preserved.
    """
    words = [str(word) for word in argv]
    wanted = njobs_of(words)
    if wanted is None or wanted <= policy.max_njobs:
        return words, wanted, False
    capped: list[str] = []
    index = 0
    while index < len(words):
        word = words[index]
        if word in ("-n", "--numprocesses", "--num-processes") and index + 1 < len(words):
            if _positive(words[index + 1]) is not None:
                capped += [word, str(policy.max_njobs)]
                index += 2
                continue
        elif word.startswith("--numprocesses=") or word.startswith("--num-processes="):
            if _positive(word.split("=", 1)[1]) is not None:
                capped.append(f"{word.split('=', 1)[0]}={policy.max_njobs}")
                index += 1
                continue
        elif word.startswith("-n") and len(word) > 2 and _positive(word[2:]) is not None:
            capped.append(f"-n{policy.max_njobs}")
            index += 1
            continue
        capped.append(word)
        index += 1
    return capped, policy.max_njobs, True


# --- the reservation --------------------------------------------------------------------------


class CapacityRefused(SystemExit):
    """The queue could not start this run in `wait_s`. It is a `SystemExit(75)`, on purpose.

    Nothing ran, so nothing may report a verdict: a caller that forgets to catch this must exit
    `unknown`, never 0. The waiting line and the refusal line are already on stderr by then.
    """

    def __init__(self, line: str) -> None:
        super().__init__(EXIT_UNKNOWN)
        self.line = line


@dataclass
class Reservation:
    """What one reservation got: its weight, whether it was a gate, and how it got in."""

    weight: int
    gate: bool = False
    bypass: bool = False
    position: int = 1
    capacity: str = "held"  # held | gate | bypass | inert | off
    policy: Policy | None = None
    held: tuple[Path, ...] = ()

    def __str__(self) -> str:  # one shape for a log line, used by the guard's plan file
        return f"{self.capacity} weight={self.weight} gate={self.gate} bypass={self.bypass}"


def _pool(slot_dir: Path, policy: Policy, gate: bool) -> list[Path]:
    """The unit slot files this reservation competes for: one per core, or one per gate rung."""
    if gate:
        return [slot_dir / f"gate-{index}.lock" for index in range(1, policy.gate_slots + 1)]
    return [slot_dir / f"slot-{index}.lock" for index in range(1, policy.cpu_budget + 1)]


def _lock(path: Path) -> int | None:
    """Try to take `path`'s lock: the fd when we hold it, `None` when someone else does.

    `LOCK_NB` means this never waits -- the caller decides what waiting means. The file is opened
    (and created) before the lock is tried, because flock is per *open file description*: two
    descriptors of one file in one process are two holders on Linux and one on BSD, which is why
    every test of this module runs a second process.
    """
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def _write_meta(fd: int, label: str, weight: int, gate: bool) -> None:
    """Name the holder inside the file it locked. Prose for the waiting line, never a decision."""
    body = json.dumps(
        {"pid": os.getpid(), "label": label, "weight": weight, "gate": gate, "ts": time.time()},
        ensure_ascii=True,
    ).encode("utf-8")
    with suppress(OSError):  # metadata is a courtesy, never a lock
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, body + b"\n")


def _meta_of(path: Path) -> dict[str, Any]:
    """The last holder's prose, if it is still there. Never evidence that a lock is held."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        got = json.loads(text.splitlines()[-1]) if text else {}
    except (OSError, ValueError, IndexError):
        return {}
    return got if isinstance(got, dict) else {}


def _pool_state(paths: Sequence[Path]) -> tuple[int, list[tuple[str, int]]]:
    """(units held, [(label, weight)]) asked of the kernel, holder by holder.

    Each unit slot is probed with a non-blocking lock: success means free (and is released at once),
    failure means held by someone else -- whose label comes from the prose inside. Both facts in one
    pass, so the waiting line cannot disagree with the decision it explains.
    """
    held = 0
    holders: list[tuple[str, int]] = []
    seen: set[int] = set()
    for path in paths:
        fd = _lock(path)
        if fd is not None:
            os.close(fd)
            continue
        held += 1
        meta = _meta_of(path)
        pid = meta.get("pid")
        key = pid if isinstance(pid, int) else id(path)
        if key in seen:  # a heavy holder writes one row per unit slot it took
            continue
        seen.add(key)  # type: ignore[arg-type]
        label = str(meta.get("label") or "?")
        weight = meta.get("weight")
        holders.append((label, weight if isinstance(weight, int) and weight > 0 else 1))
    return held, holders


def _take(paths: Sequence[Path], weight: int, label: str, gate: bool) -> list[tuple[Path, int]]:
    """Lock `weight` unit slots, in order, and name ourselves in each; `[]` if the pool was taken.

    All or nothing: a partial hold would book half a suite and deadlock the rest of the fleet.
    """
    held: list[tuple[Path, int]] = []
    for path in paths:
        if len(held) == weight:
            break
        fd = _lock(path)
        if fd is None:
            continue  # someone else's core: the next free one will do (admission is a sum)
        held.append((path, fd))
    if len(held) < weight:
        for _, held_fd in held:
            os.close(held_fd)
        return []
    for _, fd in held:
        _write_meta(fd, label, weight, gate)
    return held


def _names(holders: Sequence[tuple[str, int]]) -> str:
    return ", ".join(f"{label}={weight}" for label, weight in holders) or "nobody"


def _waiting_line(
    *,
    gate: bool,
    budget: int,
    held: int,
    weight: int,
    holders: Sequence[tuple[str, int]],
    lead: float,
    ceiling: float,
    elapsed: float,
    wait_s: float,
    position: int,
) -> str:
    """The one line a waiting reservation prints, refreshed at most every `wait_refresh_s`.

    It names both blockers the design admits: the cores it cannot get (`cpu 4/4 held by ...`) and
    the machine's load when a free core would still be a saturated machine. A queue that printed
    only one of them would teach a lane that the other is not there.
    """
    pool = "gate" if gate else "cpu"
    line = (
        f"capacity: waiting ({pool} {min(held + weight, budget)}/{budget} held by "
        f"{_names(holders)})"
    )
    if not gate and ceiling > 0 and lead > ceiling:
        line += f" · load1 {lead:.1f} > {ceiling:.1f} ceiling"
    line += (
        f" · my weight {weight} · position {position} · {elapsed:.0f} s / {wait_s:g} s"
        " · it proceeds when a holder exits"
    )
    return line


def _marker(slot_dir: Path) -> Path | None:
    """A file that says this pid is waiting, so `position` is a measurement rather than a guess."""
    path = slot_dir / f"waiting-{time.time_ns():020d}-{os.getpid()}.json"
    try:
        path.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    except OSError:  # pragma: no cover - a read-only dir is handled by reserve's inert path
        return None
    return path


def _position(path: Path) -> int:
    """How many live reservations are queued ahead of this one. Absent markers are not waiters."""
    mine = path.name
    ahead = 0
    try:
        names = sorted(entry.name for entry in path.parent.glob("waiting-*.json"))
    except OSError:  # pragma: no cover
        return 1
    for name in names:
        if name >= mine:
            break
        try:
            pid = int(json.loads((path.parent / name).read_text(encoding="utf-8")).get("pid", 0))
        except (OSError, ValueError, TypeError):
            continue
        try:
            os.kill(pid, 0)
        except OSError:
            continue  # a waiter that died is not ahead of anybody
        ahead += 1
    return ahead + 1


@contextmanager
def reserve(
    weight: int = DEFAULT_WEIGHT,
    label: str = "",
    *,
    policy: Policy | None = None,
    root: Path | str | None = None,
    gate: bool | None = None,
    nowait: bool = False,
    load1: Callable[[], float] | None = None,
    stream: TextIO | None = None,
) -> Iterator[Reservation]:
    """Hold `weight` cores (or the gate rung) for the body, queueing honestly when they are taken.

    Nothing here is a daemon and nothing is fatal: a runs dir that cannot be written makes the
    reservation **inert** (run anyway, say so), `MEMGUARD_CAPACITY=0` makes it **off**, and
    `--nowait` makes it a recorded **bypass**; only a `wait_s` that expires refuses -- with the
    holders named, the reason printed, and `EXIT_UNKNOWN`.
    """
    if policy is None:
        from harness.core.capacity_profile import load_profile  # pyrefly: ignore[missing-import]

        chosen = load_profile().policy
    else:
        chosen = policy
    name = str(label or "")
    out = stream if stream is not None else sys.stderr
    wanted = clamp_weight(weight, chosen)
    gauge = load1 or globals()["load1"]
    is_gate_run = bool(gate) or is_gate(name, chosen)
    state = Reservation(weight=wanted, gate=is_gate_run, policy=chosen)

    if os.environ.get("MEMGUARD_CAPACITY", "").strip() == "0":
        state.capacity = "off"
        print(
            f"capacity: off (MEMGUARD_CAPACITY=0) — {name or 'this run'} not queued; "
            "the receipt records capacity=off so the bypass rate can be counted",
            file=out,
        )
        yield state
        return

    slot_dir = Path(root) if root is not None else run_root()
    slots = slot_dir / ".capacity"
    paths = _pool(slots, chosen, is_gate_run)
    if is_gate_run:
        wanted = min(wanted, len(paths))
        state.weight = wanted
    try:
        slots.mkdir(parents=True, exist_ok=True)
        canary = slots / f".canary-{os.getpid()}"
        canary.write_text("", encoding="utf-8")
        canary.unlink()
    except OSError as error:
        state.capacity = "inert"
        state.bypass = True
        print(
            f"capacity: inert (cannot write {slots}: {error.strerror or error}) — running "
            f"{name or 'this run'} without the queue; a lock CI cannot take is not a failed gate",
            file=out,
        )
        yield state
        return

    lead = float(gauge())
    if nowait:
        held, holders = _pool_state(paths)
        state.capacity = "bypass"
        state.bypass = True
        print(
            f"capacity: bypass (--nowait) · {'gate' if is_gate_run else 'cpu'} "
            f"{held}/{len(paths)} held by {_names(holders)} · running anyway; the receipt says "
            "bypass: true, and the kill criterion counts these rows",
            file=out,
        )
        yield state
        return

    started = time.monotonic()
    printed = -1.0
    marker = _marker(slots)
    taken: list[tuple[Path, int]] = []
    try:
        while True:
            lead = float(gauge())
            held, holders = _pool_state(paths)
            free = len(paths) - held
            over_load = not is_gate_run and chosen.load_ceiling > 0 and lead > chosen.load_ceiling
            if free >= wanted and not over_load:
                taken = _take(paths, wanted, name or "?", is_gate_run)
            if taken:
                break
            elapsed = time.monotonic() - started
            if elapsed >= chosen.wait_s:
                line = (
                    f"capacity: refused after {elapsed:.0f} s ("
                    f"{'gate' if is_gate_run else 'cpu'} {min(held + wanted, len(paths))}/"
                    f"{len(paths)} held by {_names(holders)}"
                    + (
                        f" · load1 {lead:.1f} > {chosen.load_ceiling:.1f} ceiling"
                        if over_load
                        else ""
                    )
                    + f") — nothing ran: a queue that cannot start says unknown "
                    f"(exit {EXIT_UNKNOWN}), never pass. Raise wait_s, take a smaller weight, "
                    "or record the bypass with MEMGUARD_CAPACITY_NOWAIT=1"
                )
                print(line, file=out)
                raise CapacityRefused(line)
            if printed < 0 or elapsed - printed >= chosen.wait_refresh_s:
                position = _position(marker) if marker is not None else 1
                state.position = position
                print(
                    _waiting_line(
                        gate=is_gate_run,
                        budget=len(paths),
                        held=held,
                        weight=wanted,
                        holders=holders,
                        lead=lead,
                        ceiling=chosen.load_ceiling,
                        elapsed=elapsed,
                        wait_s=chosen.wait_s,
                        position=position,
                    ),
                    file=out,
                )
                printed = elapsed
            time.sleep(min(POLL_S, max(0.02, chosen.wait_s - elapsed)))
        state.capacity = "gate" if is_gate_run else "held"
        state.held = tuple(path for path, _ in taken)
        yield state
    finally:
        for _, fd in taken:
            # The kernel releases the flock when the process dies; closing is the tidy half.
            with suppress(OSError):
                os.close(fd)
        if marker is not None:
            with suppress(OSError):
                marker.unlink()


# --- the command line: `report` for the profiler, `guard` for the shell ------------------------


def _main(argv: Sequence[str]) -> int:
    """`report [--json]` for the profiler, `guard ...` for the shell. Nothing else, by design.

    One entry point (`python -m harness.core.capacity`) so a caller never has to know which of the
    three modules owns a verb, and the two heavier ones are imported only when their verb is used:
    `guard` imports `fcntl` and reserves, `report` reads a file, and a lane that types `report` pays
    for neither.
    """
    words = [str(word) for word in argv]
    if not words or words[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    verb, rest = words[0], words[1:]
    if verb == "report":
        from harness.core import capacity_report  # pyrefly: ignore[missing-import]
        from harness.core.capacity_profile import load_profile  # pyrefly: ignore[missing-import]

        return capacity_report.render(rest, policy=load_profile().policy)
    if verb == "guard":
        from harness.core import capacity_guard  # pyrefly: ignore[missing-import]

        return capacity_guard.main(rest)
    print(f"capacity: unknown verb {verb!r} (report | guard)", file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    sys.exit(_main(sys.argv[1:]))
