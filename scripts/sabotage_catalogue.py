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
        gate="uv run python scripts/check_sizes.py --changed --base HEAD",
        expect="over budget",
        note="the lane's size answer, with `--base HEAD` named: a clean tree and no lane claim "
        "make the bare form refuse to measure (exit 2, no claim), which is honest and useless as "
        "a gate -- green in a claimed checkout, BASELINE RED in a detached worktree (15 Dec).",
    ),
    Entry(
        name="verify-static-changed-target",
        guard="Makefile::verify-static-changed::target",
        target=SIZE_TARGET,
        find=SIZE_ANCHOR,
        replace=SIZE_PAD + "\n" + SIZE_ANCHOR,
        gate="make verify-static-changed BASE=HEAD",
        expect="over budget",
        note="the whole target end to end: it discovers the changed file, runs all "
        "five checks and stops at the red one. `BASE=HEAD` because the uncommitted mutant is the "
        "input: with no base named, a checkout holding no claim makes the target refuse (exit 2, "
        "1 082 commits behind HEAD on 15 Dec) and the row read BASELINE RED on a refusal instead "
        "of BITE on a mutant. The caller's base is the one this target accepts (`CALLER_BASE_ARG`), "
        "and `HEAD` selects exactly the edit this row just made.",
    ),
    Entry(
        name="doc-headings",
        guard="Makefile::SCOPED_STATIC::uv run python scripts/check_doc_headings.py",
        target="docs/extension-seams.md",
        find="## 2. Reserved now (all cheap)\n",
        replace="",
        gate="make verify-static-changed BASE=HEAD",
        expect="heading removed with no replacement",
        note="tonight's incident, in one line: a stale whole-file copy took two sections "
        "out of harness/README.md (46 lines) and no check noticed. Deleting one heading "
        "line from a doc that survives must be red. The gate is the whole target, because the "
        "only change here is a doc: that is the branch where the python linters exit early, and "
        "`exit 0` there once masked this red (14 Dec). The target is a 103-line doc no lane "
        "edits, unchanged against origin/main, so the mutation touches nobody's tree. "
        "`BASE=HEAD` for the reason the row above gives: a checkout with no claim makes the bare "
        "form refuse, so the row would read BASELINE RED on a refusal, not BITE on the mutant.",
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
)

from sabotage_catalogue_gates import GATE_ENTRIES  # noqa: E402  # a path import

ENTRIES: tuple[Entry, ...] = (*ENTRIES, *GATE_ENTRIES)

#: Guards this catalogue does not mutate, with the reason. Each prints on every run, and
#: `--strict-coverage` refuses one: a stub is a decision to argue for, not a place to park.
UNPROVABLE: dict[str, str] = {}

#: Instruments that print a number, with the proof that the number moves when its input does
#: (`VALIDATION.md` §G3). Filled by the lane that owns those proofs; printed as `0 of N` today.
KNOB_PROOFS: dict[str, str] = {}
