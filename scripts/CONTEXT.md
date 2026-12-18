# Subsystem: scripts — one program per verb or role, the gates and views a lane types

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `scripts/law_check.py` · `scripts/check_doc_citations.py` · `scripts/check_sizes.py` · `scripts/explain.py` · `scripts/view.py` · `scripts/reachable.py` · `scripts/rederive.py` · `scripts/tests/` · `scripts/probes/` · `scripts/edition_reel/`

## Key contract/invariants
- The role vocabulary, naming and the decision rule ("new thing -> where does it go?") are owned by `docs/harness/MAP.md`; this file only names the shape a reader of the path can rely on. A gate refuses (non-zero on a red), a view prints stored data and decides nothing, a probe never refuses, a library is imported and never typed.
- Three-state exit everywhere: `0` measured and passed, `1` red/refused, `2` NOT MEASURED (never an empty green). The docstring's first line says what it does; its last says what it cannot see. A gate lives beside its refusal test at `scripts/tests/test_<name>.py`.
- `scripts/check_sizes.py` owns the line ceilings for this layer (its `SCOPES`). `scripts/reachable.py` owns reachability; a script no gate/CI/registry reaches is `manual`, `one-shot` or `orphan` in `scripts/reachable_pins.json`.
- `scripts/check_doc_citations.py` reads citations in this directory too; a deleted script named in prose is a citation, a path followed by `::symbol` must still resolve.

## Call/data flow
- Human/agent/CI types a `Makefile` target -> the recipe runs `uv run python scripts/<name>.py` (or `uv run harness/bin/harness.py`); gates run from `Makefile::verify-static` / `Makefile::verify-docs` / CI, views from `make view ARGS=<name>` rows in `scripts/view.py`.
- `scripts/rederive.py` writes the generated pins in one order (census, `EXPECTED`, reachable, report, wall stamps) and skips commit-pinned artefacts on a dirty tree.

## Tests and commands
- `uv run pytest scripts/tests -q` — the scripts' own gate tests; the register's gate is
  `scripts/tests/test_scripts_inventory.py`, and `uv run python scripts/scripts_inventory.py --check`
  runs it from a shell.
- `uv run pytest scripts/tests/test_agent_context_layers.py -q` — the context-layer gate.
- `make selftest` — the registered instrument selftest; `uv run python scripts/reachable.py --check` — reachability pin.

## Known risks or uncertainty
- Paths stay flat until `repo-scaffolding-2-renames` moves files into role subdirs; each top-level
  script's role and owner are rows of `harness/scripts.toml`, not the path.
- A script that only prints stored data belongs as a row in `scripts/view.py`, not as a new file; check before adding one.
