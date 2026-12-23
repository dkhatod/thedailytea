"""`land_check`'s worker flags, capacity clamp and the counts-line summary.

Split from `test_land_check.py` when the legacy-composer cutover's budget sweep found the file at
819 lines > its 700-line ceiling.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

# --- one owner for the worker flags and the profile clamp -----------------------------------------
#
# The selected path (`tests_cmd.child`) and the full suite (`suite_argv`) both run pytest in
# parallel through these two functions: `worker_flags` is the one spelling of `-n <width> --dist
# loadfile -p no:randomly`, and `clamped_workers` resolves the width against the capacity profile
# (`2` laptop-shared, `4` laptop-solo, the knob as asked on `ci`, which names no width).


def test_worker_flags_is_the_one_spelling_of_the_parallel_flags() -> None:
    assert land_check.worker_flags("2") == ("-n", "2", "--dist", "loadfile", "-p", "no:randomly")


def test_the_clamp_picks_two_four_or_none_from_the_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    assert land_check.clamped_workers() == "2"
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert land_check.clamped_workers() == "4"
    # `ci` names no width: the knob stays as asked, so xdist's own one-per-core stands.
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    assert land_check.clamped_workers() == "auto"


def test_the_worker_knob_is_honoured_and_clamped_by_the_rung(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(land_check.WORKERS_ENV, "3")
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    assert land_check.clamped_workers() == "2", "an explicit 3 on a 2-worker rung is clamped"
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert land_check.clamped_workers() == "3"
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    assert land_check.clamped_workers() == "3"
    monkeypatch.setenv(land_check.WORKERS_ENV, "two")
    with pytest.raises(land_check.SuiteConfigError, match=land_check.WORKERS_ENV):
        land_check.clamped_workers()


def test_the_owner_tests_summary_shows_the_counts_line_a_red_run_printed(
    tmp_path: Path,
) -> None:
    """`_summary` picked `selected 20 of 827` and then `cap 4000 MB guessed … 21 of 21`."""
    output = (
        "verify-changed: selected 20 of 827 test file(s); 807 not selected, none of them reached\n"
        "tests: 245 passed, 2 failed, 0 error, 0 deselected, 1 skipped · 76 s · peak 700 MB"
        " · exit 1\n"
        "   FAILED scripts.tests.test_x::test_y — assert False\n"
        "   cap 4000 MB guessed: no recorded peak for 21 of 21 file(s); make cost CMD=… prices it\n"
        "   lake: 1 receipt(s) folded in\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(1, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert detail.startswith("tests: 245 passed, 2 failed"), detail
    assert "red: scripts.tests.test_x::test_y" in detail, detail


def test_the_owner_tests_summary_prefers_a_refusal_over_a_later_selected_line(
    tmp_path: Path,
) -> None:
    output = (
        "verify-changed: selected 707 of 709 test file(s); 2 not selected\n"
        "verify-changed: red, exit 2 (make's code, not a count) · 6910 passed, 0 failed,"
        " 326 skipped\n"
        "verify-changed: exit 2 — NOT MEASURED: selected test file(s) measured nothing —"
        " backend/tests/test_curated_owner_findings.py\n"
        "verify-changed: selected 4 of 235 test file(s); 231 not selected, none of them reached\n"
        "verify-changed: green · skips not measured · selected by vitest\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(2, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 2
    assert "NOT MEASURED" in detail and "test_curated_owner_findings.py" in detail, detail


def test_owner_tests_step_runs_under_the_1500_s_cap(tmp_path: Path) -> None:
    """PR #146 push measured ~1185 s (960 Python + 190 frontend + 35 static); 1200 killed it."""
    sha = "a" * 40
    seen: dict[str, Any] = {}

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        joined = " ".join(argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            raise AssertionError(argv)
        if "verify_changed.py" in joined:
            seen["owner-tests"] = timeout
            seen["owner-env"] = env or {}
        elif "tip_stamps.py" in joined:
            seen["wall-signal"] = timeout
        return Ran(0, "ok\n", "", argv)

    assert land_check.run_checks(sha, root=tmp_path, run=fake) == 0
    assert seen["owner-tests"] == 1500, seen
    env: dict[str, str] = seen["owner-env"]
    assert env.get(land_check.OWNER_TESTS_CAP_ENV) == "1500", seen
    assert seen["wall-signal"] == 900, "the other stages keep the 900 s default"


def test_the_owner_tests_summary_prefers_a_red_line_over_a_later_selected_line(
    tmp_path: Path,
) -> None:
    output = (
        "verify-changed: whole suite red, exit 2 · 21 passed, 1 failed, 0 skipped"
        " · static 1.0 s + suite 20.0 s = 21.0 s · floor make verify-fast\n"
        "verify-changed: selected 8 of 236 test file(s); 228 not selected, none of them"
        " reached from the change by colocated e2e (7 in 1 route dir(s)) + vitest related"
        " (4 file(s) from vitest list --changed)\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(2, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 2
    assert detail.startswith("verify-changed: whole suite red"), detail
    assert len(detail.splitlines()[0]) <= 180, detail

    selected = (
        "verify-changed: selected 4 of 235 test file(s); 231 not selected\n"
        "verify-changed: red, exit 2 (make's code, not a count) · 3 passed, 1 failed"
        " · static 1.0 s + tests 2.0 s = 3.0 s\n"
        "verify-changed: selected 2 of 12 test file(s); 10 not selected\n"
    )

    def red_later(argv, *, cwd=None, env=None, timeout=None):
        return Ran(2, selected, "", tuple(str(a) for a in argv))

    _, selected_detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red_later)
    assert selected_detail.startswith("verify-changed: red, exit 2"), selected_detail
