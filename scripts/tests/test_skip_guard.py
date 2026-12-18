"""The rule that separates a skipped owning test from an honest private-material guard.

Measured 18 Dec (rot #9, review-edition-api-leak-1): `make verify-changed` without
`TEST_DATABASE_URL` exited 0 and printed green — 44 passed, 20 skipped — while all 19 selected
`test_edition_api.py` DB tests skipped invisibly. These tests pin the classification the gate
uses, the private-material allowlist that must stay green (a fresh clone has no `harness-local/`),
and the junit reader land-suite shares.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from scripts import skip_guard

DB_REASON = "no TEST_DATABASE_URL (set it to a disposable Postgres)"
PRIVATE_REASONS = (
    "the private material is not here (harness-local/corpus/measured)",
    "the private corpus is not here (harness-local/corpus)",
    "the corpus has no day 'live-2026-11-16' in harness-local/corpus",
    "the showcase definition is not here (harness-local/agent-workflow/evidence/showcases/a.json)",
    "the showcase corpus day is not here (harness-local/corpus/measured/x.json)",
    "the private corpus is absent",
    "the measured corpus is absent; harness-local/corpus/measured is not carried by a worktree",
    "the open corpus is not checked in",
)


def _row(outcome: str, reason: str = "", reason_code: str = "") -> dict[str, str]:
    code = reason_code or ("skip" if outcome == "skipped" else "ok")
    return {"outcome": outcome, "reason_code": code, "skip_reason": reason or None}  # type: ignore[dict-item]


def test_the_env_name_is_read_out_of_the_reason() -> None:
    assert skip_guard.env_names(DB_REASON) == ("TEST_DATABASE_URL",)
    assert skip_guard.env_names("no DATABASE_URL in .env or the environment") == ("DATABASE_URL",)
    assert skip_guard.env_names("the private corpus is absent") == ()


def test_every_private_material_guard_reason_is_allowed_and_none_names_an_env() -> None:
    for reason in PRIVATE_REASONS:
        assert skip_guard.is_private_material(reason), reason
        assert skip_guard.env_names(reason) == (), reason


def test_a_file_whose_tests_all_skip_for_a_missing_env_refuses_naming_file_reason_and_env() -> None:
    audit = skip_guard.audit_rows(
        {"backend/tests/test_edition_api.py": [_row("skipped", DB_REASON)] * 19},
        expected=("backend/tests/test_edition_api.py",),
    )
    assert audit.measured is True
    assert (audit.passed, audit.failed, audit.skipped) == (0, 0, 19)
    assert "NOT MEASURED" not in audit.refusal  # the refusal is the sentence; the gate adds exit 2
    assert "backend/tests/test_edition_api.py" in audit.refusal
    assert DB_REASON in audit.refusal
    assert "TEST_DATABASE_URL" in audit.refusal


def test_one_env_skip_in_a_file_whose_other_tests_passed_still_refuses() -> None:
    audit = skip_guard.audit_rows(
        {
            "backend/tests/test_http_telemetry.py": [
                _row("passed"),
                _row("skipped", "no TEST_DATABASE_URL in .env or the environment"),
            ]
        },
        expected=("backend/tests/test_http_telemetry.py",),
    )
    assert (audit.passed, audit.failed, audit.skipped) == (1, 0, 1)
    assert "TEST_DATABASE_URL" in audit.refusal


def test_a_whole_file_private_material_guard_stays_green() -> None:
    for reason in PRIVATE_REASONS:
        audit = skip_guard.audit_rows(
            {"scripts/edition_reel/tests/test_stages.py": [_row("skipped", reason)] * 3},
            expected=("scripts/edition_reel/tests/test_stages.py",),
        )
        assert audit.refusal == "", (reason, audit.refusal)
        assert (audit.passed, audit.failed, audit.skipped) == (0, 0, 3)


def test_a_whole_file_skip_for_a_missing_dependency_refuses() -> None:
    reason = "the subject model or its runtime is not installed"
    audit = skip_guard.audit_rows(
        {"backend/tests/test_subject_mask.py": [_row("skipped", reason)] * 3},
        expected=("backend/tests/test_subject_mask.py",),
    )
    assert "backend/tests/test_subject_mask.py" in audit.refusal
    assert reason in audit.refusal


def test_an_xfail_is_skipped_by_design_not_a_missing_dependency() -> None:
    audit = skip_guard.audit_rows(
        {"scripts/tests/test_x.py": [_row("skipped", "known bug 12", reason_code="xfail")]},
        expected=("scripts/tests/test_x.py",),
    )
    assert audit.refusal == ""


def test_a_selected_file_with_no_test_results_is_not_measured() -> None:
    audit = skip_guard.audit_rows({}, expected=("backend/tests/test_edition_api.py",))
    assert "backend/tests/test_edition_api.py" in audit.refusal
    assert "no test result" in audit.refusal


def test_a_passing_file_reports_its_counts_and_no_refusal() -> None:
    audit = skip_guard.audit_rows(
        {"scripts/tests/test_mod.py": [_row("passed"), _row("passed")]},
        expected=("scripts/tests/test_mod.py",),
    )
    assert audit.refusal == ""
    assert (audit.measured, audit.passed, audit.failed, audit.skipped) == (True, 2, 0, 0)


def test_junit_skips_name_the_env_and_leave_private_material_guards_alone() -> None:
    db = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="1" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_edition_api" name="test_x">'
        f'<skipped type="pytest.skip" message="{DB_REASON}">skipped</skipped>'
        "</testcase></testsuite>"
    )
    refusal = skip_guard.junit_refusal(db)
    assert "TEST_DATABASE_URL" in refusal
    assert "test_edition_api" in refusal
    corpus = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="1" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_curated_form" name="test_y">'
        '<skipped type="pytest.skip" message="the private corpus is not here">skipped</skipped>'
        "</testcase></testsuite>"
    )
    assert skip_guard.junit_refusal(corpus) == ""
