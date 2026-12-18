"""The suite worker knob, suite paths and xdist flags for the landing floor and the nightly ratchet.

Split out of scripts/land_check.py for the 700-line ceiling; land_check re-exports every
name here so callers keep one entry point. `SUITE_PATHS` is the one owner of what the landing
receipt covers: the whole Python suite (`scripts/tests`, `backend/tests`, `harness/tests`), not
only `scripts/tests` (rot #12: a receipt named `suite_green` that ran scripts/tests alone hid
fresh-clone backend/harness reds).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core.capacity_profile import clamp_workers, load_profile  # noqa: E402

WORKERS_ENV = "LAND_SUITE_WORKERS"
DEFAULT_WORKERS = "auto"
#: The one spelling of the parallel pytest flags beside the width: `--dist loadfile` keeps one
#: test file's tests on one worker (a module fixture is built once), and `-p no:randomly` is the
#: repo's standard guard so a ratchet's frozen verdict cannot flip on test ordering.
DIST_FLAGS: tuple[str, ...] = ("--dist", "loadfile", "-p", "no:randomly")

#: The landing receipt's scope: every Python suite the floor owns. The receipt names this list,
#: and `land_check.suite_green` refuses a receipt whose scope is narrower, so an old
#: `scripts/tests`-only receipt cannot pass tip-audit. `known_reds` passes its own narrower
#: `tests="scripts/tests"` because its list is a scripts/tests ratchet.
SUITE_PATHS: tuple[str, ...] = ("scripts/tests", "backend/tests", "harness/tests")


def scope_covers(scope: object) -> bool:
    """Whether a receipt's `scope` names every directory in `SUITE_PATHS`."""
    return (
        isinstance(scope, list)
        and all(isinstance(one, str) for one in scope)
        and set(scope) >= set(SUITE_PATHS)
    )


def scope_refusal(receipt: str, scope: object) -> str:
    """The tip-audit reason a narrower receipt reds with (one owner beside `scope_covers`)."""
    return (
        f"{receipt} does not name the whole suite's scope (scope {scope!r};"
        f" expected {list(SUITE_PATHS)}): run `make land-suite` on a clean tree at this tree"
    )


class SuiteConfigError(ValueError):
    """The suite worker knob is not a width xdist can run."""


def suite_workers(value: str | None = None) -> str:
    """The width knob: `auto` by default, `logical`, or a positive whole number."""
    raw = (os.environ.get(WORKERS_ENV, DEFAULT_WORKERS) if value is None else value).strip()
    if not raw:
        return DEFAULT_WORKERS
    if raw in {"auto", "logical"}:
        return raw
    if raw.isdigit() and int(raw) >= 1:
        return str(int(raw))
    raise SuiteConfigError(
        f"{WORKERS_ENV} must be 'auto', 'logical' or a positive whole number; got {raw!r}"
    )


def worker_flags(width: str) -> tuple[str, ...]:
    """The parallel pytest flags: `-n <width> --dist loadfile -p no:randomly`, one owner.

    The full suite (`suite_argv`) and the selected path (`scripts/tests_cmd.py`'s child) both name
    these flags through this function, so the two paths cannot drift apart (`-p no:randomly` is
    the repo's standard guard: a ratchet reads a set, and a frozen test whose verdict depended on
    which test ran before it would flip between nights, measured 16 Dec).
    """
    return ("-n", width, *DIST_FLAGS)


def clamped_workers(workers: str | None = None) -> str:
    """The `-n` width a parallel run gets: the `LAND_SUITE_WORKERS` knob at the profile clamp.

    The root `conftest.py` clamps `pytest -n` at the profile's `max_njobs` after the child starts,
    but a selected run also states the width in its argv -- so a run whose rootdir has no root
    `conftest.py` is still bounded, and the observer's binding records the width it ran at. The
    rungs: `laptop-shared` 2, `laptop-solo` 4, and `ci` names no width, so the knob is kept as
    asked (`auto` stays `auto`: xdist's own one-per-core). An explicit count is clamped by
    `capacity_profile.clamp_workers`, the same owner the pytest hook uses.
    """
    knob = suite_workers(workers)
    profile = load_profile()
    if knob in {"auto", "logical"}:
        return str(profile.width) if profile.width is not None else knob
    return str(clamp_workers(int(knob), profile)[0])


def suite_argv(
    python: str,
    junit: Path | str | None = None,
    *,
    tests: str | Sequence[str] = SUITE_PATHS,
    workers: str | None = None,
) -> tuple[str, ...]:
    """The one parallel whole-suite argv the landing floor and the nightly ratchet share.

    `tests` defaults to `SUITE_PATHS` (scripts/tests, backend/tests, harness/tests) so the landing
    receipt covers the whole Python suite; `known_reds` passes `tests="scripts/tests"` because its
    frozen list is a scripts/tests ratchet. Slow tests are included (no `-m` filter): a scope that
    left `slow` out would be a second narrower receipt under the same name.

    The knob text is passed through (`-n auto` by default) because `workers` in the receipt
    records the knob; `conftest.py` clamps the width at the profile rung, and `clamped_workers` is
    the same clamp resolved to a number when a caller wants the width in the argv. `junit=None`
    omits `--junitxml`: the observed truth run refuses a caller-supplied one, and its counts come
    from the run row instead.
    """
    paths = (tests,) if isinstance(tests, str) else tuple(tests)
    argv = (
        python,
        "-m",
        "pytest",
        *paths,
        "-q",
        *worker_flags(suite_workers(workers)),
    )
    return argv if junit is None else (*argv, f"--junitxml={junit}")
