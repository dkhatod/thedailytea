"""What makes a test body able to fail.

A test that names no assertion *form* passes whatever the product does, so it
proves nothing while reading as coverage. Six such bodies shipped in one
red-team file and the suite reported `4 passed, 1 skipped, 1 xfailed`, rc 0.
`tests/conftest.py` fails one at its own run; `test_test_architecture.py` keeps
`KNOWN_UNASSERTED` in step with the tree.

**The forms, and nothing else.** A body can fail when it contains:

1. an `assert` statement — anywhere inside, so a `for` loop's assert counts;
2. `pytest.raises(...)`, `pytest.warns(...)` or `pytest.deprecated_call(...)` —
   the raise is the assertion;
3. `pytest.fail(...)` — the control that trips on the bad outcome;
4. a call to a helper whose name starts with `assert_` (`helpers.assert_ok(x)`);
5. nothing but `pytest.skip(...)`/`pytest.xfail(...)` — it cannot run here, and
   the run reports `skipped`/`xfailed` rather than a pass.

**Honest exceptions the rule cannot see**, so they are named here and counted in
`KNOWN_UNASSERTED` instead of being excused by a file list:

- a test that only proves a call does not raise (`validate_layout(x)`,
  `Database().dispose()`): the raise is the failure, but no keyword marks it;
- a test that only asserts a callback ran: rename its helper to `assert_*`, and
  the rule finds it;
- a parametrised table that asserts in a loop: rule 1 already finds the assert,
  so this needs no exception at all.

`KNOWN_UNASSERTED` is one frozen census, not a style: it may only shrink, and
`test_a_new_test_body_can_fail` fails the moment it drifts from the tree.
"""

from __future__ import annotations

import ast
from functools import cache
from pathlib import Path

#: A call to one of these is an assertion: the exception is the assertion.
ASSERTION_CALLS = frozenset(
    {"pytest.raises", "pytest.warns", "pytest.deprecated_call", "pytest.fail"}
)
#: A body made only of these cannot run here; the report already says so.
TERMINAL_CALLS = frozenset({"pytest.skip", "pytest.xfail", "pytest.importorskip"})
#: A helper that raises on a mismatch, by the convention that makes it findable.
ASSERTION_HELPER_PREFIX = "assert_"


def _dotted(node: ast.AST) -> str:
    """`pytest.raises(...)` as `"pytest.raises"`, `assert_ok(...)` as `"assert_ok"`."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _is_assertion(call: ast.Call) -> bool:
    dotted = _dotted(call.func)
    return dotted in ASSERTION_CALLS or dotted.split(".")[-1].startswith(ASSERTION_HELPER_PREFIX)


def _is_terminal(call: ast.Call) -> bool:
    return _dotted(call.func) in TERMINAL_CALLS


def _statements(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.stmt]:
    """The body without its docstring, so a docstring is not mistaken for a step."""
    return [
        statement
        for statement in node.body
        if not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant))
    ]


def unasserted_reason(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    """Why this test body cannot fail, or None when it names an assertion form."""
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            return None
        if isinstance(child, ast.Call) and _is_assertion(child):
            return None
    body = _statements(node)
    if body and all(
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Call)
        and _is_terminal(statement.value)
        for statement in body
    ):
        return None
    return (
        f"`{node.name}` names no assertion: no `assert`, no `pytest.raises`/`warns`/"
        "`fail`, no `assert_*` helper call. A test that cannot fail proves nothing;"
        " add the assertion, or make `pytest.skip` the whole body"
    )


def unasserted_tests(root: Path) -> dict[str, str]:
    """`file::test` -> why, for every test function under `root` that cannot fail."""
    found: dict[str, str] = {}
    for path in sorted(root.rglob("test_*.py")):
        if "__pycache__" in path.parts:
            continue
        for name, node in _test_functions(path).items():
            reason = unasserted_reason(node)
            if reason is not None:
                found[f"{path.relative_to(root)}::{name}"] = reason
    return found


@cache
def _test_functions(path: Path) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    """`name` -> node for the functions pytest collects here, parsed once.

    Module level and one level down for a `Test*` class: the surface pytest
    collects, not every `def` named `test_*` inside another function.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    bodies = [tree.body, *(node.body for node in tree.body if isinstance(node, ast.ClassDef))]
    return {
        node.name: node
        for body in bodies
        for node in body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test")
    }


def unasserted_reason_in(path: Path, name: str) -> str | None:
    """One test's reason, for a hook that already knows which test it is holding."""
    node = _test_functions(path).get(name)
    return unasserted_reason(node) if node is not None else None


#: The suite as it stands: every entry is one of the honest exceptions above, or
#: debt to pay. Measured 2026-12-13 over `backend/tests` (49 of 4 947 tests).
#: Shrink it; never add to it without a reason the docstring does not already give.
KNOWN_UNASSERTED = frozenset(
    {
        "test_auth.py::test_password_policy_accepts_12_chars",
        "test_auth.py::test_password_policy_has_no_composition_rules",
        "test_auth.py::test_role_dependency_allows_an_admin",
        "test_ceiling_env_knob.py::test_ceiling_env_is_inert_without_the_settings_env",
        "test_ceiling_env_knob.py::test_ceiling_env_knob_is_live_in_a_fresh_process",
        "test_composition_pending.py::test_compose_retries_once_when_retention_races_it",
        "test_composition_pending.py::test_retention_floor_sits_above_the_longest_allowed_window",
        "test_composition_pending.py::test_retention_never_prunes_the_latest_version_of_an_item",
        "test_curated_contracts_rules.py::test_a_page_plan_is_valid_once_its_bookkeeping_holds",
        "test_curated_cover_promise.py::test_an_inside_plate_names_a_page_that_prints_its_picture",
        "test_curated_desk_corpus.py::test_every_available_real_corpus_day",
        "test_curated_editor_corpus.py::test_a_fixture_plan_names_only_items_its_facts_hold",
        "test_curated_editor_corpus.py::test_the_magazine_style_can_print_every_feature_it_is_given",
        "test_curated_editors_read_corpus.py::test_corpus_fault_is_absent",
        "test_curated_style_fixture.py::test_an_edition_and_the_style_agree",
        "test_curated_style_fixture.py::test_the_style_satisfies_its_own_rules",
        "test_curated_tokens.py::test_every_reference_in_a_fragment_resolves",
        "test_db.py::test_database_disposes_cleanly",
        "test_dk0164_feed_groups_layout.py::test_a_group_of_two_terms_is_valid",
        "test_dk0164_feed_groups_layout.py::test_groups_combine_with_flat_tags",
        "test_layout_answers_contract.py::test_the_projection_it_builds_passes_the_schema",
        "test_layout_contents.py::test_a_contents_block_that_names_a_later_section_saves",
        "test_layout_contents.py::test_the_archive_flag_as_false_still_saves_on_a_contents_block",
        "test_layout_height.py::test_a_legacy_block_without_a_height_still_saves",
        "test_layout_height.py::test_every_height_is_accepted_on_save",
        "test_layout_look_width.py::test_a_block_look_and_width_are_accepted_on_save",
        "test_layout_look_width.py::test_a_legacy_block_with_neither_key_still_saves",
        "test_layout_look_width.py::test_automatic_is_accepted_for_both_keys",
        "test_layout_look_width.py::test_every_look_in_the_catalogue_is_accepted",
        "test_layout_look_width.py::test_every_width_is_accepted",
        "test_layout_service.py::test_a_margin_the_page_can_hold_is_accepted",
        "test_layout_service.py::test_a_valid_type_spec_is_accepted",
        "test_layout_service.py::test_an_authored_layout_with_blocks_and_a_dynamic_last_section_is_valid",
        "test_layout_service.py::test_the_default_preset_is_valid",
        "test_performance_telemetry.py::test_unwritable_path_never_raises",
        "test_plugins_sdk.py::test_protocol_accepts_duck_typed_context",
        "test_schema_invariants.py::test_a_block_range_cannot_run_backwards",
        "test_schema_invariants.py::test_a_half_placement_is_rejected",
        "test_schema_invariants.py::test_a_split_must_be_numbered_within_itself",
        "test_schema_invariants.py::test_a_split_part_must_name_its_blocks",
        "test_schema_invariants.py::test_canonical_url_requires_a_version",
        "test_schema_invariants.py::test_cross_tenant_cut_reference_is_rejected",
        "test_schema_invariants.py::test_invite_used_by_requires_used_at",
        "test_schema_invariants.py::test_item_version_appears_once_per_edition",
        "test_schema_invariants.py::test_page_references_have_one_shape",
        "test_schema_invariants.py::test_reasons_must_hold_structured_objects",
        "test_schema_invariants.py::test_sources_config_hash_unique_is_total",
        "test_schema_invariants.py::test_the_role_set_is_closed",
        "test_schema_invariants.py::test_the_same_part_twice_is_rejected",
    }
)
