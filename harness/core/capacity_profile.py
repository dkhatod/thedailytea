"""Which rung this machine is on, and the one width no run may exceed.

**The measured problem.** `scripts/memguard.sh` clamps `pytest -n` at the policy's `max_njobs`, and
nine lanes typed `uv run pytest -n auto` **directly** instead: `-n auto` is one worker per core, per
lane, so one fleet ran ~150 worker processes and no single `ps` view could show it. The clamp lived
in the one place a lane could step around. A guard with a bypass is a guard that measures the lanes
that did not need it.

**So the rung is read where every pytest run already passes.** The root `conftest.py` asks this
module for the profile's `max_njobs` and clamps `-n auto`, `-n logical` and an explicit `-n 18`
alike, printing one line (`xdist workers clamped 18 -> 2 by profile laptop-shared`). Width only:
workers change, selection and results do not.

**A profile is a named rung in `harness/harness.toml`, not a constant here.** `[profile.<name>]`
holds whichever keys of `[capacity]` that rung overrides -- today that is `max_njobs` alone, and the
table is the whole mechanism: a rung that wants `cpu_budget` or `nice` too adds a key and this file
applies it through `dataclasses.replace`, with no second code path to keep in step. **Every reader**
uses `load_profile(...).policy` -- `conftest.py` for width and `capacity_guard.main` for
admission -- and personal `MEMGUARD_<RUNG>` env vars layer above the profile (one file read,
one env parse).

**Selection is deterministic, and widening is typed.** `TDTOBS_PROFILE` names a profile; then `CI=1`
selects `ci`; then `~/.tdt/owner-active` (the hold file, CAPACITY-PROFILES.md section 3) selects
`laptop-shared`; then `[capacity] profile` in `harness.toml` decides. That last key defaults to
`laptop-shared`, **not** to `laptop-solo`: a machine that just rebooted, or a ninth relaunched lane,
must not be able to *widen* the fleet by saying nothing. `laptop-solo` (4 workers) is reached by
naming it, which is a person's decision and appears in every receipt it touches.

**What this cannot see, said here so nobody assumes it:** it clamps the width of a pytest process,
not the number of pytest processes -- nine lanes at `-n 2` is still 18 workers, and admission
(`capacity.py`) plus `make reap` (children whose lane is gone) are the other two thirds. It also
cannot clamp a run whose `conftest.py` never loads (`pytest --confcutdir`, a test tree outside this
checkout), and it does not price a worker: `max_njobs` is a rung, not a measurement.

Exit contract: none. This module is read, never run.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, get_type_hints

#: The ceiling the design suggests (`0.35 x nproc`), printed beside the policy so the number the
#: owner would set is visible rather than folklore. It is NOT the default: see the docstring.
LOAD_FRACTION = 0.35

#: Where a policy comes from when nobody names a file.
POLICY_PATH = Path(__file__).resolve().parents[1] / "harness.toml"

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
    origins = dict.fromkeys(table, label)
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
            raise ValueError(f"unknown capacity rung env {name}; accepted rungs are {accepted}")
    return chosen


def apply_env_rungs(policy: Policy, environ: Mapping[str, str] | None = None) -> Policy:
    """`policy` with the personal `MEMGUARD_*` rungs applied above it, provenance named."""
    overrides = env_rungs(environ)
    if not overrides:
        return policy
    origins = {**policy.origins, **{key: ENV_RUNG_KEYS[key] for key in overrides}}
    return replace(policy, **overrides, origins=origins)


def load_policy(
    path: Path | str | None = None, *, environ: Mapping[str, str] | None = None
) -> Policy:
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


__all__ = [
    "DEFAULT_PROFILE",
    "ENV_RUNG_KEYS",
    "HOLD_PATH",
    "LOAD_FRACTION",
    "POLICY_KEYS",
    "POLICY_PATH",
    "PROFILES",
    "PROFILE_ENV",
    "Policy",
    "Profile",
    "apply_env_rungs",
    "clamp_workers",
    "env_rungs",
    "load_policy",
    "load_profile",
    "nproc",
    "policy_from_table",
    "policy_target",
    "read_tables",
    "select_profile",
    "whole",
    "workers_line",
]

#: The three rungs a machine can be on. Data, not a schema: a fourth name in `harness.toml` is a
#: profile this file reads and `select_profile` refuses only because nobody declared it here --
#: which is the honest failure, since a typo (`laptop-shard`) must not silently select a default.
PROFILES: tuple[str, ...] = ("laptop-shared", "laptop-solo", "ci")

#: The rung a machine is on when nothing says otherwise: the one that protects a person at the
#: keyboard. Widening to `laptop-solo` is typed (`TDTOBS_PROFILE=laptop-solo`), never defaulted.
DEFAULT_PROFILE = "laptop-shared"

#: `TDTOBS_PROFILE` names the rung for one run; it is also how a test pins a rung with no
#: filesystem. Outside `TDT_` because the app's `Settings` refuses unknown names in that namespace.
PROFILE_ENV = "TDTOBS_PROFILE"

#: The owner-present hold file (CAPACITY-PROFILES.md section 3). Its existence -- not its content --
#: selects `laptop-shared` even when `TDTOBS_PROFILE` says `laptop-solo`: the hold is the person
#: saying "I am working here", and that is the one signal a lane must not be able to outvote.
HOLD_PATH = Path.home() / ".tdt" / "owner-active"

#: Keys `[profile.<name>]` may set: the policy's own keys, so a profile is a rung and not a dialect.
PROFILE_KEYS = POLICY_KEYS


@dataclass(frozen=True)
class Profile:
    """One named rung: its name, the file it came from, the keys it set, and the policy it yields.

    `policy` is the base `[capacity]` policy with this rung's keys replaced -- so every reader
    (the pytest clamp today, admission tomorrow) obeys one object rather than re-deriving a number.
    `rungs` is kept beside it because a printed line must be able to say *which* numbers the rung
    changed, and an empty `rungs` is a fact ("this profile overrides nothing"), not an absence.
    """

    name: str
    source: str
    rungs: Mapping[str, Any]
    policy: Policy

    @property
    def width(self) -> int | None:
        """The worker count this rung **names**, or `None` when it names none -- which is no clamp.

        The distinction is the whole difference between the three profiles: a rung that names a
        width (`laptop-shared` -> 2) clamps `pytest -n` at it; a rung that names no width (`ci`)
        leaves xdist alone, because a runner has no owner whose machine a wide run can ruin. A
        property rather than a policy lookup on purpose: falling back to `[capacity] max_njobs`
        here would quietly turn `ci` into a clamp and make the profile table a lie.
        """
        env_width = self.policy.origin("max_njobs") == ENV_RUNG_KEYS["max_njobs"]
        if "max_njobs" not in self.rungs and not env_width:
            # The rung names no width (`ci`) and no personal env rung names one either: no clamp.
            # This is a fact about the *key*, which is why it is read here and not from `policy` --
            # `policy.max_njobs` is always a number, and falling back to it would quietly turn
            # `ci` into a two-worker clamp.
            return None
        # The rung names a width: `policy` was narrowed by it, and `Policy` (one owner) refused a
        # value that is not a whole number when this `Profile` was built.
        return max(1, self.policy.max_njobs)

    def note(self) -> str:
        """One line naming the rung, where it came from, and the numbers it actually set."""
        changed = ", ".join(f"{key} {self.rungs[key]}" for key in sorted(self.rungs)) or "nothing"
        return f"profile: {self.name} (from {self.source or '(default)'}) · overrides {changed}"


def _tables(path: Path | str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    """`[capacity]` and `[profile]` from one read, or two empty tables when the file is unreadable.

    Delegates to `capacity.read_tables` so the one file-read owner is shared with `load_policy`:
    the file is read on every pytest process start and on every guarded run, and a reader that
    opens it twice can disagree with itself between the two opens.
    """
    target = Path(path) if path is not None else POLICY_PATH
    return read_tables(target)


def select_profile(
    name: str | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    hold: Path | str | None = None,
    declared: str = "",
) -> str:
    """The profile's name: the argument, else `TDTOBS_PROFILE`, `CI`, the hold file, `declared`.

    An unknown name is a `ValueError` and never a fallback: a lane that typed `laptop-shard` gets a
    refusal naming the three rungs, not a quiet two-worker run it will blame on xdist.
    """
    env = os.environ if environ is None else environ
    asked = (name or env.get(PROFILE_ENV) or "").strip()
    if asked:
        if asked in PROFILES:
            return asked
        raise ValueError(
            f"unknown profile {asked!r}: {PROFILE_ENV} must name one of {', '.join(PROFILES)}"
        )
    if str(env.get("CI", "")).strip():
        return "ci"
    if Path(hold if hold is not None else HOLD_PATH).exists():
        return "laptop-shared"
    declared = (declared or DEFAULT_PROFILE).strip()
    if declared not in PROFILES:
        raise ValueError(
            f"unknown profile {declared!r} in [capacity] profile: name one of {', '.join(PROFILES)}"
        )
    return declared


def load_profile(
    name: str | None = None,
    path: Path | str | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    hold: Path | str | None = None,
) -> Profile:
    """The rung this run is on, as a `Profile` whose `policy` is the base policy narrowed by it.

    A missing `[profile.<name>]` table is not an error: it means the rung overrides nothing and the
    `[capacity]` numbers stand (`ci`, whose whole point is that a runner has no owner to protect).
    A malformed value is a `TypeError`/`ValueError` from `Policy`, the same honest failure
    `load_policy` makes -- a profile that quietly ignored `max_njobs = "two"` would clamp nothing
    and say nothing.
    """
    env = os.environ if environ is None else environ
    target, explicit = policy_target(path, env)
    capacity, profiles = _tables(target)
    declared = str(capacity.get("profile", "") or "")
    chosen = select_profile(name, environ=env, hold=hold, declared=declared)
    base = policy_from_table(capacity, target)
    table = profiles.get(chosen)
    rungs = (
        {key: value for key, value in table.items() if key in PROFILE_KEYS}
        if isinstance(table, dict)
        else {}
    )
    if rungs:
        origins = {**base.origins, **dict.fromkeys(rungs, f"profile {chosen}")}
        narrowed = replace(base, **rungs, origins=origins)
    else:
        narrowed = base
    if not explicit:
        narrowed = apply_env_rungs(narrowed, env)
    return Profile(name=chosen, source=str(target), rungs=rungs, policy=narrowed)


def clamp_workers(wanted: int | None, profile: Profile) -> tuple[int, bool]:
    """`wanted` xdist workers kept at or under the rung, and whether that changed anything.

    Two numbers are returned, not one, because *did anything change* is the fact a printed line and
    a receipt need, and a caller that re-derived it from `wanted != got` would get `-n0` wrong.
    A rung that names no width (`ci`) never clamps; `wanted` of `None` or 0 never adds workers to a
    run nobody asked to parallelise. A negative count is xdist's "all cores minus n" spelling, so
    it is clamped by magnitude.
    """
    if not wanted:  # None, 0 or "-n0": a serial run is never made parallel by a clamp
        return 0, False
    limit = profile.width
    if limit is None:
        return abs(int(wanted)), False
    width = abs(int(wanted))
    if width <= limit:
        return width, False
    return limit, True


def workers_line(profile: Profile, wanted: int, got: int) -> str:
    """The one line a clamp prints, in the shape a receipt and a log can both be grepped for.

    Named once rather than formatted at the call site: the line is the proof (a clamp that changed
    a number and said nothing is indistinguishable from a misconfigured xdist), so its spelling
    belongs where the test can pin it.
    """
    return f"xdist workers clamped {wanted} -> {got} by profile {profile.name}"
