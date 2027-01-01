"""The gates-catalogue overflow rows: plugin edges, declared edges, rename map, timeout row.

Split from `sabotage_catalogue_gates.py` when that file (ceiling 700) took these rows from
lane/verify-changed-plugin-edges-1; data only: one `Entry` per guard, plus the shared path
constants the gates catalogue imports back.
"""

from __future__ import annotations

from sabotage import Entry  # pyrefly: ignore[missing-import]

IMPACT = "scripts/impact.py"
IMPACT_TESTS = "scripts/tests/test_impact_base.py"

PLUGIN_EDGE_ENTRIES: tuple[Entry, ...] = (
    # --- declared plugin load sites (lane verify-changed-plugin-edges-1, 18 Dec) ---------------
    Entry(
        name="declared-plugin-load-site-ignored",
        guard=f"{IMPACT_TESTS}::test_a_declared_plugin_load_site_selects_and_removing_the_edge_falls_back",
        target=IMPACT,
        find=(
            "        path for path in touched if path in load_site_files(root)"
            " and not is_declared(path, edges)"
        ),
        replace="        path for path in touched if path in load_site_files(root)",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_declared_plugin_load_site_selects_and_removing_the_edge_falls_back -q",
        expect="load site: plugins/desks/parlour/__init__.py is opened by path",
        note="the load-site rung ran before the declared rung, so a declared row selected nothing.",
    ),
    Entry(
        name="plugin-loader-called-a-load-site",
        guard=f"{IMPACT_TESTS}::test_the_plugin_loader_is_attributed_by_imports_not_a_load_site_fallback",
        target=IMPACT,
        find=(
            "        found.update(str(path.relative_to(root)) for path in root.glob(site.glob)"
            " if path.is_file())"
        ),
        replace=(
            "        found.update(str(path.relative_to(root)) for path in root.glob(site.glob)"
            " if path.is_file())\n        found.add(site.loader)"
        ),
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_the_plugin_loader_is_attributed_by_imports_not_a_load_site_fallback -q",
        expect="load site: backend/app/plugins/host.py",
        note="the loader is imported; naming it a load site threw away its 81-test import closure.",
    ),
    Entry(
        name="plugin-edge-pin-row-missing",
        guard="scripts/tests/test_blind_inventory.py"
        "::test_the_plugin_load_sites_and_vulture_whitelist_are_declared_edges",
        target="pyproject.toml",
        find='"backend/tests/test_plugin_youtube.py",',
        replace='"backend/tests/test_plugin_spotify.py",',
        gate="uv run pytest scripts/tests/test_blind_inventory.py"
        "::test_the_plugin_load_sites_and_vulture_whitelist_are_declared_edges -q",
        expect="youtube",
        note="a row that loses its owning test is red: the pin is the declared map's guard.",
    ),
    Entry(
        name="declared-submodule-tests-dropped",
        guard=f"{IMPACT_TESTS}::test_a_declared_plugin_submodule_selects_its_owning_tests",
        target=IMPACT,
        find="    tests = tuple(sorted(reached | seeded | set(runnable) | set(declared)))",
        replace="    tests = tuple(sorted(reached | seeded | set(runnable)))"
        "  # sabotaged: declared tests dropped",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_declared_plugin_submodule_selects_its_owning_tests -q",
        expect="scripts/tests/test_mod.py",
        note="dropping the declared rung returns the empty selection that ran the whole suite.",
    ),
    Entry(
        name="impact-data-edge-rung",
        guard=f"{IMPACT_TESTS}::test_a_declared_data_file_change_selects_the_test_that_opens_it",
        target="tools/test_visibility/selector_closure.py",
        find="        for row in rows\n",
        replace="        for row in ()  # sabotaged: rows ignored\n",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_declared_data_file_change_selects_the_test_that_opens_it -q",
        expect="evidence/projection/census.json",
        note="the row is a TOML array of tables; reading it as one table answers no edges, and a"
        " census change falls back to 'nothing was measured' -- the defect this rung retires.",
    ),
    Entry(
        name="impact-data-edge-not-a-wildcard",
        guard=f"{IMPACT_TESTS}"
        "::test_a_data_file_with_no_declared_edge_selects_nothing_and_is_not_a_pass",
        target=IMPACT,
        find="    return tuple(path for path in files if any(_matches(path, edge) "
        "for edge in edges))\n",
        replace="    return tuple(files)  # sabotaged: every changed file is a data edge\n",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_data_file_with_no_declared_edge_selects_nothing_and_is_not_a_pass -q",
        expect="data/unclaimed.json",
        note="a wrong match is worse than no match: selecting a test for an undeclared data file"
        " makes a scoped green say nothing about the file that moved.",
    ),
    Entry(
        name="checkout-declares-vulture-edge",
        guard=f"{IMPACT_TESTS}::test_this_checkout_declares_the_vulture_whitelist_data_edge",
        target="pyproject.toml",
        find='glob = "backend/vulture_whitelist.py"\n',
        replace='glob = "backend/vulture_whitelist.example.py"  # sabotaged: row drifts\n',
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_this_checkout_declares_the_vulture_whitelist_data_edge -q",
        expect="no [tool.tdt.visibility] data edge claims",
        note="a dropped or drifted row does not error -- it returns the branch to a selection"
        " of zero for a declared data file, so this checkout's own row is pinned by a test.",
    ),
)

OVERFLOW_ENTRIES: tuple[Entry, ...] = (
    # why: one mutation row per new rename guard in test_impact_base.py · ci-owner-tests-timeout-1
    Entry(
        name="impact-rename-ignored",
        guard=f"{IMPACT_TESTS}::test_a_pure_rename_is_mapped_old_to_new_and_not_a_deletion",
        target="scripts/impact_deletion.py",
        find="            found.append((parts[1], parts[2]))",
        replace="            continue  # sabotaged: rename ignored",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_pure_rename_is_mapped_old_to_new_and_not_a_deletion -q",
        expect="scripts/mod2.py",
        note="git reports a move as R, not D: drop the map and the old path's importers are never "
        "searched.",
    ),
    Entry(
        name="impact-rename-rule-dropped",
        guard=f"{IMPACT_TESTS}::test_a_pure_rename_selects_the_new_path_and_falls_back_to_no_one",
        target=IMPACT,
        find='    clauses = [f"rename ({len(renamed)} moved path(s))"] if renamed else []',
        replace="    clauses = []  # sabotaged: the move is not named on the rule",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_pure_rename_selects_the_new_path_and_falls_back_to_no_one -q",
        expect="rename (1 moved path(s))",
        note="the verdict line names every rung; drop the rename clause and the receipt hides why "
        "the move was attributed.",
    ),
    Entry(
        name="impact-rename-stale-importer-ignored",
        guard=f"{IMPACT_TESTS}::test_a_renamed_module_still_selects_a_test_that_names_its_old_path",
        target="scripts/impact_deletion.py",
        find="    moved = {hit for old, _new in renamed for hit in graph.importers_naming(old)}",
        replace="    moved = set()  # sabotaged: stale old-path importers ignored",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_renamed_module_still_selects_a_test_that_names_its_old_path -q",
        expect="scripts/tests/test_mod.py",
        note="a test still importing the old path is broken by the move; keep only the new path's "
        "closure and it is missed.",
    ),
    Entry(
        name="impact-rename-true-deletion-masked",
        guard=f"{IMPACT_TESTS}::test_a_rename_does_not_mask_a_true_deletion_with_no_namer",
        target=IMPACT,
        find="    if deletion:\n        return obligations.apply(\n"
        '            replace(selection, fallback=deletion), evaluation, "pytest", merge=False\n'
        "        )",
        replace="    if False:  # sabotaged: the deletion fallback is dropped\n"
        "        return obligations.apply(\n"
        '            replace(selection, fallback=deletion), evaluation, "pytest", merge=False\n'
        "        )",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_rename_does_not_mask_a_true_deletion_with_no_namer -q",
        expect='found.fallback.startswith("deletion:")',
        note="a true removal with no namer is unattributable even beside a rename; drop its "
        "fallback and the gate runs a short selection.",
    ),
    Entry(
        name="impact-rename-importer-answers-for-deletion",
        guard=f"{IMPACT_TESTS}::test_a_rename_importer_does_not_answer_for_a_true_deletion",
        target=IMPACT,
        find='    deletion = ""\n'
        "    if removed and not naming and not base_naming:\n"
        "        deletion = impact_deletion.deletion_sentence(removed, MAX_LIST)\n"
        "    naming = impact_deletion.with_moved_naming(naming, graph, renamed)",
        replace="    naming = impact_deletion.with_moved_naming(naming, graph, renamed)  "
        "# sabotaged: moved namers answer first\n"
        '    deletion = ""\n'
        "    if removed and not naming and not base_naming:\n"
        "        deletion = impact_deletion.deletion_sentence(removed, MAX_LIST)",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_rename_importer_does_not_answer_for_a_true_deletion -q",
        expect='found.fallback.startswith("deletion:")',
        note="a stale namer of the moved path is not a namer of a truly deleted module: merge "
        "the moved namers into the condition and the deletion fallback is suppressed.",
    ),
    Entry(
        name="verify-changed-owner-tests-timeout",
        guard=(
            "scripts/tests/test_verify_changed.py"
            "::test_the_owner_tests_cap_carries_a_timeout_budget_into_make_tests"
        ),
        target="scripts/selection_bounds.py",
        find='        argv.append(f"TIMEOUT={timeout}")',
        replace='        argv.append("TIMEOUT=600")  # sabotaged: the manual default under the cap',
        gate=(
            "uv run pytest scripts/tests/test_verify_changed.py"
            "::test_the_owner_tests_cap_carries_a_timeout_budget_into_make_tests -q"
        ),
        expect="TIMEOUT=600",
        note="the owner-tests cap must reach the selected make tests as TIMEOUT=<budget>, not the "
        "600 s manual default; sabotage sends 600 and the budget assertion reds.",
    ),
)
