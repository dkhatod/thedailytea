"""Declared data edges in ``scripts/impact.py``: global censuses, config and tool joins.

A test that reads a file or a whole source tree by path has no static import edge.
These tests pin the declared rung on the exact shapes the CI audit found missed
(reason-code census over backend/app, vulture baseline, Makefile/tool joins,
the extensionless tools/observe script) with a negative control on the same tree
without the row, plus the live checkout's rows and the load_pool import reach.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import impact, land_suite_config, verify_changed  # noqa: E402
from tools.test_visibility import selector, selector_data  # noqa: E402

MAKEFILE = "selftest:\n\t@echo ok\n"
MODULE = "VALUE = 1\n"
TEST_MOD = "from scripts.mod import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n"
CENSUS_TEST = (
    "from pathlib import Path\n\n\ndef test_census():\n"
    "    assert (Path(__file__).resolve().parents[2] / 'scripts/mod.py').is_file()\n"
)
VISIBILITY = '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n'


def _git(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _base_repo(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "edges@test.invalid")
    _git(root, "config", "user.name", "Edges Test")
    _write(root, "Makefile", MAKEFILE)
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/mod.py", MODULE)
    _write(root, "scripts/tests/__init__.py", "")
    _write(root, "scripts/tests/test_mod.py", TEST_MOD)
    _write(root, "scripts/tests/test_census.py", CENSUS_TEST)
    _write(root, "pyproject.toml", VISIBILITY)
    for rel, text in files.items():
        _write(root, rel.replace("__", "/"), text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def test_a_declared_glob_edge_selects_a_global_census_test_with_no_import_edge(
    tmp_path: Path,
) -> None:
    root = _base_repo(tmp_path)
    _write(root, "scripts/mod.py", MODULE + "OTHER = 2\n")
    missed = impact.select(root, "HEAD")
    assert missed.changed == ("scripts/mod.py",), missed.changed
    assert missed.tests == ("scripts/tests/test_mod.py",), missed.tests
    assert missed.fallback == "", missed.fallback
    assert "declared" not in missed.rule, missed.rule

    edge = VISIBILITY + (
        '\n[[tool.tdt.visibility.data_edges]]\nglob = "scripts/*.py"\n'
        'tests = ["scripts/tests/test_census.py"]\n'
        'why = "the census test reads scripts by path"\n'
        "places = false\n"
    )
    _write(root, "pyproject.toml", edge)
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/mod.py",), found.changed
    assert found.tests == (
        "scripts/tests/test_census.py",
        "scripts/tests/test_mod.py",
    ), found.tests
    assert found.fallback == "", found.fallback
    assert "declared" in found.rule, found.rule
    assert verify_changed.route(found) == verify_changed.SELECTED


def test_a_changed_extensionless_script_selects_observer_tests_through_declared_edge(
    tmp_path: Path,
) -> None:
    layout = '[tool.tdt.visibility]\npath_roots = ["tools/", ""]\nscan_roots = ["tools"]\n'
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "edges@test.invalid")
    _git(root, "config", "user.name", "Edges Test")
    _write(root, "tools/observe", "#!/usr/bin/env python3\nVALUE = 1\n")
    _write(
        root,
        "tools/test_visibility/tests/test_observer.py",
        "def test_observer_wrapper():\n    assert True\n",
    )
    _write(root, "pyproject.toml", layout)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")

    _write(root, "tools/observe", "#!/usr/bin/env python3\nVALUE = 2\n")
    missed = impact.select(root, "HEAD")
    assert missed.changed == (), missed.changed
    assert missed.data == (), missed.data
    assert missed.tests == (), missed.tests
    assert missed.fallback == "", missed.fallback
    assert verify_changed.route(missed) == verify_changed.DOC_ONLY

    edge = layout + (
        '\n[[tool.tdt.visibility.data_edges]]\nglob = "tools/observe"\n'
        'tests = ["tools/test_visibility/tests/test_observer.py"]\n'
        'why = "the test spawns the observer entry script as a child"\n'
    )
    _write(root, "pyproject.toml", edge)
    found = impact.select(root, "HEAD")
    assert found.changed == (), found.changed
    assert found.data == ("tools/observe",), found.data
    assert found.tests == ("tools/test_visibility/tests/test_observer.py",), found.tests
    assert found.fallback == "", found.fallback
    assert found.rule.startswith("declared"), found.rule
    assert verify_changed.route(found) == verify_changed.SELECTED
    assert not selector._is_test_file("tools/observe")
    assert not selector._is_test_file("scripts/test_taxonomy.py")


def test_this_checkout_declares_the_global_config_and_docs_joins() -> None:
    by_glob = {edge.glob: edge for edge in impact.data_edges(impact.ROOT)}
    rows = {glob: set(edge.tests) for glob, edge in by_glob.items()}
    for glob in ("backend/app/**", "backend/tests/**/test_*.py", "scripts/*.py", "harness/**/*.py"):
        assert by_glob[glob].places is False, glob
    assert by_glob["backend/vulture_baseline.txt"].places is True
    assert by_glob["Makefile"].places is True
    assert by_glob["tools/observe"].places is True
    expected = {
        "backend/app/**": {
            "backend/tests/test_reason_coverage.py",
            "backend/tests/test_error_contract.py",
            "backend/tests/test_proof3_clock_contract.py",
            "harness/tests/test_primitive_duplication.py",
        },
        "backend/tests/**/test_*.py": {"backend/tests/test_reason_coverage.py"},
        "scripts/*.py": {
            "scripts/tests/test_script_cli_imports.py",
            "harness/tests/test_primitive_duplication.py",
        },
        "harness/**/*.py": {"harness/tests/test_primitive_duplication.py"},
        "backend/vulture_baseline.txt": {"harness/tests/test_verification_workflow.py"},
        "tools/observe": {
            "tools/test_visibility/tests/test_observer.py",
            "tools/test_visibility/tests/test_visibility_cli.py",
            "scripts/tests/test_verify_changed_selection.py",
        },
        "Makefile": {
            "scripts/tests/test_trial_report.py",
            "harness/tests/test_verification_workflow.py",
            "harness/tests/test_ci_names_the_size_gate.py",
        },
        ".github/workflows/*.yml": {
            "harness/tests/test_verification_workflow.py",
            "harness/tests/test_nightly_jobs.py",
            "harness/tests/test_verify_jobs.py",
            "scripts/tests/test_explain_provenance.py",
        },
        "pyproject.toml": {
            "scripts/tests/test_blind_inventory.py",
            "tools/test_visibility/tests/test_visibility_impact.py",
        },
        "harness/harness.toml": {"harness/tests/test_gate.py"},
        "**/*.md": {
            "scripts/tests/test_vocab.py",
            "scripts/tests/test_agent_context_layers.py",
            "harness/tests/test_product_boundary.py",
        },
        "docs/**": {"harness/tests/test_product_boundary.py"},
        "docs/tooling.md": {
            "harness/tests/test_docker_boot_build_cache.py",
            "harness/tests/test_nightly_jobs.py",
            "scripts/tests/test_check_perf.py",
            "scripts/tests/test_revamp_ci_audit.py",
        },
        "AGENTS.md": {
            "harness/tests/test_nightly_jobs.py",
            "scripts/tests/test_revamp_ci_audit.py",
        },
        "docs/agent-context/**": {
            "scripts/tests/test_agent_context_layers.py",
            "backend/tests/test_curated_naming.py",
        },
        "docs/schema.md": {
            "backend/tests/test_schema_doc_gate.py",
            "scripts/tests/test_gen_schema_doc.py",
        },
        "docs/mockups/curated-edition/**": {
            "backend/tests/test_curated_critic_mapping.py",
            "backend/tests/test_curated_rundown_row.py",
            "backend/tests/test_curated_tokens.py",
        },
        "docs/art-direction.md": {"backend/tests/test_curated_critic_axes.py"},
        "docs/procedural-sections.md": {
            "backend/tests/test_curated_procedural_section_coverage.py"
        },
        "docs/composition-engine.md": {"backend/tests/test_reader_plan.py"},
        "docs/product.md": {"backend/tests/test_reader_plan.py"},
        "docs/terminology.md": {"backend/tests/test_reader_plan.py"},
        "docs/extension-seams.md": {
            "backend/tests/test_reader_plan.py",
            "scripts/tests/test_ext.py",
        },
        "docs/plugins.md": {
            "backend/tests/test_fetch_stealth_optout.py",
            "scripts/tests/test_ext.py",
            "scripts/tests/test_source_api_doc_truth.py",
        },
        "docs/auth-and-api.md": {"backend/tests/test_fetch_stealth_optout.py"},
        "docs/data-model.md": {"backend/tests/test_fetch_stealth_optout.py"},
        "docs/third-party-assets.md": {"backend/tests/test_fetch_stealth_optout.py"},
        "docs/testing-visibility.md": {
            "scripts/tests/test_revamp_ci_audit.py",
            "scripts/tests/test_check_examples.py",
        },
        "docs/api-errors.md": {"scripts/tests/test_source_api_doc_truth.py"},
        "docs/user-flows.md": {"scripts/tests/test_source_api_doc_truth.py"},
        "docs/concepts.md": {"scripts/tests/test_concepts.py"},
        "docs/composition-packs.md": {
            "scripts/tests/test_compose_ext.py",
            "scripts/tests/test_compose_ext_desk_scaffold.py",
            "scripts/tests/test_compose_ext_sections.py",
        },
        "README.md": {
            "backend/tests/test_fetch_stealth_optout.py",
            "backend/tests/test_repo_metadata.py",
        },
        "CONTRIBUTING.md": {"backend/tests/test_repo_metadata.py"},
        "harness/README.md": {"harness/tests/test_friction_instruction.py"},
    }
    for glob, required in expected.items():
        assert glob in rows, f"missing declared row {glob}"
        missing = sorted(required - rows[glob])
        assert not missing, f"{glob} omits readers {missing}"
    assert "scripts/tests/test_explain_setup_steps.py" not in rows["Makefile"]
    assert "scripts/tests/test_explain_setup_steps.py" in rows[".github/workflows/*.yml"]
    assert not impact.declared_edge_problems(impact.ROOT)


def test_a_global_scanner_row_does_not_place_a_new_blind_file(tmp_path: Path) -> None:
    edge = VISIBILITY + (
        '\n[[tool.tdt.visibility.data_edges]]\nglob = "scripts/*.py"\n'
        'tests = ["scripts/tests/test_census.py"]\n'
        'why = "global scanner row"\n'
        "places = false\n"
    )
    root = _base_repo(tmp_path)
    _write(root, "pyproject.toml", edge)
    _write(root, "scripts/unprocessed.py", "VALUE = 1\n")
    found = impact.select(root, "HEAD")
    assert found.changed == ("scripts/unprocessed.py",), found.changed
    assert found.tests == ("scripts/tests/test_census.py",), found.tests
    assert found.fallback.startswith("no importer:"), found.fallback
    assert verify_changed.route(found) == verify_changed.WHOLE_SUITE
    assert "scripts/unprocessed.py" in impact.blind_files(root)

    placed = VISIBILITY + (
        '\n[[tool.tdt.visibility.data_edges]]\nglob = "scripts/*.py"\n'
        'tests = ["scripts/tests/test_census.py"]\n'
        'why = "specific consumer row"\n'
    )
    _write(root, "pyproject.toml", placed)
    attributed = impact.select(root, "HEAD")
    assert attributed.fallback == "", attributed.fallback
    assert "scripts/unprocessed.py" not in impact.blind_files(root)


def test_a_non_boolean_places_field_is_a_reported_problem(tmp_path: Path) -> None:
    root = _base_repo(tmp_path)
    _write(
        root,
        "pyproject.toml",
        VISIBILITY
        + '\n[[tool.tdt.visibility.data_edges]]\nglob = "scripts/*.py"\n'
        + 'tests = ["scripts/tests/test_census.py"]\nwhy = "bad shape"\nplaces = "no"\n',
    )
    problems = impact.selector_closure.data_edge_problems(root)
    assert any("non-boolean places" in line for line in problems), problems


def test_the_real_tree_selects_reason_census_and_reaches_load_pool_from_sources() -> None:
    edges = impact.data_edges(impact.ROOT)
    declared = set(impact.declared_tests(("backend/app/repositories/editions.py",), edges))
    assert {
        "backend/tests/test_reason_coverage.py",
        "backend/tests/test_error_contract.py",
        "backend/tests/test_proof3_clock_contract.py",
    } <= declared
    observer = impact.declared_tests(("tools/observe",), edges)
    assert "tools/test_visibility/tests/test_observer.py" in observer
    for pinned in (
        "backend/app/ops.py",
        "backend/app/worker_refresh.py",
        "backend/app/core/edition_limits.py",
        "harness/scorecard/__main__.py",
        "scripts/fetch_models.py",
    ):
        assert not impact.selector_closure.is_declared(pinned, edges), pinned

    graph = impact.selector_closure.ModuleGraph(impact.ROOT)
    closure = graph.reverse_closure(["backend/app/repositories/editions.py"])
    assert closure.reach("backend/tests/test_load_pool_baseline_db.py") == (
        "backend/app/repositories/editions.py",
        1,
    )


def test_this_checkout_selects_the_library_guard_tests_for_a_library_change() -> None:
    """A library edit selects the unchanged guards that read the library by path/AST.

    PR #199 edited tools/test_visibility/reconcile_evidence.py; the import closure ran its
    reconcile tests, but the seam guard that scans the library for a product path sat in the same
    test root and was never selected (bn-deec3260b2). The declared row is the product owner for a
    non-import guard: it must select the seam, config and redaction-owner guards and the repo-wide
    raw-spawn pin without placing an unimported file.
    """
    changed = ("tools/test_visibility/reconcile_evidence.py",)
    edges = impact.data_edges(impact.ROOT)
    required = {
        "tools/test_visibility/tests/test_seam_paths.py",
        "tools/test_visibility/tests/test_visibility_config.py",
        "tools/test_visibility/tests/test_visibility_redaction_owner.py",
        "harness/tests/test_primitive_duplication.py",
    }
    assert required <= set(impact.declared_tests(changed, edges))
    row = next(edge for edge in edges if Path(changed[0]).full_match(edge.glob))
    assert row.places is False
    assert row.why.strip()
    matched = selector_data.matching_edges(changed[0], edges)
    assert required <= {test for edge in matched for test in edge.tests}
    assert not impact.selector_closure.is_declared("tools/test_visibility/unimported_new.py", edges)


def test_this_checkout_selects_script_tree_guards_below_the_top_level() -> None:
    """edition_reel and script tests sit under scripts but not under the top-level scripts/*.py."""
    changed = ("scripts/edition_reel/loop.py", "scripts/tests/test_skip_guard.py")
    edges = impact.data_edges(impact.ROOT)
    required = {
        "harness/tests/test_primitive_duplication.py",
        "scripts/tests/test_skip_guard.py",
    }
    for path in changed:
        assert required <= set(impact.declared_tests((path,), edges)), path
        row = next(edge for edge in edges if Path(path).full_match(edge.glob))
        assert row.places is False
        assert row.why.strip()
    assert not impact.selector_closure.is_declared("scripts/edition_reel/unimported_new.py", edges)


def test_every_pytest_root_has_a_declared_guard_edge() -> None:
    """A pytest root whose owning source tree has no declared row has no selected guard on edit."""
    edges = impact.data_edges(impact.ROOT)
    for test_root in land_suite_config.SUITE_PATHS:
        owner = test_root.removesuffix("/tests")
        probes = (
            f"{owner}/guard_probe.py",
            f"{owner}/tests/test_guard_probe.py",
        )
        matched = [
            edge.glob
            for edge in edges
            if edge.tests and any(Path(probe).full_match(edge.glob) for probe in probes)
        ]
        assert matched, f"{test_root} owning tree {owner!r} has no declared guard data edge"


def test_library_guard_row_does_not_place_an_unimported_library_file(tmp_path: Path) -> None:
    """places = false keeps the fail-closed blind fallback while still selecting the guard."""
    layout = '[tool.tdt.visibility]\npath_roots = ["tools/", ""]\nscan_roots = ["tools"]\n'
    edge = layout + (
        '\n[[tool.tdt.visibility.data_edges]]\nglob = "tools/test_visibility/**/*.py"\n'
        'tests = ["tools/test_visibility/tests/test_seam_paths.py"]\n'
        'why = "the seam guard scans the visibility library by AST"\n'
        "places = false\n"
    )
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "edges@test.invalid")
    _git(root, "config", "user.name", "Edges Test")
    _write(root, "pyproject.toml", edge)
    _write(root, "tools/test_visibility/__init__.py", "")
    _write(root, "tools/test_visibility/core.py", MODULE)
    _write(
        root,
        "tools/test_visibility/tests/test_seam_paths.py",
        "def test_guard():\n    assert True\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    _write(root, "tools/test_visibility/core.py", MODULE + "OTHER = 2\n")
    _write(root, "tools/test_visibility/new_blind.py", MODULE)
    found = impact.select(root, "HEAD")
    assert "tools/test_visibility/tests/test_seam_paths.py" in found.tests, found.tests
    assert found.fallback.startswith("no importer:"), found.fallback
    assert "tools/test_visibility/new_blind.py" in found.fallback, found.fallback
    assert verify_changed.route(found) == verify_changed.WHOLE_SUITE


def test_a_doc_rewrite_selects_and_fails_its_owner_test_before_landing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Red/green: dropping a pinned doc phrase selects its owner and fails without the suite."""
    root = _base_repo(tmp_path)
    _write(
        root,
        "pyproject.toml",
        VISIBILITY + '\n[[tool.tdt.visibility.data_edges]]\nglob = "docs/composition-engine.md"\n'
        'tests = ["scripts/tests/test_doc_owner.py"]\n'
        'why = "the owner test reads the doc phrase directly"\n',
    )
    _write(root, "docs/composition-engine.md", "schema_version is 16\n")
    _write(
        root,
        "scripts/tests/test_doc_owner.py",
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[2]\n"
        "def test_owner_phrase():\n"
        "    assert 'schema_version is 16' in (ROOT / 'docs/composition-engine.md').read_text()\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "doc owner base")
    _write(root, "docs/composition-engine.md", "schema_version is 17\n")
    found = impact.select(root, "HEAD")
    assert found.changed == (), found.changed
    assert found.data == ("docs/composition-engine.md",), found.data
    assert found.tests == ("scripts/tests/test_doc_owner.py",), found.tests
    assert found.fallback == "", found.fallback
    assert verify_changed.route(found) == verify_changed.SELECTED
    assert impact.main(["--base", "HEAD", "--root", str(root), "--doc-tests"]) == 0
    out = capsys.readouterr().out
    assert "doc-owner-tests: 1 test file(s) for 1 changed doc(s)" in out, out
    assert "  - scripts/tests/test_doc_owner.py" in out, out
    red = proc.run(
        [sys.executable, "-m", "pytest", "scripts/tests/test_doc_owner.py", "-q"],
        cwd=root,
        timeout=60,
    )
    assert red.code == 1, (red.stdout, red.stderr)
    assert "schema_version is 16" in red.stdout + red.stderr
    _write(root, "docs/composition-engine.md", "schema_version is 16\n")
    green = proc.run(
        [sys.executable, "-m", "pytest", "scripts/tests/test_doc_owner.py", "-q"],
        cwd=root,
        timeout=60,
    )
    assert green.code == 0, (green.stdout, green.stderr)
    assert "1 passed" in green.stdout + green.stderr
