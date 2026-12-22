"""The rule that separates a skipped owning test from an honest private-material guard.

Measured 18 Dec (rot #9, review-edition-api-leak-1): `make verify-changed` without
`TEST_DATABASE_URL` exited 0 and printed green — 44 passed, 20 skipped — while all 19 selected
`test_edition_api.py` DB tests skipped invisibly. These tests pin the classification the gate
uses, the private-material allowlist that must stay green (a fresh clone has no `harness-local/`),
and the junit reader land-suite shares.
"""

from __future__ import annotations

import ast
import xml.etree.ElementTree as ET
from pathlib import Path

from harness.bin.tdt_test_visibility import selector  # pyrefly: ignore[missing-import]
from scripts import skip_guard
from scripts.land_suite_config import SUITE_PATHS

REPO = Path(__file__).resolve().parents[2]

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
    # Every private-material guard reason present in this tree (18 Dec), including the five the
    # review found missing from the allowlist: a whole-file skip on any of these must stay green.
    "the private corpus is not here",
    "the private corpus is not in this clone ({CORPUS}); harness-local/ is untracked",
    "the private corpus is absent; harness-local/ is untracked",
    "the private corpus and its labels are not in this clone",
    "the AniList label file is absent",
    "saved day is not local",
    "saved watching day is not local",
    "real review bundle is not local",
    "the local review bundle is not in this checkout",
    "corpus is not local",
    "taste ledger is not local",
    "the reel is not here",
    "the owner has not tapped a verdict yet ({VERDICTS.name})",
    "the owner has not exported an answer key yet",
    "harness-local/ is not versioned: the briefs gate lives only in a manager checkout",
)

#: Whole-file guards in the tree that are *not* private material: a missing model runtime must
#: refuse, so the tree scan below cannot turn them into an allowed guard.
NON_PRIVATE_WHOLE_FILE_REASONS = frozenset(
    {
        "docker compose config needs the compose CLI",
        "the text model or its runtime is not installed",
        "inside a scratch tree's precheck run",
    }
)

#: Non-private reasons the allowlist must keep refusing, even when they mention harness-local/.
NON_PRIVATE_REASONS = (
    "the subject model or its runtime is not installed",
    "the text model or its runtime is not installed",
    "the matting models are not on this machine (core/models/README.md)",
    "the upscaler model or its runtime is absent",
    "the subject model is not here",
    "the text model or its runtime is not here",
    "postgres not reachable (harness-local/)",
    "the corpus in harness-local/ is missing (real env problem?)",
    "No module named fitz",
)

#: The tree's whole-file guards are parsed instead of typed: a new module-level private guard must
#: fail this test until the allowlist names it, never silently miss the allowlist.
TEST_ROOTS = ("backend/tests", "scripts")


def _constant_map(tree: ast.Module) -> dict[str, str]:
    """Module-level string constants, including simple f-strings, so `reason=NAME` resolves."""
    values: dict[str, str] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign | ast.AnnAssign) or node.value is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if len(targets) != 1 or not isinstance(targets[0], ast.Name):
            continue
        text = _reason_text(node.value, values)
        if text is not None:
            values[targets[0].id] = text
    return values


def _reason_text(node: ast.expr, constants: dict[str, str]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue):
                inner = value.value
                # why: an unresolved f-string is not an env-looking token · scripts/tests
                parts.append(
                    constants[inner.id]
                    if isinstance(inner, ast.Name) and inner.id in constants
                    else "<expr>"
                )
        return "".join(parts)
    return None


def _whole_file_guard_reasons() -> list[tuple[str, str]]:
    """Every module-scope `pytestmark` skip and `allow_module_level` skip in the test trees."""
    roots = [REPO / root for root in TEST_ROOTS]
    files = sorted(
        {
            path
            for root in roots
            for path in root.rglob("test_*.py")
            if not {".venv", "node_modules", "__pycache__"} & set(path.parts)
        }
    )
    found: list[tuple[str, str]] = []
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        constants = _constant_map(tree)
        for node in tree.body:
            values = (
                list(node.value.elts)
                if isinstance(node, ast.Assign | ast.AnnAssign)
                and isinstance(node.value, ast.List | ast.Tuple)
                else [node.value]
                if isinstance(node, ast.Assign | ast.AnnAssign)
                else []
            )
            for value in values:
                if isinstance(value, ast.Call) and getattr(value.func, "attr", None) in {
                    "skipif",
                    "skip",
                }:
                    reason = _whole_file_reason(value, constants)
                    if reason is not None:
                        found.append((path.relative_to(REPO).as_posix(), reason))
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call):
                continue
            module_level = any(
                keyword.arg == "allow_module_level"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
                for keyword in call.keywords
            )
            if getattr(call.func, "attr", None) == "skip" and module_level:
                reason = _whole_file_reason(call, constants)
                if reason is not None:
                    found.append((path.relative_to(REPO).as_posix(), reason))
    return found


def _whole_file_reason(call: ast.Call, constants: dict[str, str]) -> str | None:
    for keyword in call.keywords:
        if keyword.arg == "reason":
            return _reason_text(keyword.value, constants)
    if call.args:
        return _reason_text(call.args[0], constants)
    return None


def _row(outcome: str, reason: str = "", reason_code: str = "") -> dict[str, object]:
    code = reason_code or ("skip" if outcome == "skipped" else "ok")
    return {"outcome": outcome, "reason_code": code, "skip_reason": reason or None}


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


def test_junit_module_level_skip_reads_the_reason_from_the_child_text() -> None:
    """A module-level `pytest.skip(..., allow_module_level=True)` emits message="collection
    skipped" with the real reason only in the element text; the env rule must still fire."""
    suite = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="1" failures="0" errors="0" skipped="1">'
        '<testcase classname="scripts.tests.test_briefs_lint" name="test_x">'
        '<skipped type="pytest.skip" message="collection skipped">'
        "('scripts/tests/test_briefs_lint.py', 29,"
        " 'Skipped: no TEST_DATABASE_URL in the environment')"
        "</skipped></testcase></testsuite>"
    )
    refusal = skip_guard.junit_refusal(suite)
    assert "TEST_DATABASE_URL" in refusal, refusal
    assert "test_briefs_lint" in refusal, refusal


def test_corpus_stage_refuses_any_non_xfail_skip_with_its_reason() -> None:
    present = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="2" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_x" name="test_a"/>'
        '<testcase classname="backend.tests.test_picture_quality" name="test_b">'
        '<skipped type="pytest.skip" message="the AniList label file is absent">skipped</skipped>'
        "</testcase></testsuite>"
    )
    refusal = skip_guard.corpus_stage_refusal(present)
    assert "test_picture_quality" in refusal, refusal
    assert "the AniList label file is absent" in refusal, refusal
    env = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="1" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_db" name="test_b">'
        f'<skipped type="pytest.skip" message="{DB_REASON}">skipped</skipped>'
        "</testcase></testsuite>"
    )
    assert "TEST_DATABASE_URL" in skip_guard.corpus_stage_refusal(env)


def test_corpus_stage_allows_an_xfail_skip_by_design() -> None:
    suite = ET.fromstring(  # noqa: S314 - a string literal written by this test
        '<testsuite tests="1" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_x" name="test_y">'
        '<skipped type="pytest.xfail" message="known bug">xfail</skipped>'
        "</testcase></testsuite>"
    )
    assert skip_guard.corpus_stage_refusal(suite) == ""


def test_runtime_env_and_bare_harness_local_reasons_are_not_private_material() -> None:
    for reason in NON_PRIVATE_REASONS:
        assert not skip_guard.is_private_material(reason), reason


def test_an_env_named_skip_still_refuses_first_when_it_mentions_harness_local() -> None:
    reason = "no TEST_DATABASE_URL in harness-local/.env"
    assert not skip_guard.is_private_material(reason)
    audit = skip_guard.audit_rows(
        {"backend/tests/test_edition_api.py": [_row("skipped", reason)] * 2},
        expected=("backend/tests/test_edition_api.py",),
    )
    assert "TEST_DATABASE_URL" in audit.refusal
    assert "missing required environment" in audit.refusal


def test_corpus_guard_predicate_matches_every_corpus_guard_and_not_other_skips() -> None:
    """The corpus marker is one predicate: every corpus-guard reason matches, env/runtime do not."""
    for reason in PRIVATE_REASONS:
        if "corpus" in reason.lower():
            assert skip_guard.is_corpus_guard(reason), reason
    for reason in (DB_REASON, "the text model or its runtime is not installed"):
        assert not skip_guard.is_corpus_guard(reason), reason
    assert skip_guard.is_corpus_guard("the private corpus is not here")
    assert skip_guard.is_corpus_guard(
        "the private corpus is not in this clone (x); harness-local/ is untracked"
    )
    assert skip_guard.is_corpus_guard("the open corpus is not checked in")


def test_corpus_skipped_counts_only_non_xfail_corpus_skips() -> None:
    rows = [
        _row("skipped", "the private corpus is absent"),
        _row("passed"),
        _row("skipped", "known bug 12", reason_code="xfail"),
        _row("skipped", "the private corpus is not here"),
        _row("skipped", "the open corpus is not checked in"),
        _row("skipped", DB_REASON),
    ]
    assert skip_guard.corpus_skipped(rows) == 3


def _has_test_definition(tree: ast.Module) -> bool:
    return any(
        (isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test_"))
        or (isinstance(node, ast.ClassDef) and node.name.startswith("Test"))
        for node in ast.walk(tree)
    )


def _test_named_modules_without_tests(root: Path) -> list[str]:
    found: list[str] = []
    for relative in SUITE_PATHS:
        for path in sorted((root / relative).rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            name = path.relative_to(root).as_posix()
            if not selector._is_test_file(name):
                continue
            if not _has_test_definition(ast.parse(path.read_text(encoding="utf-8"))):
                found.append(name)
    return found


def test_every_test_named_module_in_the_pytest_roots_holds_a_test() -> None:
    """A test-named helper with no tests is selected, then refuses rule 4 as NOT MEASURED.

    `selector._is_test_file` follows pytest's filename rule, so a fixture or support module that
    wears a `test_*.py` name enters the selection, collects no testcase, writes no `test_results`
    row and makes `skip_guard` refuse the whole gate. A helper belongs in a non-test name
    (`*_fixtures.py`); this guard names any test-named module in the pytest roots holding no test.
    """
    assert _test_named_modules_without_tests(REPO) == []


def test_the_testless_module_guard_fires_on_a_fixture_named_like_a_test(tmp_path: Path) -> None:
    package = tmp_path / "backend" / "tests"
    package.mkdir(parents=True)
    (package / "test_a_fixture.py").write_text('"""Helpers, no tests."""\n', encoding="utf-8")
    (package / "test_a_real_test.py").write_text(
        "def test_one():\n    assert True\n", encoding="utf-8"
    )
    assert _test_named_modules_without_tests(tmp_path) == ["backend/tests/test_a_fixture.py"]


def test_every_whole_file_guard_in_the_tree_is_classified_by_the_allowlist() -> None:
    """Tree-derived guard: a new whole-file private guard cannot silently miss the allowlist.

    Every module-level `pytestmark` skip or `allow_module_level` skip under backend/tests and
    scripts must be either allowed as private material or one of the known runtime guards that
    refuse. A new private guard whose reason the markers do not know fails here until it is named.
    """
    guards = _whole_file_guard_reasons()
    assert len(guards) >= 20, guards
    unexpected = [
        (file_name, reason)
        for file_name, reason in guards
        if not skip_guard.is_private_material(reason)
        and reason not in NON_PRIVATE_WHOLE_FILE_REASONS
    ]
    assert not unexpected, (
        "whole-file guard is neither private-material allowlisted nor a known runtime guard",
        unexpected,
    )
    for file_name, reason in guards:
        if skip_guard.is_private_material(reason):
            assert skip_guard.env_names(reason) == (), (file_name, reason)
        if "corpus" in reason.lower():
            assert skip_guard.is_corpus_guard(reason), (file_name, reason)
