"""The gates of 15 Dec: the rows this catalogue could not have written yesterday.

`make impact`, `make impact-base`, `make verify-changed`, `make card`, the selftest registry, the
spawn pin and the docstring-phantom sweep all shipped without a mutation, so `sabotage --list`
named none of them and a green run said "sixteen guards bite" while tonight's gates were never
asked. These are their rows, and the two `UNPROVABLE` stubs they replaced (a guard whose subject
is a tree shape -- `Entry.create` writes the defect instead of describing the limit).

Split from `scripts/sabotage_catalogue.py` because that file reached its size budget: data about
*tonight's* gates is one responsibility, and the rows that predate them are another.
"""

from __future__ import annotations

from sabotage import Entry  # pyrefly: ignore[missing-import]
from sabotage_catalogue_edges import (  # pyrefly: ignore[missing-import]
    IMPACT,
    IMPACT_TESTS,
    PLUGIN_EDGE_ENTRIES,
)
from sabotage_catalogue_perf import PERF_ENTRIES  # pyrefly: ignore[missing-import]

#: The guard files whose *every* test must have a mutation here. A new `def test_` in one of
#: these arrives as `UNCOVERED` on the next run. Lives beside the 16 Dec blind-inventory rows
#: because the catalogue file is at its size budget and the discovery list and its rows are one
#: subject; `scripts/sabotage_catalogue.py` re-exports it for the engine.
GUARD_GLOBS = (
    "backend/tests/test_architecture*.py",
    "harness/tests/test_parameter_guards.py",
    "scripts/tests/test_blind_inventory.py",
)

#: The one anchor the lint/size rows in `sabotage_catalogue.py` use too: the import that follows
#: every module docstring in this tree. Spelled here rather than imported, so neither module has
#: to be half-loaded for the other to import (the catalogue imports these rows at its bottom).
ANCHOR = "from __future__ import annotations"

# --- 15 Dec: the gates that shipped while the catalogue did not know them ---
#
# Every row below was written because a lane *asked* whether the gate bit and found no
# answer: `sabotage --list` named none of `impact`, `impact-base`, `verify-changed`,
# `make card`, the selftest registry, the spawn pin or the docstring-phantom sweep, so a
# green run said "sixteen old guards bite" while tonight's gates were never asked.
ARCH_TESTS = "backend/tests/test_architecture.py"
VERIFY_CHANGED = "scripts/verify_changed.py"
VERIFY_CHANGED_TESTS = "scripts/tests/test_verify_changed.py"
#: `impact`'s selection line. A lane refactored it from a tuple comprehension to
#: `reached = {...}` and this anchor stopped matching -- so the row printed `INEFFECTIVE` on a
#: forty-second run nobody was watching, and the boundary had no test. The mutant reads `<` where
#: the filter reads `is not None`: a boundary off by one edge drops a test at the documented cap
#: and the receipt still says the cap was printed, not that a test fell out of it.
#: `make tip-audit` asks this substring question in 0.2 s, which is what keeps it true.
SELECTION_LINE = "reached = {path for path in candidates if closure.reach(path) is not None}"
STRICT_DEPTH = (
    "reached = {\n"
    "        path\n"
    "        for path in candidates\n"
    "        if (hit := closure.reach(path)) is not None"
    "\n        and hit[1] < selector_closure.MAX_TEST_DEPTH\n"
    "    }"
)
#: The helper rung's directory set: test-file directories minus the scan roots themselves.
#: impact-recall `scripts/seam_impact.py:64`: without the subtraction a top-level test under
#: `scripts/` turned the scan root into a test directory, so an unimported CLI there covered all
#: 148 tests under it instead of taking the fallback.
SCAN_ROOT_EXCLUSION = (
    "    return {Path(path).parent.as_posix() for path in tests} - set(scan_roots)"
)
#: The docstring line that lied for weeks: `scripts/impact.py` promised a target no recipe
#: defined, and the page-shaped scan missed it because a docstring writes a command bare.
IMPACT_PROMISE = "# or: make impact FILE=<path>"
SPAWN_PIN_TESTS = "harness/tests/test_primitive_duplication.py"
SPAWN_PIN_TARGET = "scripts/verify_tally.py"
#: A raw spawn, in the smallest shape the counter sees: an `import subprocess` and one call.
#: `verify_tally.py` is pinned at one site already, so this *grows* a pinned file (the other
#: half of the pin, `added`, is a new file and cannot be a textual mutation).
SPAWN_PROBE = (
    '\n\nimport subprocess\n\n\ndef _sabotage_probe() -> None:\n    subprocess.run(["true"])\n'
)
SELFTEST_TESTS = "harness/tests/test_selftest.py"
MANIFEST = "harness/selftest.toml"
#: One `[[instrument]]` row, deleted whole while `make vocabulary` stays in the Makefile, so the
#: registry's unrouted direction has a script with no row to name. Written out because
#: `Entry.find` is a literal: the row is data in a file this catalogue does not parse.
VOCAB_ROW = (
    '[[instrument]]\nname = "vocabulary"\nentry = "scripts/vocab.py"\n'
    'command = "make vocabulary"\ntimeout = 20\n'
    'invoker = "`make verify-static`, first: a tooling page may not name a `make` target the tree '
    "does not have. It runs before the type check because a pyrefly red would otherwise hide the "
    'doc verdict"\n'
    'valid = { args = [], expect = "text" }\n'
    'invalid = { args = ["--root", "/nonexistent"], expect = "refuses" }\n\n'
)


GATE_ENTRIES: tuple[Entry, ...] = (
    *PERF_ENTRIES,
    # --- the gates tonight's catalogue did not know -----------------------------
    Entry(
        name="arch-guard-header-rename",
        guard=f"{ARCH_TESTS}::test_the_guard_fails_when_only_the_header_is_renamed",
        target=ARCH_TESTS,
        find='    assert config.get("root_packages"), (',
        replace="    assert config, (  # sabotaged: a truthy table is not a root_packages",
        gate=f"uv run pytest {ARCH_TESTS}::test_the_guard_fails_when_only_the_header_is_renamed -q",
        expect="DID NOT RAISE",
        note="a meta-guard watches a guard, so the defect it must catch is a weakened guard, "
        "not a deleted assertion: `assert config` still refuses a missing table and no longer "
        "refuses the truthy table a renamed header leaves behind -- exactly the sentence its "
        "docstring promises to catch.",
    ),
    Entry(
        name="arch-layers-stray-package",
        guard=f"{ARCH_TESTS}::test_layers_match_plan",
        target="backend/app/sabotage_probe/__init__.py",
        create="# a package no layer plan names: the shape this guard refuses\n",
        gate=f"uv run pytest {ARCH_TESTS}::test_layers_match_plan -q",
        expect="layer drift:",
        note="the guard reads a tree shape, so the honest mutation is a file that shape does "
        "not allow. This row is why the engine grew `create`: the stub it replaces said the "
        "sandbox 'does not create directories on purpose', which named the tool's limit as the "
        "guard's.",
    ),
    Entry(
        name="arch-features-stray-module",
        guard=f"{ARCH_TESTS}::test_features_layer_is_empty_in_mvp",
        target="backend/app/features/sabotage_probe.py",
        create="# features is the post-MVP seam: reserved, and empty in the MVP\n",
        gate=f"uv run pytest {ARCH_TESTS}::test_features_layer_is_empty_in_mvp -q",
        expect="features is reserved for post-MVP work",
        note="one module in the reserved seam is the whole defect: MVP code arriving there is "
        "how the layer boundary erodes, and a deletion fixture cannot show it.",
    ),
    Entry(
        name="doc-freshness-gone",
        guard="Makefile::SCOPED_STATIC::uv run python scripts/check_doc_freshness.py",
        target="docs/extension-seams.md",
        find="governs: backend/app/core/retention.py",
        replace="governs: backend/app/core/retention_sabotaged.py",
        gate="uv run python scripts/check_doc_freshness.py",
        expect="a governed path is gone from this tree",
        note="a page keeps every section and every working link while naming code the tree no "
        "longer has: the front matter is the only claim this sweep can hold, and a governed path "
        "that is gone must be fatal rather than a 'look here' the reader scrolls past. An old "
        "`verified:` date alone is NOT enough -- it prints STALE and exits 0, because the window "
        "is measured from when the code moved (measured 15 Dec while writing this row).",
    ),
    Entry(
        name="docstring-phantom-target",
        guard="Makefile::SCOPED_STATIC::uv run python scripts/vocab.py",
        target=IMPACT,
        find=IMPACT_PROMISE,
        replace="# or: make nowhither FILE=<path>",
        gate="uv run python scripts/vocab.py",
        expect="make nowhither",
        note="`scripts/impact.py` promised `make impact` in its docstring for weeks before any "
        "recipe ran it, and the page-shaped scan never saw it because a docstring writes a "
        "command bare. The same lie, one name over, must be red by file and line.",
    ),
    Entry(
        name="verify-static-citation-sweep",
        guard="Makefile::SCOPED_STATIC::uv run python scripts/check_doc_citations.py",
        target="Makefile",
        find=" && uv run python scripts/check_doc_citations.py",
        replace="",
        gate="uv run pytest scripts/tests/test_static_changed.py -q",
        expect="the lane gate does not run the doc-citation sweep",
        note="review extraction-probes-1-pass2 followup 2: the sweep rode verify-docs and the "
        "suite but not the lane's SCOPED_STATIC, so verify-static-changed stayed green for 51 "
        "files while check_doc_citations exited 1 on a root page's citation. Drop the command "
        "from the line and the owning test must be the red, not the next review.",
    ),
    Entry(
        name="impact-depth-boundary",
        guard=f"{IMPACT_TESTS}::test_the_documented_depth_is_the_boundary_and_one_edge_past_it_is_cap_hit",
        target=IMPACT,
        find=SELECTION_LINE,
        replace=STRICT_DEPTH,
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_the_documented_depth_is_the_boundary_and_one_edge_past_it_is_cap_hit -q",
        expect="test_deep",
        note="the selection is bounded at MAX_TEST_DEPTH edges and the boundary had no test: a "
        "filter reading `<` instead of the shared bound drops a test at exactly the documented "
        "depth, and the receipt still says the cap was printed. `cap_hit` covers the other side.",
    ),
    Entry(
        name="impact-scan-root-not-test-directory",
        guard=f"{IMPACT_TESTS}::test_a_module_directly_under_a_scan_root_is_not_a_helper_for_top_level_tests",
        target=IMPACT,
        find=SCAN_ROOT_EXCLUSION,
        replace="    return {Path(path).parent.as_posix() for path in tests}"
        "  # sabotaged: scan root is a test directory",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_module_directly_under_a_scan_root_is_not_a_helper_for_top_level_tests -q",
        expect="no importer:",
        note="a top-level test under a scan root does not make the root a test directory: drop "
        "the subtraction and an unimported CLI under `scripts/` is a helper covering every test "
        "there, so the fallback never fires.",
    ),
    Entry(
        name="impact-helper-inside-test-dir",
        guard=f"{IMPACT_TESTS}::test_a_helper_under_a_test_directory_still_covers_the_tests_there",
        target=IMPACT,
        find=SCAN_ROOT_EXCLUSION,
        replace="    return {  # sabotaged: a scan root's subtree is no test directory\n"
        "        parent\n"
        "        for parent in {Path(path).parent.as_posix() for path in tests}\n"
        '        if not any(parent == r or parent.startswith(r + "/") for r in scan_roots)\n'
        "    }",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_helper_under_a_test_directory_still_covers_the_tests_there -q",
        expect="no importer:",
        note="over-tightening the same line: excluding every directory under a scan root "
        "drops the helper rung for `scripts/tests/` too, and a helper inside a test directory "
        "falls back instead of covering the tests beside it.",
    ),
    Entry(
        name="verify-changed-fallback",
        guard=f"{VERIFY_CHANGED_TESTS}::test_an_unattributable_change_runs_the_whole_suite_and_says_why",
        target=VERIFY_CHANGED,
        find="if found.fallback or not found.tests:",
        replace="if not found.tests and not found.fallback:  # sabotaged: scopes, not refuses",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_an_unattributable_change_runs_the_whole_suite_and_says_why -q",
        expect="verify-fast",
        note="the fallback is the honesty of the scoped gate: a change the import graph cannot "
        "attribute must hand the suite back. Drop the reason from that branch and it runs a "
        "short selection instead -- the exact defect the target was written to refuse.",
    ),
    Entry(
        name="card-currency",
        guard="scripts/toolbelt_card.py::--check",
        target="scripts/explain_provenance_rows.py",
        find='call="FILE=scripts/explain_targets.py",',
        replace='call="FILE=scripts/impact.py",',
        gate="make card ARGS=--check",
        expect="has drifted from scripts/explain_targets.py",
        note="the card is generated from the table, and `--check` is the only thing that says the "
        "committed block is still that render: change one row's command and the page a lane "
        "copies must be refused, not served stale.",
    ),
    Entry(
        name="spawn-pin-outside-scripts",
        guard=f"{SPAWN_PIN_TESTS}::test_no_directory_outside_scripts_gained_a_raw_runner",
        target="harness/bin/tdt_test_visibility/reason_codes.py",
        find=ANCHOR,
        replace=ANCHOR + SPAWN_PROBE,
        gate="uv run pytest "
        f"{SPAWN_PIN_TESTS}::test_no_directory_outside_scripts_gained_a_raw_runner -q",
        expect="more spawn(s) under harness/",
        note="the pin is one number per top directory, so the first spawn in a tool reds even "
        "though no entry names the file. It is also the counter that read 117 where the tree "
        "had 115 (CompletedProcess counted as a spawn), so the number is what the guard watches. "
        "The `scripts/` half of this pin is the same instrument and is NOT in this catalogue: "
        "`test_no_file_under_scripts_gained_a_raw_runner` is red on this base (15 Dec, "
        "scripts/tests/test_tool_inventory.py carries a raw spawn and no GRANDFATHERED row), so "
        "its row would be BASELINE RED and say nothing about the mutation.",
    ),
    Entry(
        name="selftest-registry-row",
        guard=f"{SELFTEST_TESTS}::test_a_make_recipe_and_the_manifest_reach_the_same_scripts",
        target=MANIFEST,
        find=VOCAB_ROW,
        replace="",
        gate=f"uv run pytest {SELFTEST_TESTS}"
        "::test_a_make_recipe_and_the_manifest_reach_the_same_scripts -q",
        expect="no selftest.toml row",
        note="a recipe that runs a script with no row is the blocker this branch shipped three "
        "times: the script stays on the tree and the registry stops knowing it, and only the "
        "two-direction check names the file to add.",
    ),
    # --- `verify-changed`'s base and plan: the twelve guards past the pin ----------------
    #
    # `scripts/tests/test_verify_changed.py` grew twelve guards past `UNPROVED_IN_FILE`'s pin of
    # 8, and the wall's rule is that a lane which adds a guard writes its mutation in the same
    # lane -- a pin names debt, it is never widened. These rows pay it down; the pin comes down
    # with them, not with the count going quiet.
    Entry(
        name="verify-changed-base-resolver",
        guard=f"{VERIFY_CHANGED_TESTS}::test_the_base_is_resolved_by_the_one_module_that_owns_it",
        target=VERIFY_CHANGED,
        find="        default=None,",
        replace='        default="origin/main",  # sabotaged: the guessed default, back',
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_the_base_is_resolved_by_the_one_module_that_owns_it -q",
        expect="a guessed upstream default is a second opinion",
        note="the guard reads the source for the default this target used to carry: `origin/main` "
        "on a stacked branch is the guessed base `static_changed` refuses, so a composed gate "
        "graded other lanes' work. Put the guessed default back and the guard must be red.",
    ),
    Entry(
        name="verify-changed-empty-base-refused",
        guard=f"{VERIFY_CHANGED_TESTS}::test_an_empty_base_is_not_given_and_the_resolver_answers",
        target=VERIFY_CHANGED,
        find="    chosen = verdict_base.resolve(args.base)\n",
        replace="    chosen = verdict_base.resolve(args.base)\n"
        '    if not args.base:  # sabotaged: the bare target\'s "" read as a base to refuse\n'
        '        print("verify-changed: exit 2 — NOT MEASURED: the base is empty")\n'
        "        return 2\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_an_empty_base_is_not_given_and_the_resolver_answers -q",
        expect="assert 2 == 0",
        note='the target\'s recipe spells `--base "$(BASE)"` and nothing else, so an empty argv '
        "value is the bare target, not a caller asking for no base: the resolver answers and a "
        "near base measures. Refuse it and `make verify-changed` becomes the guessed-base trap "
        "`static_changed` already stopped being.",
    ),
    Entry(
        name="verify-changed-second-closure",
        guard=f"{VERIFY_CHANGED_TESTS}::test_the_gate_is_the_selection_impact_prints",
        target=VERIFY_CHANGED,
        find="    found = select(ROOT, base)\n",
        replace="    found = select(ROOT, base)\n"
        "    from scripts.impact import graph as _graph  # sabotaged: a second selection path\n"
        "    _second = _graph.reverse_closure(tuple(found.tests))  # sabotaged: second closure\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_the_gate_is_the_selection_impact_prints -q",
        expect="a second closure here is the second selection path",
        note="one selection path: the command `impact-base` prints is the one the target runs. A "
        "closure computed here would pass every behavioural test above and disagree with "
        "`make impact-base` the day one of them moved, which is why the guard reads the source.",
    ),
    Entry(
        name="verify-changed-doc-only-silent",
        guard=f"{VERIFY_CHANGED_TESTS}::test_a_doc_only_change_runs_no_suite_and_says_so",
        target=VERIFY_CHANGED,
        find='"verify-changed: no python changed against the base — the suite is not run, and the"',
        replace='"verify-changed: nothing to run here — the"',
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_doc_only_change_runs_no_suite_and_says_so -q",
        expect="verify-changed: nothing to run here",
        note="a doc-only branch runs no suite and says so: running nothing is only honest when it "
        "is visible. Rot the sentence and the same green carries no answer a reader can check.",
    ),
    Entry(
        name="verify-changed-plan-not-the-run",
        guard=f"{VERIFY_CHANGED_TESTS}::test_the_plan_names_exactly_the_files_the_run_ran",
        target=VERIFY_CHANGED,
        find="    code, tests_seconds = _run(\n"
        "        [_tests_target(found), found.files_arg()],\n"
        "        run,\n"
        "        env=_child_env(run_file),\n    )",
        replace="    code, tests_seconds = _run(  # sabotaged: the run is handed another argv\n"
        '        [_tests_target(found), found.files_arg().replace(" ", ",")],\n'
        "        run,\n"
        "        env=_child_env(run_file),\n    )",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_the_plan_names_exactly_the_files_the_run_ran -q",
        expect="tests FILES=scripts/tests/test_impact.py,harness/tests/test_scenarios.py",
        note="the plan and the run are one `Selection`: the child gets the argv the plan names. "
        "Hand it a different one and the receipt still reads the planned files while the run got "
        "another list -- the lie with a friendly face this guard exists to refuse.",
    ),
    Entry(
        name="verify-changed-plan-pipe-line",
        guard=f"{VERIFY_CHANGED_TESTS}::test_plan_only_prints_the_plan_and_spends_no_child",
        target=VERIFY_CHANGED,
        find="    stages = [found]\n",
        replace='    print(f"  verify-changed: base {found.base}")  # sabotaged: not alone\n'
        "    stages = [found]\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_plan_only_prints_the_plan_and_spends_no_child -q",
        expect="verify-changed: base origin/main",
        note="`--plan` is for piping: the plan alone, exit 0, no stage paid for. One receipt- "
        "shaped line in that block and every pipe reads a header it did not ask for.",
    ),
    Entry(
        name="verify-changed-empty-plan-exit",
        guard=f"{VERIFY_CHANGED_TESTS}"
        "::test_plan_with_nothing_attributable_says_so_and_exits_non_zero",
        target=VERIFY_CHANGED,
        find="    return 0 if any(kind == SELECTED for kind in kinds) else 1",
        replace="    return 0  # sabotaged: an empty plan that exits 0 reads as a pass",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_plan_with_nothing_attributable_says_so_and_exits_non_zero -q",
        expect="an empty plan that exits 0 reads as a pass",
        note='never an empty success: a pipe must tell "nothing to run" from "nothing wrong". '
        "Exit 0 on a plan that names no test and the two answer alike.",
    ),
    Entry(
        name="verify-changed-plan-budget",
        guard=f"{VERIFY_CHANGED_TESTS}"
        "::test_a_selection_over_the_block_budget_still_names_every_file",
        target=VERIFY_CHANGED,
        find='        lines = [f"plan: {scope} — one command, the one this gate runs:", '
        'f"  {found.command()}"]',
        replace="        lines = [  # sabotaged: the command shortened to fit the ten lines\n"
        '            f"plan: {scope} — one command, the one this gate runs:",\n'
        '            "  make tests FILES=" + " ".join(found.tests[:PLAN_FILES]),\n'
        "        ]",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_selection_over_the_block_budget_still_names_every_file -q",
        expect="Extra items in the right set",
        note="the cap is on lines, not on the set: over the block's budget the plan prints the one "
        "command that names every file. Shorten that command to the first `PLAN_FILES` and the "
        "plan fits its ten lines while hiding four files the run executed.",
    ),
    Entry(
        name="verify-changed-subject-verb",
        guard=f"{VERIFY_CHANGED_TESTS}::test_an_unclear_subject_names_the_index_verb",
        target=VERIFY_CHANGED,
        find="    if len(areas) > 1:\n",
        replace="    if len(areas) > 0:  # sabotaged: one area is a subject too\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_an_unclear_subject_names_the_index_verb -q",
        expect="'make owns TERM=' not in",
        note="a change spread over areas has no subject in this view and the index verb is named; "
        "a change in one area has one, and naming the verb there sends the reader to "
        "`make owns TERM=` for nothing.",
    ),
    Entry(
        name="verify-changed-plan-before-refusal",
        guard=f"{VERIFY_CHANGED_TESTS}::test_plan_mode_keeps_the_refusal_before_any_plan",
        target=VERIFY_CHANGED,
        find="    if refusal := base_refusal.stale_guess(chosen):\n",
        replace="    if refusal := base_refusal.stale_guess(chosen):\n"
        "        print(plan_lines(select(ROOT, chosen.ref))[0])  # sabotaged: a refused base\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_plan_mode_keeps_the_refusal_before_any_plan -q",
        expect="a refused base has no plan to print",
        note="the same refusal in both modes: a plan scoped against a guessed base is the trap one "
        "layer up. Print the plan before refusing and the reader keeps a file list for a base the "
        "target then refuses.",
    ),
    Entry(
        name="verify-changed-plan-on-static-red",
        guard=f"{VERIFY_CHANGED_TESTS}::test_no_plan_is_printed_where_no_selection_ran",
        target=VERIFY_CHANGED,
        find="        return static_code\n",
        replace="        print(plan_lines(select(ROOT, base))[0])  # sabotaged: plan on red\n"
        "        return static_code\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_no_plan_is_printed_where_no_selection_ran -q",
        expect="static red ran files the plan did not name",
        note="the counterexample to the set equality: a static red, a doc-only branch and the "
        "whole-suite fallback all run files the plan never named. Print a plan on the red static "
        "stage and the promise outlives the run it described.",
    ),
    Entry(
        name="verify-changed-fallback-tests",
        guard=f"{VERIFY_CHANGED_TESTS}::test_a_fallback_with_tests_left_intact_names_no_file",
        target=VERIFY_CHANGED,
        find="    kind = route(found)\n",
        replace="    kind = SELECTED if found.tests else route(found)  # sabotaged: tests alone\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_fallback_with_tests_left_intact_names_no_file -q",
        expect="scripts/tests/test_mod.py — make tests FILES=scripts/tests/test_mod.py",
        note="`impact.select` leaves `tests` intact on three rungs that refuse the change, and the "
        "gate reads `fallback` first. A plan that reads `tests` alone names a file from a run that "
        "executed none of it -- the lie this lane was written to refuse, one branch over.",
    ),
    Entry(
        name="frontend-selected-target",
        guard=f"{VERIFY_CHANGED_TESTS}::test_a_frontend_selection_runs_tests_fe_and_prints_its_plan",
        target=VERIFY_CHANGED,
        find='    return "tests-fe" if found.runner == "frontend" else "tests"\n',
        replace='    return "tests"  # sabotaged: frontend selection runs the python target\n',
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_frontend_selection_runs_tests_fe_and_prints_its_plan -q",
        expect="tests FILES=frontend/src/routes/home/covers.e2e.ts",
        note="a frontend Selection carries runner=frontend: run it through `make tests` and the "
        "python target cannot execute vitest/playwright files, while the plan still names them.",
    ),
    Entry(
        name="frontend-fallback-floor",
        guard=f"{VERIFY_CHANGED_TESTS}"
        "::test_a_frontend_fallback_runs_the_frontend_floor_not_an_empty_pass",
        target=VERIFY_CHANGED,
        find='    return "tests-fe" if found.runner == "frontend" else "verify-fast"\n',
        replace='    return "verify-fast"  # sabotaged: frontend fallback runs the python suite\n',
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_frontend_fallback_runs_the_frontend_floor_not_an_empty_pass -q",
        expect="tests-fe",
        note="an unattributable frontend change hands back the frontend floor (vitest suite + "
        "`@smoke` playwright), never the python suite and never an empty pass.",
    ),
    Entry(
        name="frontend-plan-printed",
        guard=f"{VERIFY_CHANGED_TESTS}::test_plan_prints_the_frontend_selection_beside_the_python_one",
        target=VERIFY_CHANGED,
        find="    if frontend is not None and route(frontend) != DOC_ONLY:\n",
        replace="    if False:  # sabotaged: the frontend plan is dropped\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_plan_prints_the_frontend_selection_beside_the_python_one -q",
        expect="1 == 0",
        note="`--plan` prints the frontend selection beside the python one: a plan that omits "
        "the frontend files the gate will run is a plan that disagrees with the run.",
    ),
    # --- blind inventory (scripts/tests/test_blind_inventory.py, 16 Dec) ------------------
    Entry(
        name="blind-inventory-unpinned-file",
        guard="scripts/tests/test_blind_inventory.py"
        "::test_no_new_blind_python_file_arrives_unpinned",
        target="evidence/projection/zz_probe.py",
        create="VALUE = 1\n",
        gate="uv run pytest scripts/tests/test_blind_inventory.py"
        "::test_no_new_blind_python_file_arrives_unpinned -q",
        expect="is blind",
        note="a new blind file is the gap this inventory exists to refuse; the mutation writes "
        "the file on the real tree for the length of the gate.",
    ),
    Entry(
        name="blind-inventory-deleted-data-file",
        guard="scripts/tests/test_blind_inventory.py"
        "::test_a_deleted_declared_data_file_selects_the_test_that_opens_it",
        target=IMPACT,
        find='"--diff-filter=ACMRD", base) + _git(',
        replace='"--diff-filter=ACMR", base) + _git(',
        gate="uv run pytest scripts/tests/test_blind_inventory.py"
        "::test_a_deleted_declared_data_file_selects_the_test_that_opens_it -q",
        expect="evidence/projection/census.json",
        note="a deleted declared data file must select the tests that open it; dropping D from "
        "the data-edge diff made the deletion invisible and the gate read DOC_ONLY.",
    ),
    Entry(
        name="blind-inventory-malformed-edge-row",
        guard="scripts/tests/test_blind_inventory.py"
        "::test_the_checkout_declares_valid_edges_and_the_census_writer_edge",
        target="harness/harness.toml",
        find=(
            'glob = "evidence/projection/census.json"\n'
            "tests = [\n"
            '  "scripts/tests/test_projection_census.py",\n'
            '  "scripts/tests/test_view.py",\n'
            "]\n"
        ),
        replace=(
            'glob = "evidence/projection/census.json"\n'
            'tests = "scripts/tests/test_projection_census.py"\n'
        ),
        gate="uv run pytest scripts/tests/test_blind_inventory.py"
        "::test_the_checkout_declares_valid_edges_and_the_census_writer_edge -q",
        expect="list of tests",
        note="a malformed row vanished from data_edges silently; the validator beside it names "
        "the shape defect so declared_edge_problems cannot pass over it.",
    ),
    Entry(
        name="blind-inventory-pin-ratchet",
        guard="scripts/tests/test_blind_inventory.py::test_the_pinned_inventory_may_only_shrink",
        target="scripts/blind_pins.json",
        find='"pinned": 13,',
        replace='"pinned": 14,',
        gate="uv run pytest scripts/tests/test_blind_inventory.py"
        "::test_the_pinned_inventory_may_only_shrink -q",
        expect="reviewed ceiling",
        note="the pin is a ceiling a new blind path may not raise on its own; the mutant bumps "
        "the count without the owner-visible decision.",
    ),
    # --- 17 Dec: the deletion rung's base-tree namers (lane impact-deletion-selects) ------------
    #
    # `scripts/tests/test_impact_base.py` grew eight guards for the base-tree namers a deletion
    # now seeds from; the wall's rule is that a lane adding a guard writes its mutation in the
    # same lane, so each row below is the subject of one of those guards.
    Entry(
        name="impact-deletion-base-namer-ignored",
        guard=f"{IMPACT_TESTS}::test_a_deletion_whose_importer_dropped_the_import_selects_the_surviving_test",
        target=IMPACT,
        find="    if removed and not naming and not base_naming:",
        replace="    if removed and not naming:  # sabotaged: base-tree namers ignored",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deletion_whose_importer_dropped_the_import_selects_the_surviving_test -q",
        expect="is gone and no import statement names it",
        note="a deletion whose importer dropped the import still has a surviving base-tree namer; "
        "fall back when only the head tree's statements are read and the whole suite runs again.",
    ),
    Entry(
        name="impact-deletion-unattributable-falls-through",
        guard=f"{IMPACT_TESTS}::test_a_deleted_module_nobody_named_at_base_still_falls_back",
        target=IMPACT,
        find="    if removed and not naming and not base_naming:",
        replace="    if removed and not naming and not base_naming and False:"
        "  # sabotaged: no fallback",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deleted_module_nobody_named_at_base_still_falls_back -q",
        expect='found.fallback.startswith("deletion:")',
        note="a module nobody named at base or head is unattributable: suppress the fallback and "
        "an empty selection reads as a pass instead of the whole suite.",
    ),
    Entry(
        name="impact-deletion-deleted-test-counts",
        guard=f"{IMPACT_TESTS}::test_a_deleted_module_whose_only_importer_was_deleted_with_it_falls_back",
        target="scripts/impact_deletion.py",
        find="        candidates = sorted((set(touched) | set(head_naming)) & files)",
        replace="        candidates = sorted(set(touched) | set(head_naming) | set(removed))",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deleted_module_whose_only_importer_was_deleted_with_it_falls_back -q",
        expect='found.fallback.startswith("deletion:")',
        note="a test deleted in the same commit cannot be selected; drop the surviving-files "
        "filter and its ghost is counted as a namer, suppressing the fallback.",
    ),
    Entry(
        name="impact-deletion-seeds-every-test",
        guard=f"{IMPACT_TESTS}::test_a_deletion_does_not_widen_to_an_unrelated_surviving_test",
        target=IMPACT,
        find="    seeded = {path for path in (*naming, *base_naming) if path in universe}",
        replace="    seeded = set(universe)  # sabotaged: every test seeded",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deletion_does_not_widen_to_an_unrelated_surviving_test -q",
        expect="scripts/tests/test_other.py",
        note="the base-tree namers are the files that named the removed path, never the suite: "
        "seed every candidate and an unrelated surviving test is selected.",
    ),
    Entry(
        name="impact-deletion-declared-data-deleted-ignored",
        guard=f"{IMPACT_TESTS}::test_a_deleted_declared_data_file_still_selects_its_declared_test",
        target=IMPACT,
        find='    listed = _git(root, "diff", "--name-only", "--diff-filter=ACMRD", base) + _git(',
        replace='    listed = _git(root, "diff", "--name-only", "--diff-filter=ACMR", base)'
        " + _git(",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deleted_declared_data_file_still_selects_its_declared_test -q",
        expect="evidence/projection/census.json",
        note="the data-edge deletion path (`--diff-filter=ACMRD`): drop the D and a deleted "
        "declared data file is invisible to the declared rung.",
    ),
    Entry(
        name="impact-deletion-helper-namer-dropped",
        guard=f"{IMPACT_TESTS}::test_a_deletion_reaches_the_tests_through_a_surviving_helper",
        target=IMPACT,
        find="    base_naming = impact_deletion.base_importers("
        "root, base, removed, graph, naming, touched)",
        replace="    base_naming = tuple("
        "p for p in impact_deletion.base_importers(root, base, removed, graph, naming, touched)"
        " if selector._is_test_file(p))  # sabotaged: only test namers count",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_deletion_reaches_the_tests_through_a_surviving_helper -q",
        expect="is gone and no import statement names it",
        note="a surviving non-test helper that dropped the import still named the removed module "
        "at base, and the closure through it reaches every test; keep only test namers and it "
        "falls back.",
    ),
    Entry(
        name="impact-deletion-touched-answers-for-rename",
        guard=f"{IMPACT_TESTS}::test_a_renamed_test_file_is_unknowable_and_falls_back",
        target=IMPACT,
        find="    if removed and not naming and not base_naming:",
        replace="    if removed and not naming and not base_naming and not touched:"
        "  # sabotaged: a touched path answers",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_renamed_test_file_is_unknowable_and_falls_back -q",
        expect='found.fallback.startswith("deletion:")',
        note="a rename is not inferred: the base path is gone at HEAD, so a touched test renamed "
        "in the same commit is not a namer and must stay on the fallback.",
    ),
    Entry(
        name="impact-deletion-any-removal-falls-back",
        guard=f"{IMPACT_TESTS}::test_a_renamed_test_that_still_names_the_deleted_path_is_selected",
        target=IMPACT,
        find="    if removed and not naming and not base_naming:",
        replace="    if removed:  # sabotaged: old behaviour, every removal falls back",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_renamed_test_that_still_names_the_deleted_path_is_selected -q",
        expect="is gone and no import statement names it",
        note="the old sentence: any deletion fell back whatever surviving statements named the "
        "path. A renamed test that still imports the deleted module belongs to the selection.",
    ),
    # --- the declared data edge: census.json -> test_projection_census.py (16 Dec) -------------
    #
    # A data file a test opens by path has no import edge, so the selector could not see a
    # census re-derive and left the guard outside `verify-changed` (two reviews recorded the red).
    # The row lives in `harness/harness.toml` `[[visibility.data_edges]]`; these four mutations are
    # the fourth guard file's price: four new tests, one mutation each, so the wall stays at its
    # pin and the edge cannot rot back to an empty selection.
    Entry(
        name="impact-data-edge-rung",
        guard=f"{IMPACT_TESTS}::test_a_declared_data_file_change_selects_the_test_that_opens_it",
        target="harness/bin/tdt_test_visibility/selector_closure.py",
        find="    for row in rows if isinstance(rows, list) else []:\n",
        replace="    for row in rows if isinstance(rows, dict) else []:" + "  # rows as a table\n",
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
        find="    return tuple(path for path in files if any(Path(path).full_match(edge.glob) "
        "for edge in edges))\n",
        replace="    return tuple(files)  # sabotaged: every changed file is a data edge\n",
        gate=f"uv run pytest {IMPACT_TESTS}"
        "::test_a_data_file_with_no_declared_edge_selects_nothing_and_is_not_a_pass -q",
        expect="data/unclaimed.json",
        note="a wrong match is worse than no match: selecting a test for an undeclared data file"
        " makes a scoped green say nothing about the file that moved.",
    ),
    Entry(
        name="checkout-declares-census-edge",
        guard=f"{IMPACT_TESTS}::test_this_checkout_declares_the_census_data_edge",
        target="harness/harness.toml",
        find='glob = "evidence/projection/census.json"\n',
        replace='glob = "evidence/projection/census.example.json"  # sabotaged: row drifts\n',
        gate=f"uv run pytest {IMPACT_TESTS}::test_this_checkout_declares_the_census_data_edge -q",
        expect="no [visibility] data edge claims",
        note="a dropped or drifted row does not error -- it returns the branch to a selection"
        " of zero for a census change, so this checkout's own row is pinned by a test.",
    ),
    Entry(
        name="verify-changed-data-not-doc-only",
        guard=f"{VERIFY_CHANGED_TESTS}"
        "::test_a_declared_data_change_runs_its_test_and_is_not_doc_only",
        target=VERIFY_CHANGED,
        find="    if not found.fallback and not found.changed and not found.removed and "
        "not found.data:\n",
        replace="    if not found.fallback and not found.changed and not found.removed:  "
        "# sabotaged: a data change is doc-only\n",
        gate=f"uv run pytest {VERIFY_CHANGED_TESTS}"
        "::test_a_declared_data_change_runs_its_test_and_is_not_doc_only -q",
        expect="no python changed against the base",
        note="a census-only branch arrives with `changed == ()` and a test in `tests`: reading"
        " `changed` alone prints 'no python changed -- the suite is not run' and exits 0 over"
        " the guard the data move reds.",
    ),
    *PLUGIN_EDGE_ENTRIES,
)
