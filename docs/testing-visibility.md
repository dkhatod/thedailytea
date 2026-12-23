---
governs: tools/test_visibility/ tools/observe scripts/verdict.py scripts/verdict_base.py scripts/verify_shard.py scripts/run_drills.py
verified: 2026-12-23
---

# Test visibility Lake

Query the recorded test lake before rerunning a suite. The lake lives under the shared checkout's `.cache/tdt-visibility/` (runs in `.cache/tdt-visibility/runs`, lake `visibility.duckdb`); `VISIBILITY_HOME` moves the runs root and sibling lake. Reports read the DuckDB lake and never run a test. Commands for checking a change live in [tooling](tooling.md); judge whether a test earns its place with [test value](test-value.md).

## Query tasks

Start with the four front-door commands in [tooling](tooling.md): `make verify-changed BASE=<ref>` is the changed-diff gate (its report and `ARGS=--plan` print selected/skipped obligations), `make land-check` is the pre-push/CI floor using the same selection, `make verdict BASE=<ref>` is the lake merge question, and `make verify-full` is the soak. The commands below are operator internals behind that lake, not additional user choices:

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

`pyproject.toml` `[tool.tdt.visibility]` owns `path_roots`, `scan_roots` and `data_edges`; `[tool.tdt.obligations]` is internal data for changed-path obligations, read through the one front door `make verify-changed BASE=<ref>` (its report and `--plan` print selected/skipped obligations with matched paths and reasons; `make land-check` is the pre-push floor, `make verdict` the lake merge question, `make verify-full` the soak). `tools/test_visibility/obligations.py`, `tools/test_visibility/selection.py`, `scripts/impact.py`, `scripts/impact_frontend.py`, `scripts/verify_shard.py` and `scripts/static_changed.py` are internal implementation behind the front door and the visibility lake, not separate entry points; optional `checks` rows name existing owner commands and are not re-run. `[tool.tdt.seam_checks]` owns the seam commands. Other harness settings remain in `harness/harness.toml`. Missing or malformed config refuses exit 2: the product reader raises `tools/test_visibility/config.py::ConfigError`, and the harness seam loader raises `harness/bin/seam_config.py::ConfigError` for an absent file, absent table or invalid TOML. `TDT_LOCAL_TELEMETRY` (legacy `TDT_TELEMETRY` accepted) is the canonical local telemetry switch shared with the frontend web span switch; `TDT_TEST_VISIBILITY` remains a documented tooling obligation.

## Limits

Absence is not a zero: an absent or unreadable signal prints its reason and exits 2, never green. A fresh clone has no receipts until it has run something. Scrub happens at capture and ingest; artifacts carry no raw failure text. The affected-test selector and error budgets are shadow-only; nothing is skipped because of them. Known gaps are printed by the owning report rather than asserted here.
