"""The plugin-edge gates' sabotage rows: declared load sites and the vulture edge.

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
        target="harness/harness.toml",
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
)
