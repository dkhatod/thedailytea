"""The catalogue: one guard, one exact mutation, one command that must go red.

Each entry answers the only question a guard has to answer — *does this go red
when the thing it guards is broken?* — with a mutation a reviewer can read in
one line. The engine (`scripts/sabotage.py`) runs the protocol; this file is
data, so adding a guard is adding a row and not touching the runner.

Two rules keep the rows honest:

* **The mutation is the defect, not the test's deletion.** Where the guard reads
  a file (`pyproject.toml`'s import-linter contracts), the row mutates *that*
  file: deleting an assertion proves nothing about the code it watches.
* **`expect` is the guard's own reason string.** A red for any other cause is a
  coincidence, and the engine reports it as `WRONG REASON` rather than a bite.

`UNPROVABLE` names the guards this catalogue cannot mutate in place, with the
reason. That is a written gap, never a silent one (the precedent is
`scripts/mutation_manifest.json`'s `todo` entries).
"""

from __future__ import annotations

from sabotage import Entry  # pyrefly: ignore[missing-import]

#: The guard files whose *every* test must have a mutation below. A new
#: `def test_` in one of these arrives as `UNCOVERED` on the next run.
GUARD_GLOBS = (
    "backend/tests/test_architecture*.py",
    "harness/tests/test_knob_guards.py",
)

PYPROJECT = "pyproject.toml"
ARCH = "uv run pytest backend/tests/test_architecture.py"
KNOBS = "uv run pytest harness/tests/test_knob_guards.py"

#: One anchor, three linters: `verify-static-changed` runs ruff check, ruff
#: format and pyrefly over the files a lane changed, then the scoped size gate.
#: Each row below breaks one of those, on a file that is clean and small.
VERIFY_TALLY = "scripts/verify_tally.py"
ANCHOR = "from __future__ import annotations"
#: The two excludes `pyproject.toml` cannot carry (pyrefly 1.3 ignores the
#: setting there: facebook/pyrefly#1389), so `SCOPED_STATIC` passes them on the CLI.
PYREFLY_EXCLUDES = "--project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'"

#: The size gate only walks the roots in `scripts/check_sizes.py`'s SCOPES
#: (backend/app, backend/tests, frontend/src, harness/bin), so the growth
#: mutation has to land in one: a `scripts/*.py` file is not counted at all.
SIZE_TARGET = "harness/bin/tdt_test_visibility/reason_codes.py"
#: The line the pad grows above: after the imports, so the pad cannot trip
#: ruff's import sorting and the size gate is the only red these rows earn.
SIZE_ANCHOR = "VITEST_REASON_CODES = {\n"
#: 21 lines + 690 comments passes the 700-line ceiling, which is the budget a
#: file with no recorded entry in `size_budgets.json` answers to.
SIZE_PAD = "\n".join(f"# sabotage pad {index}" for index in range(690))

SELECTOR_TESTS = "harness/tests/test_visibility_selector.py"
#: The desk rule's condition line, so the two branches read as one row each.
VISIBILITY_PREFIX = '    if path.startswith("harness/bin/tdt_test_visibility/"):'
SECRECY_TESTS = "harness/tests/test_visibility_secrecy.py"
#: Split so the row reads as one line per line of the scrubber, and anchored on the rule's
#: first line rather than on `def` — an owner may add a docstring above it (it did, in
#: 3fbfa3092) and a `def`+body anchor then silently stops applying.
JWT_LINE = '    text = _JWT_RE.sub("<redacted>", text)'

#: The pointer `docs/README.md` makes (and the paragraph that teaches the rule).
#: The mutant is assembled from it rather than written out: the doc-citation
#: sweep reads `scripts/` too, so a literal broken pointer here would be a real
#: finding about this file instead of a mutation for the sweep to catch.
FORGET = "`repositories/read_state.py::forget`"

#: The pointer `docs/README.md` makes (and the paragraph that teaches the rule).
#: The mutant is assembled from it rather than written out: the doc-citation
#: sweep reads `scripts/` too, so a literal broken pointer here would be a real
#: finding about this file instead of a mutation for the sweep to catch.
FORGET = "`repositories/read_state.py::forget`"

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

ENTRIES: tuple[Entry, ...] = (
    # --- the five architecture guards (backend/tests/test_architecture.py) -----
    Entry(
        name="arch-importlinter-config",
        guard="backend/tests/test_architecture.py::test_importlinter_config_exists",
        target=PYPROJECT,
        find="tool.importlinter",
        replace="tool.importlinter_sabotaged",
        gate=f"{ARCH}::test_importlinter_config_exists -q",
        expect="no [tool.importlinter] config in pyproject.toml",
        note="import-linter exits 0 on a missing table; the guard must not. A header "
        "rename alone is not the defect: the contract tables rebuild the parent "
        "table implicitly, so the mutation moves the whole namespace.",
    ),
    Entry(
        name="arch-contracts-declared",
        guard="backend/tests/test_architecture.py::test_contracts_are_declared",
        target=PYPROJECT,
        find="[[tool.importlinter.contracts]]",
        replace="[[tool.importlinter.contracts_sabotaged]]",
        gate=f"{ARCH}::test_contracts_are_declared -q",
        expect="no architecture contracts declared",
        note="an empty contract list lints clean while enforcing nothing.",
    ),
    Entry(
        name="arch-required-contracts",
        guard="backend/tests/test_architecture.py::test_required_contracts_present",
        target=PYPROJECT,
        find='name = "Core does not import features"',
        replace='name = "Core does not import features (sabotaged)"',
        gate=f"{ARCH}::test_required_contracts_present -q",
        expect="missing architecture contracts",
        note="a renamed contract is a lost invariant, not a rename.",
    ),
    Entry(
        name="arch-source-modules",
        guard="backend/tests/test_architecture.py::test_contract_source_modules_exist",
        target=PYPROJECT,
        find='source_modules = ["app.fetch"]',
        replace='source_modules = ["app.fetch_sabotaged"]',
        gate=f"{ARCH}::test_contract_source_modules_exist -q",
        expect="names missing source modules",
        note="a contract whose source module was renamed guards nothing.",
    ),
    Entry(
        name="arch-entry-point-covered",
        guard="backend/tests/test_architecture.py::test_entry_point_contract_is_complete",
        target=PYPROJECT,
        find='source_modules = ["app.api", "app.main", "app.worker"]',
        replace='source_modules = ["app.api", "app.worker"]',
        gate=f"{ARCH}::test_entry_point_contract_is_complete -q",
        expect="entry points missing from the 'Entry points' contract",
        note="app/main.py exists; a contract that forgets it leaves the seam unguarded.",
    ),
    # --- the knob guard (harness/tests/test_knob_guards.py) -------------------
    Entry(
        name="knob-allowlist-erased",
        guard="harness/tests/test_knob_guards.py::test_no_new_ceiling_bound_oracles_without_allowlist",
        target="harness/tests/test_knob_guards.py",
        find="ALLOWLIST: dict[str, str] = {\n",
        replace="ALLOWLIST: dict[str, str] = {}\n_UNUSED_ALLOWLIST: dict[str, str] = {\n",
        gate=f"{KNOBS}::test_no_new_ceiling_bound_oracles_without_allowlist -q",
        expect="without an allowlist reason",
        note="the allowlist's reasons are the guard's teeth: erase them and the six "
        "files that legitimately name the ceiling become offenders.",
    ),
    Entry(
        name="knob-scanner-blind",
        guard="harness/tests/test_knob_guards.py::test_allowlist_is_exact_and_live",
        target="harness/tests/test_knob_guards.py",
        find='SYMBOL = re.compile(r"\\bEDITION_PAGES_MAX\\b")',
        replace='SYMBOL = re.compile(r"\\bEDITION_PAGES_MAX_NEVER\\b")',
        gate=f"{KNOBS}::test_allowlist_is_exact_and_live -q",
        expect="scanner broken",
        note="a scanner that matches nothing reports no offenders: the guard's own "
        "liveness check is the only thing between it and silence.",
    ),
    # --- the doc-citation sweep (scripts/check_doc_citations.py) --------------
    Entry(
        name="doc-citation-symbol",
        guard="scripts/check_doc_citations.py",
        target="docs/README.md",
        find=FORGET,
        replace=FORGET.replace("::forget`", "::gone`"),
        gate="uv run python scripts/check_doc_citations.py",
        expect="no such symbol",
        note="the paragraph that teaches the rule cites code; rot the symbol and the "
        "sweep must say so.",
    ),
    # --- verify-static-changed's five checks (the Makefile owns the list) ---------
    Entry(
        name="verify-static-ruff-check",
        guard="Makefile::SCOPED_STATIC::uv run ruff check",
        target=VERIFY_TALLY,
        find=ANCHOR,
        replace=f"{ANCHOR}\n\nimport zlib",
        gate=f"uv run ruff check {VERIFY_TALLY}",
        expect="F401",
        note="an unused import is the smallest lint defect ruff exists to catch.",
    ),
    Entry(
        name="verify-static-ruff-format",
        guard="Makefile::SCOPED_STATIC::uv run ruff format --check",
        target=VERIFY_TALLY,
        find=ANCHOR,
        replace=f"{ANCHOR}\n\nSPACING=1",
        gate=f"uv run ruff format --check {VERIFY_TALLY}",
        expect="would be reformatted",
        note="formatting drift, which the check refuses rather than papers over.",
    ),
    Entry(
        name="verify-static-pyrefly",
        guard="Makefile::SCOPED_STATIC::uv run pyrefly check",
        target=VERIFY_TALLY,
        find=ANCHOR,
        replace=f"{ANCHOR}\n\n\ndef _sabotage_probe() -> str:\n    return 1",
        gate=f"uv run pyrefly check {VERIFY_TALLY} {PYREFLY_EXCLUDES}",
        expect="_sabotage_probe",
        note="a wrong return annotation is the type error pyrefly is in the gate for.",
    ),
    Entry(
        name="verify-static-size-changed",
        guard="Makefile::verify-static-changed::scripts/check_sizes.py --changed",
        target=SIZE_TARGET,
        find=SIZE_ANCHOR,
        replace=SIZE_PAD + "\n" + SIZE_ANCHOR,
        gate="uv run python scripts/check_sizes.py --changed",
        expect="over budget",
        note="the lane's size answer. Green on an unchanged tree (zero changed "
        "files), red the moment one of them passes the ceiling.",
    ),
    Entry(
        name="verify-static-changed-target",
        guard="Makefile::verify-static-changed::target",
        target=SIZE_TARGET,
        find=SIZE_ANCHOR,
        replace=SIZE_PAD + "\n" + SIZE_ANCHOR,
        gate="make verify-static-changed",
        expect="over budget",
        note="the whole target end to end: it discovers the changed file, runs all "
        "five checks and stops at the red one.",
    ),
    Entry(
        name="doc-headings",
        guard="Makefile::SCOPED_STATIC::uv run python scripts/check_doc_headings.py",
        target="docs/extension-seams.md",
        find="## 2. Reserved now (all cheap)\n",
        replace="",
        gate="make verify-static-changed",
        expect="heading removed with no replacement",
        note="tonight's incident, in one line: a stale whole-file copy took two sections "
        "out of harness/README.md (46 lines) and no check noticed. Deleting one heading "
        "line from a doc that survives must be red. The gate is the whole target, because the "
        "only change here is a doc: that is the branch where the python linters exit early, and "
        "`exit 0` there once masked this red (14 Dec). The target is a 103-line doc no lane "
        "edits, unchanged against origin/main, so the mutation touches nobody's tree.",
    ),
    # --- visibility selectors (harness/bin/tdt_test_visibility/selector.py) ---
    Entry(
        name="visibility-selector-desk",
        guard=f"{SELECTOR_TESTS}::test_desk_agreement_source_and_test",
        target="harness/bin/tdt_test_visibility/selector.py",
        find=f'{VISIBILITY_PREFIX}\n        return "visibility"',
        replace=f'{VISIBILITY_PREFIX}\n        return "harness"',
        gate=f"uv run pytest {SELECTOR_TESTS}::test_desk_agreement_source_and_test -q",
        expect="'harness' == 'visibility'",
        note="a source file's desk decides which tests a change selects; one wrong "
        "desk and the selector silently stops selecting its own guards.",
    ),
    # --- secrecy scrubbing (harness/bin/tdt_test_visibility/evidence_scrub.py) -
    Entry(
        name="visibility-secrecy-token",
        guard=f"{SECRECY_TESTS}::test_token_absent_from_every_uploaded_file",
        target="harness/bin/tdt_test_visibility/evidence_scrub.py",
        find=JWT_LINE,
        replace=f"    return text  # sabotaged\n{JWT_LINE}",
        gate="uv run pytest harness/tests/test_visibility_secrecy.py"
        "::test_token_absent_from_every_uploaded_file -q",
        expect="token survived into uploaded",
        note="the uploaded run dir is the shipped artefact; a scrubber that returns "
        "its input must make the audit red, not quiet.",
    ),
    # --- 15 Dec: the gates that shipped while the catalogue did not know them -----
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

#: Guards this catalogue does not mutate, and why. Each is printed on every run: a gap the
#: reader can argue with, never a gap nobody sees. **Empty is the point** (15 Dec): the two
#: rows that stood here said a tree shape was unmutable, which was a limit of the engine, not
#: of the guard -- `Entry.create` removed it and `--strict-coverage` now refuses a stub, so a
#: future entry here is a decision to argue for rather than a place to park a guard.
UNPROVABLE: dict[str, str] = {}

#: Instruments that print a number, with the proof that the number moves when its input does
#: (`VALIDATION.md` §G3). Filled by the lane that owns those proofs; empty today, and that is
#: printed as `0 of N` on every run rather than left out, so the fourth number is a measurement
#: and not a claim of coverage.
KNOB_PROOFS: dict[str, str] = {}
