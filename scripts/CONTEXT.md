# Subsystem: scripts — one program per verb or role, the gates and views a lane types

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `scripts/law_check.py` · `scripts/check_sizes.py` · `scripts/view.py` · `scripts/rederive.py` · `scripts/tests/`

## Key contract/invariants
- The role vocabulary and naming rule are owned by `docs/harness/MAP.md`: a gate refuses, a view prints stored data, a probe never refuses, a library is imported.
- Three-state exit everywhere: `0` measured and passed, `1` red/refused, `2` NOT MEASURED. A gate lives beside its test at `scripts/tests/test_<name>.py`.
- `scripts/check_sizes.py` owns line ceilings (its `SCOPES`); `scripts/reachable.py` owns reachability (`scripts/reachable_pins.json`).
- `scripts/check_doc_citations.py` reads citations here too; a deleted script named in prose is a citation.

## Call/data flow
- A `Makefile` target runs `uv run python scripts/<name>.py` or `uv run harness/bin/harness.py`; gates run from `Makefile::verify-static`/`Makefile::verify-docs`, views from `make view ARGS=<name>` rows in `scripts/view.py`.
- `scripts/rederive.py` orders generated pins and skips commit-pinned ones on a dirty tree.

## Tests and commands
- `uv run pytest scripts/tests -q` — the scripts' own gate tests; the register's gate is
  `scripts/tests/test_scripts_inventory.py`, and `uv run python scripts/scripts_inventory.py --check`
  runs it from a shell.
- `uv run pytest scripts/tests/test_agent_context_layers.py -q`
- `make selftest`; `uv run python scripts/reachable.py --check` — reachability pin.

## Known risks or uncertainty
- Paths stay flat until `repo-scaffolding-2-renames` moves files into role subdirs; each top-level
  script's role and owner are rows of `harness/scripts.toml`, not the path.
- A script that only prints stored data belongs as a row in `scripts/view.py`, not a new file.
