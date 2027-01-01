# Subsystem: scripts — one program per verb/role

Last verified against: df74f412a (2026-12-24)
Relevant code: `scripts/check_sizes.py` · `scripts/view.py` · `scripts/rederive.py` · `scripts/tests/`

## Key contract/invariants
- Role vocabulary and naming rule live in `harness/scripts.toml`: a gate refuses, a view prints stored data, a probe never refuses, a library is imported.
- Three-state exit: `0` measured and passed, `1` red/refused, `2` NOT MEASURED. A gate lives beside its test at `scripts/tests/test_<name>.py`.
- `scripts/check_sizes.py` owns line ceilings (`SCOPES`); `scripts/size_pins.py` writes recorded budgets and pins (a justified raise within the ceiling is `--write --why "<reason>"` (a fresh reason per raise), recorded in `scripts/size_debt_reasons.json`); `scripts/reachable.py` owns `scripts/reachable_pins.json`.
- `scripts/check_doc_citations.py` reads citations here too; a deleted script named in prose is a citation.

## Call/data flow
- A `Makefile` target runs `uv run python scripts/<name>.py` or `uv run harness/bin/harness.py`; gates run from `Makefile::verify-static`/`verify-docs`, views from `make view ARGS=<name>` rows in `scripts/view.py`.
- `scripts/rederive.py` orders generated pins and skips commit-pinned ones on a dirty tree.

## Tests and commands
- `uv run pytest scripts/tests -q`; register gate `uv run python scripts/scripts_inventory.py --check`.
- `make selftest`; `uv run python scripts/reachable.py --check`.

## Known risks or uncertainty
- Paths stay flat until `repo-scaffolding-2-renames`; roles and owners are rows of `harness/scripts.toml`, not the path.
- A script that only prints stored data is a `scripts/view.py` row, not a file.
