"""The suite worker knob, suite paths and xdist flags for the landing floor and the nightly ratchet.

Split out of scripts/land_check.py for the 700-line ceiling; land_check re-exports every
name here so callers keep one entry point. `SUITE_PATHS` is the one owner of what the landing
receipt covers: every pytest root (`scripts/tests`, `backend/tests`, `harness/tests`,
`scripts/edition_reel/tests`, `harness/devx/tests`), not only `scripts/tests` (rot #12: a
receipt named `suite_green` that ran scripts/tests alone hid fresh-clone backend/harness reds).
"""

from __future__ import annotations

import ast
import math
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core.capacity_profile import clamp_workers, load_profile, nproc  # noqa: E402

WORKERS_ENV = "LAND_SUITE_WORKERS"
DEFAULT_WORKERS = "auto"
# why: the inner make tests gets the owner-tests wall, not the 600 s manual default · land_check
# why: land_check carries the cap to verify_changed, which budgets its selected child · land_check
OWNER_TESTS_CAP_ENV = "TDTOBS_OWNER_TESTS_CAP"
OWNER_TESTS_MARGIN = 30.0
PARITY_TRIO_FILES: tuple[str, ...] = (
    "scripts/tests/test_static_argv_parity.py",
    "harness/tests/test_selftest.py",
    "harness/tests/test_primitive_duplication.py",
)
PARITY_TRIO_OWNED_ENV = "TDTOBS_PARITY_TRIO_OWNED"


def selected_timeout(static_seconds: float) -> str | None:
    """The `TIMEOUT=` for `make tests` under `land-check`'s owner-tests cap, else `None`.

    `land_check` puts `TDTOBS_OWNER_TESTS_CAP` on the owner-tests step's child, so the selected
    pytest gets the same owner-tests wall the outer step allows instead of `Makefile`'s 600 s
    manual default. The static stage's measured seconds and a margin come off first, so the child
    times out and the audit can say NOT MEASURED inside the outer cap rather than being killed.
    A manual `make verify-changed` has no cap env and leaves `TIMEOUT ?= 600` in force.
    """
    raw = os.environ.get(OWNER_TESTS_CAP_ENV, "").strip()
    if not raw:
        return None
    try:
        cap = float(raw)
    except ValueError:
        return None
    budget = int(cap - math.ceil(static_seconds) - OWNER_TESTS_MARGIN)
    return str(max(1, budget))


#: The one spelling of the parallel pytest flags beside the width: `--dist loadfile` keeps one
#: test file's tests on one worker (a module fixture is built once), and `-p no:randomly` is the
#: repo's standard guard so a ratchet's frozen verdict cannot flip on test ordering.
DIST_FLAGS: tuple[str, ...] = ("--dist", "loadfile", "-p", "no:randomly")

# why: the landing receipt must name the whole suite, not scripts/tests only · rot #12 / LANDING.md
SUITE_PATHS: tuple[str, ...] = (
    "scripts/tests",
    "backend/tests",
    "harness/tests",
    "tools/test_visibility/tests",
    "scripts/edition_reel/tests",
    "harness/devx/tests",
)

# why: corpus-backed tests run only where the untracked owner corpus exists · corpus-quality-gate-1
CORPUS_DIR: Path = Path("harness-local/corpus/real")

CORPUS_QUALITY_FILES: tuple[str, ...] = (
    "backend/tests/test_compose_cache.py",
    "backend/tests/test_config.py",
    "backend/tests/test_config_roundtrip.py",
    "backend/tests/test_corpus_compose_cache_guard.py",
    "backend/tests/test_corpus_env_parameter.py",
    "backend/tests/test_curated_anilist_facts.py",
    "backend/tests/test_curated_anime_look.py",
    "backend/tests/test_curated_back_page_geometry.py",
    "backend/tests/test_curated_body_cut.py",
    "backend/tests/test_curated_boxes_corpus.py",
    "backend/tests/test_curated_breaks.py",
    "backend/tests/test_curated_cast_live.py",
    "backend/tests/test_curated_colophon_determinism.py",
    "backend/tests/test_curated_compose_settle.py",
    "backend/tests/test_curated_composition_language.py",
    "backend/tests/test_curated_contents_desks.py",
    "backend/tests/test_curated_corpus_snapshot.py",
    "backend/tests/test_curated_cover_census.py",
    "backend/tests/test_curated_cover_hierarchy.py",
    "backend/tests/test_curated_cover_promise.py",
    "backend/tests/test_curated_coverage_followups.py",
    "backend/tests/test_curated_covers.py",
    "backend/tests/test_curated_crown.py",
    "backend/tests/test_curated_cut_truth.py",
    "backend/tests/test_curated_desk_corpus.py",
    "backend/tests/test_curated_desk_flow.py",
    "backend/tests/test_curated_desk_flow_oracle.py",
    "backend/tests/test_curated_desk_page_content.py",
    "backend/tests/test_curated_desk_paper_truth.py",
    "backend/tests/test_curated_desk_room.py",
    "backend/tests/test_curated_desk_truth.py",
    "backend/tests/test_curated_dev_review.py",
    "backend/tests/test_curated_dev_review_corpus.py",
    "backend/tests/test_curated_drawing_second_consumer.py",
    "backend/tests/test_curated_drop_cap.py",
    "backend/tests/test_curated_edition_blocks.py",
    "backend/tests/test_curated_editor_corpus.py",
    "backend/tests/test_curated_editors_read.py",
    "backend/tests/test_curated_editors_read_corpus.py",
    "backend/tests/test_curated_eligibility_anilist.py",
    "backend/tests/test_curated_eligibility_oracle.py",
    "backend/tests/test_curated_emitters.py",
    "backend/tests/test_curated_every_item_once.py",
    "backend/tests/test_curated_exhibit_corpus.py",
    "backend/tests/test_curated_facts_corpus.py",
    "backend/tests/test_curated_fixture_night.py",
    "backend/tests/test_curated_form.py",
    "backend/tests/test_curated_form_facts.py",
    "backend/tests/test_curated_frame_truth.py",
    "backend/tests/test_curated_furniture.py",
    "backend/tests/test_curated_hash_order.py",
    "backend/tests/test_curated_hero_eligibility.py",
    "backend/tests/test_curated_j5_judge.py",
    "backend/tests/test_curated_lead_continuation.py",
    "backend/tests/test_curated_lead_rank.py",
    "backend/tests/test_curated_measured_overlay.py",
    "backend/tests/test_curated_measured_plans.py",
    "backend/tests/test_curated_more.py",
    "backend/tests/test_curated_more_live.py",
    "backend/tests/test_curated_more_live_reader.py",
    "backend/tests/test_curated_one_judge.py",
    "backend/tests/test_curated_opener.py",
    "backend/tests/test_curated_order_keys.py",
    "backend/tests/test_curated_page_air_measured.py",
    "backend/tests/test_curated_page_compositions.py",
    "backend/tests/test_curated_page_end.py",
    "backend/tests/test_curated_page_parts.py",
    "backend/tests/test_curated_pairing_reading_page.py",
    "backend/tests/test_curated_picture_absence.py",
    "backend/tests/test_curated_picture_scale.py",
    "backend/tests/test_curated_picture_shape_corpus.py",
    "backend/tests/test_curated_printed_sitting_corpus.py",
    "backend/tests/test_curated_quiet_and_end.py",
    "backend/tests/test_curated_reading_front.py",
    "backend/tests/test_curated_real_pictures.py",
    "backend/tests/test_curated_release_batches.py",
    "backend/tests/test_curated_rest_plate_night.py",
    "backend/tests/test_curated_rest_sheet.py",
    "backend/tests/test_curated_rest_sheet_cache.py",
    "backend/tests/test_curated_review_bundle_keys.py",
    "backend/tests/test_curated_rhythm.py",
    "backend/tests/test_curated_rhythm_corpus_order.py",
    "backend/tests/test_curated_route_desk_form.py",
    "backend/tests/test_curated_rundown_source_line.py",
    "backend/tests/test_curated_score_flatplan.py",
    "backend/tests/test_curated_semantic_framework.py",
    "backend/tests/test_curated_sequence.py",
    "backend/tests/test_curated_settle_cost.py",
    "backend/tests/test_curated_shape_layout_corpus.py",
    "backend/tests/test_curated_short_entry_landings.py",
    "backend/tests/test_curated_spine.py",
    "backend/tests/test_curated_spine_rules.py",
    "backend/tests/test_curated_stories.py",
    "backend/tests/test_curated_stories_phase2.py",
    "backend/tests/test_curated_story_dupes.py",
    "backend/tests/test_curated_suite_arrangement.py",
    "backend/tests/test_curated_template_wins.py",
    "backend/tests/test_curated_truth_minutes.py",
    "backend/tests/test_curated_variety.py",
    "backend/tests/test_curated_video.py",
    "backend/tests/test_curated_video_credit.py",
    "backend/tests/test_curated_watch_anime_pictures.py",
    "backend/tests/test_curated_watching_aired.py",
    "backend/tests/test_facts_brief.py",
    "backend/tests/test_facts_chrome_blocks.py",
    "backend/tests/test_facts_discussion.py",
    "backend/tests/test_facts_lead_frame.py",
    "backend/tests/test_facts_picture_kinds.py",
    "backend/tests/test_night_compose_shared.py",
    "backend/tests/test_page_hashes.py",
    "backend/tests/test_picture_facts_family.py",
    "backend/tests/test_picture_kind.py",
    "backend/tests/test_picture_quality.py",
    "backend/tests/test_picture_seam.py",
)
CORPUS_REFERENCE_NAMES = frozenset({"CORPUS", "MEASURED", "REFETCHED"})
CORPUS_API_NAMES = frozenset(
    {
        "real_day_plans",
        "build_real_bundles",
        "_real_days",
        "_real_pool",
        "real_nights",
        "load_live_house_bundles",
        "read_house_bundles",
        "requires_corpus",
        "day_page",
        "real_days",
    }
)
CORPUS_MODULES = frozenset(
    {
        "app.curated.probes.review",
        "app.curated.probes.day_source",
        "tests.compose_cache",
        "tests.curated_fixture.live",
        "tests.curated_real_nights",
        "tests.rest_sheet_cache",
    }
)
CORPUS_STRING_RE = re.compile(
    r"harness-local/corpus|\bTDT_[A-Z0-9_]*CORPUS[A-Z0-9_]*\b|\bcorpus\b",
    re.IGNORECASE,
)


class CorpusScanError(ValueError):
    """A corpus-referencing test file could not be read or parsed."""

    def __init__(self, errors: dict[str, str]):
        self.errors = dict(errors)
        detail = "; ".join(f"{path}: {why}" for path, why in self.errors.items())
        super().__init__(f"corpus reference scan failed: {detail}")


def _docstring_ids(tree: ast.AST) -> set[int]:
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                found.add(id(body[0].value))
    return found


def _corpus_lines(path: Path) -> tuple[int, ...]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as exc:
        raise CorpusScanError({str(path): str(exc)}) from exc
    docs = _docstring_ids(tree)
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id in CORPUS_REFERENCE_NAMES or node.id in CORPUS_API_NAMES:
                lines.add(node.lineno)
        elif isinstance(node, ast.Attribute):
            if node.attr in CORPUS_REFERENCE_NAMES or node.attr in CORPUS_API_NAMES:
                lines.add(node.lineno)
        elif isinstance(node, ast.Import):
            if any(alias.name in CORPUS_MODULES for alias in node.names):
                lines.add(node.lineno)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module in CORPUS_MODULES:
                lines.add(node.lineno)
            for alias in node.names:
                imported = f"{module}.{alias.name}" if module else alias.name
                if (
                    imported in CORPUS_MODULES
                    or alias.name in CORPUS_REFERENCE_NAMES
                    or alias.name in CORPUS_API_NAMES
                ):
                    lines.add(node.lineno)
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docs
            and CORPUS_STRING_RE.search(node.value)
        ):
            lines.add(node.lineno)
    return tuple(sorted(lines))


def _scan_corpus(root: Path) -> tuple[dict[str, tuple[int, ...]], dict[str, str]]:
    tests = root / "backend" / "tests"
    found: dict[str, tuple[int, ...]] = {}
    errors: dict[str, str] = {}
    for path in sorted(tests.rglob("test_*.py")):
        rel = path.relative_to(root).as_posix()
        try:
            lines = _corpus_lines(path)
        except CorpusScanError as exc:
            errors[rel] = next(iter(exc.errors.values()), str(exc))
            continue
        if lines:
            found[rel] = lines
    return found, errors


def corpus_reference_sites(root: Path = ROOT) -> dict[str, tuple[int, ...]]:
    """Every test file that references private corpus material, mapped to its source lines."""
    found, errors = _scan_corpus(root)
    if errors:
        raise CorpusScanError(errors)
    return found


def corpus_coverage_gaps(root: Path = ROOT) -> tuple[str, ...]:
    """Corpus-referencing test files the stage selection does not name or cannot scan."""
    found, errors = _scan_corpus(root)
    return tuple(sorted((set(found) - set(CORPUS_QUALITY_FILES)) | set(errors)))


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
    rungs: `laptop-shared` 3, `laptop-solo` 4, and `ci` names no clamp: `auto` resolves to this
    machine's logical cores (`nproc()`), not xdist's physical-only auto, which leaves half an SMT
    hosted runner unused. An explicit count is clamped by `capacity_profile.clamp_workers`, the
    same owner the pytest hook uses.
    """
    knob = suite_workers(workers)
    profile = load_profile()
    if knob in {"auto", "logical"}:
        return str(profile.width) if profile.width is not None else str(nproc())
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
    """The corpus-quality stage argv: every corpus-referencing test file through the same runner."""
    return suite_argv(python, junit, tests=CORPUS_QUALITY_FILES, workers=workers)
