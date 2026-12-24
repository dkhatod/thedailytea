---
governs: tools/test_visibility/ tools/observe scripts/verdict.py scripts/verdict_base.py scripts/verify_shard.py scripts/run_drills.py
verified: 2026-12-24
---

# Test visibility Lake

Query the recorded test lake before rerunning a suite. The lake lives under the shared checkout's `.cache/tdt-visibility/` (runs in `.cache/tdt-visibility/runs`, lake `visibility.duckdb`); `VISIBILITY_HOME` moves the runs root and sibling lake. Reports read the DuckDB lake and never run a test. Commands for checking a change live in [tooling](tooling.md); judge whether a test earns its place with [test value](test-value.md).

## Query tasks

```sh
OBS="uv run python tools/observe"
make test-visible                                  # observed verify-fast lane
make visibility-ingest                             # = $OBS ingest
make visibility-report REPORT=slow                 # = $OBS report slow
```

- `$OBS run <stage> -- <command>` records a run (manifest, summary, events, logs), publishes `CURRENT` and `last/<stage>.json`, then auto-ingests fail-soft. Reports, `sql`, `affected`, `digest` and `brief` read the lake; none runs a test. `$OBS report --list` prints live descriptions and budgets.
- `make verdict BASE=<sha>` answers the merge question from the lake: every touched module has an executed owner test at this sha and no new red. No run in the lake is `UNKNOWN`, never a pass.
- A killed run is resumable: the marker and `--restore` continue it rather than starting a second full run; a killed run records cause and cost.
- Failure triage asks "is this red mine?" with `make verify-static-delta BASE=<sha>` (tooling). Slow/flaky/order-dependent tests: `make flake-test` names varying nodes; quarantine with an expiry ([tooling](tooling.md)).
- `make drills` and env-gated tests follow the CLI's own `--list`; the lake stores schema, reports, refusal codes and retention owners under `tools/test_visibility/`. Values are owned by the live report output, not copied here.

## Configuration

`pyproject.toml` `[tool.tdt.visibility]` owns `path_roots`, `scan_roots` and `data_edges`; a `data_edges` row may set `places = false` for a broad global-scanner row, which still selects its declared census/guard tests but does not place an unimported changed file in the blind inventory (default `true`). Declared rows feed both `scripts/impact.py` and the shadow selector's data-edge channel (`data_edge_files`, `data_edge_nodeids`, `data_edge_discovered`). `[tool.tdt.obligations]` is internal data for changed-path obligations, read through the one front door `make verify-changed BASE=<ref>` (its report and `--plan` print selected/skipped obligations with matched paths, reasons and check commands; `make prepush` is the pre-push route, `make verdict` the lake merge question, `make verify-full` the soak). `tools/test_visibility/obligations.py`, `selection.py`, `reconcile.py` (with `reconcile_evidence.py`, `reconcile_reduce.py`, `reconcile_render.py`, `reconcile_cli.py`), `scripts/impact.py` and `scripts/impact_frontend.py` are internal implementation behind `verify_changed` and the visibility lake, not separate entry points. Optional `checks` rows name existing owner commands that are reported and not re-run (the `derived-checks` row defers the clean-tree `make walls-refresh`); optional `enforced` rows name cheap read-only owner checks that `verify_changed` runs after the static stage and before selected tests, running every selected check and stopping before selected tests when any is red; the `derived-checks` row applies to every changed path and enforces `size_pins --check`, `concepts --check --worktree`, `scripts_inventory --check`, `tip_stamps --signal` and `tip_audit --require-tip`.

Read-only shadow reconciliation rides the same front door: `make verify-changed ARGS='--scope edit|domain|prepush|candidate|audit' [--explain <claim>] [--json] [--plan]`. Scoped modes run no child, rewrite no pin and write no lake row; terminal, JSON and PR markdown render one fact set. The plan uses the base+candidate change union (deletes, both rename sides, untracked local files), resolves named `checks` only to reviewed owner calls in `tools/test_visibility/reconcile.py` (never a command string from a manifest or PR), and binds base, tree, policy and witness identity. Manifest `checks` are reported owner calls, not executed or required as observed witnesses; a reviewed check observed with a failing/skipped outcome still fails or holds, a claim whose only requirements are reported checks defers to those calls, and an unreviewed check identifier holds `unknown`+`unreviewed_check`. Required cases declared by base function name match their parametrized observed nodeids (`case[param]`), failing on any failed parameter and holding on any skipped/xfail parameter. Dispositions are `pass`, `fail` (hard), `not applicable` (proven non-match), `deferred` (named wider scope or reported owner calls) and `unknown`+HOLD for missing/skipped/unexpected xfail/stale/unparseable/timeout/cancelled/conflicting/no required case. A partial edit scope always prints `EDIT ONLY — candidate not evaluated`; a missing required case holds while a real non-match does not; owner, spec, security, frozen contracts and final main have no computed approval. `required_cases` binds exact test nodeids per obligation, with `severity` and `approval` declared data. No `--scope` preserves the strict gate above, and `make verdict` remains a read-only lake consumer. `[tool.tdt.seam_checks]` owns the seam commands. Other harness settings remain in `harness/harness.toml`. Missing or malformed config refuses exit 2: the product reader raises `tools/test_visibility/config.py::ConfigError`, and the harness seam loader raises `harness/bin/seam_config.py::ConfigError` for an absent file, absent table or invalid TOML. `TDT_LOCAL_TELEMETRY` (legacy `TDT_TELEMETRY` accepted) is the canonical local telemetry switch shared with the frontend web span switch; `TDT_TEST_VISIBILITY` remains a documented tooling obligation.

## Limits

Absence is not a zero: an absent or unreadable signal prints its reason and exits 2, never green. A fresh clone has no receipts until it has run something. Scrub happens at capture and ingest; artifacts carry no raw failure text. The affected-test selector and error budgets are shadow-only; nothing is skipped because of them. Known gaps are printed by the owning report rather than asserted here.
