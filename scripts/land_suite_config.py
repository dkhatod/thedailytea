"""The suite worker knob, suite paths and xdist flags for the landing floor and the nightly ratchet.

Split out of scripts/land_check.py for the 700-line ceiling; land_check re-exports every
name here so callers keep one entry point. `SUITE_PATHS` is the one owner of what the landing
receipt covers: every pytest root (`scripts/tests`, `backend/tests`, `harness/tests`,
`scripts/edition_reel/tests`, `harness/devx/tests`), not only `scripts/tests` (rot #12: a
receipt named `suite_green` that ran scripts/tests alone hid fresh-clone backend/harness reds).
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
# why: the inner make tests gets the owner-tests wall, not the 600 s manual default · land_check
# why: land_check carries the cap to verify_changed, which budgets its selected child · land_check
OWNER_TESTS_CAP_ENV = "TDTOBS_OWNER_TESTS_CAP"
#: The one spelling of the parallel pytest flags beside the width: `--dist loadfile` keeps one
#: test file's tests on one worker (a module fixture is built once), and `-p no:randomly` is the
#: repo's standard guard so a ratchet's frozen verdict cannot flip on test ordering.
DIST_FLAGS: tuple[str, ...] = ("--dist", "loadfile", "-p", "no:randomly")

# why: the landing receipt must name the whole suite, not scripts/tests only · rot #12 / LANDING.md
SUITE_PATHS: tuple[str, ...] = (
    "scripts/tests",
    "backend/tests",
    "harness/tests",
    "scripts/edition_reel/tests",
    "harness/devx/tests",
)

# why: corpus-backed tests run only where the untracked owner corpus exists · corpus-quality-gate-1
CORPUS_DIR: Path = Path("harness-local/corpus/real")
CORPUS_RECEIPT = "evidence/corpus_quality.json"

CORPUS_QUALITY_FILES: tuple[str, ...] = (
    "backend/tests/test_page_hashes.py",
    "backend/tests/test_curated_desk_flow.py",
    "backend/tests/test_curated_stories_phase2.py",
    "backend/tests/test_curated_variety.py",
    "backend/tests/test_curated_exhibit_corpus.py",
    "backend/tests/test_curated_page_compositions.py",
    "backend/tests/test_curated_rhythm_corpus_order.py",
    "backend/tests/test_curated_video_credit.py",
    "backend/tests/test_curated_real_pictures.py",
    "backend/tests/test_curated_spine_rules.py",
    "backend/tests/test_curated_reading_front.py",
    "backend/tests/test_curated_pairing_reading_page.py",
    "backend/tests/test_curated_stories.py",
    "backend/tests/test_curated_rest_sheet.py",
    "backend/tests/test_curated_back_page_geometry.py",
    "backend/tests/test_curated_drawing_second_consumer.py",
    "backend/tests/test_curated_picture_shape_corpus.py",
    "backend/tests/test_curated_short_entry_landings.py",
    "backend/tests/test_curated_rundown_source_line.py",
    "backend/tests/test_curated_watching_aired.py",
)


def corpus_present(root: Path = ROOT) -> bool:
    """Whether this tree carries the private corpus the corpus-quality stage needs."""
    return (root / CORPUS_DIR).is_dir()


def corpus_skip_line(count: int) -> str:
    """The one line a run or receipt prints when corpus-guarded tests were skipped."""
    return (
        f"land-suite: {count} corpus-guarded test(s) skipped (private corpus absent)"
        " — curation table not measured here"
    )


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

    `tests` defaults to `SUITE_PATHS` (every pytest root) so the landing receipt covers the whole
    Python suite; `known_reds` passes `tests="scripts/tests"` because its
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


def corpus_argv(
    python: str,
    junit: Path | str | None = None,
    *,
    workers: str | None = None,
) -> tuple[str, ...]:
    """The corpus-quality stage argv: the 20 named corpus files through the same suite runner."""
    return suite_argv(python, junit, tests=CORPUS_QUALITY_FILES, workers=workers)
