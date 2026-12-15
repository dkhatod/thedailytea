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
IMPACT = "scripts/impact.py"
IMPACT_TESTS = "scripts/tests/test_impact_base.py"
VERIFY_CHANGED = "scripts/verify_changed.py"
VERIFY_CHANGED_TESTS = "scripts/tests/test_verify_changed.py"
#: The selection line `impact` shares with `verify-changed`. The mutant reads `<` where the
#: filter reads `is not None`: a boundary off by one edge drops a test at the documented cap
#: and the receipt still says the cap was printed, not that a test fell out of it.
SELECTION_LINE = "tests = tuple(path for path in candidates if closure.reach(path) is not None)"
STRICT_DEPTH = (
    "tests = tuple(\n"
    "        path\n"
    "        for path in candidates\n"
    "        if (hit := closure.reach(path)) is not None"
    " and hit[1] < selector_closure.MAX_TEST_DEPTH\n"
    "    )"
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


# --- 15 Dec: the gates that shipped while the catalogue did not know them ---
#
# Every row below was written because a lane *asked* whether the gate bit and found no
# answer: `sabotage --list` named none of `impact`, `impact-base`, `verify-changed`,
# `make card`, the selftest registry, the spawn pin or the docstring-phantom sweep, so a
# green run said "sixteen old guards bite" while tonight's gates were never asked.
ARCH_TESTS = "backend/tests/test_architecture.py"
IMPACT = "scripts/impact.py"
IMPACT_TESTS = "scripts/tests/test_impact_base.py"
VERIFY_CHANGED = "scripts/verify_changed.py"
VERIFY_CHANGED_TESTS = "scripts/tests/test_verify_changed.py"
#: The selection line `impact` shares with `verify-changed`. The mutant reads `<` where the
#: filter reads `is not None`: a boundary off by one edge drops a test at the documented cap
#: and the receipt still says the cap was printed, not that a test fell out of it.
SELECTION_LINE = "tests = tuple(path for path in candidates if closure.reach(path) is not None)"
STRICT_DEPTH = (
    "tests = tuple(\n"
    "        path\n"
    "        for path in candidates\n"
    "        if (hit := closure.reach(path)) is not None"
    " and hit[1] < selector_closure.MAX_TEST_DEPTH\n"
    "    )"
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
        target="scripts/explain_targets.py",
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
)
