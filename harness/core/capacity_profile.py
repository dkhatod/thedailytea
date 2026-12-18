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
uses `load_profile(...).policy` -- `conftest.py` for width and `capacity_guard.main` for admission --
and personal `MEMGUARD_<RUNG>` env vars layer above the profile (one file read, one env parse).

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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from harness.core.capacity import (  # pyrefly: ignore[missing-import]
    ENV_RUNG_KEYS,
    POLICY_KEYS,
    POLICY_PATH,
    Policy,
    apply_env_rungs,
    policy_from_table,
    policy_target,
    read_tables,
)

__all__ = [
    "DEFAULT_PROFILE",
    "HOLD_PATH",
    "PROFILES",
    "PROFILE_ENV",
    "Profile",
    "clamp_workers",
    "load_profile",
    "select_profile",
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
        origins = {**base.origins, **{key: f"profile {chosen}" for key in rungs}}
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
