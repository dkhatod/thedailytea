---
governs: tools/test_visibility/ tools/observe scripts/verdict.py scripts/verdict_base.py scripts/verify_shard.py scripts/run_drills.py
verified: 2026-12-31
---

# Test visibility Lake

Query the recorded test lake before rerunning a suite. The DuckDB lake lives at `.cache/tdt-visibility/visibility.duckdb` (runs under `.cache/tdt-visibility/runs`); `VISIBILITY_HOME` overrides both. Reports read the lake and never run tests.

For change-check commands, see [tooling](tooling.md). To judge whether a test earns its place, see [test value](test-value.md).

## Query tasks

```sh
OBS="uv run python tools/observe"
make test-visible                  # observed verify-fast lane
make visibility-ingest             # = $OBS ingest
make visibility-report REPORT=slow # = $OBS report slow
```

- `$OBS run <stage> -- <command>` records a run (manifest, summary, events, logs), updates `CURRENT` and `last/<stage>.json`, and auto-ingests fail-soft.
- `$OBS report --list` prints live report descriptions and budgets. `reports`, `sql`, `affected`, `digest`, and `brief` are read-only lake queries.
- `make verdict BASE=<sha>` checks the lake for the merge question: every touched module has an executed owner test at this SHA and no new red. Missing lake data is `UNKNOWN`, never a pass.
- Killed runs record cause and cost and resume via marker + `--restore`.
- Failure triage: `make verify-static-delta BASE=<sha>` ([tooling](tooling.md)). Flaky/order-dependent tests: `make flake-test` and quarantine with an expiry.
- `make drills` and env-gated tests follow their CLI `--list`.

## Configuration

| Owner | What it controls |
|---|---|
| `pyproject.toml` `[tool.tdt.visibility]` | `path_roots`, `scan_roots`, and `data_edges` (supports `places = false` for global scanners and `replaces` for deleted-path mapping) |
| `pyproject.toml` `[tool.tdt.obligations]` | Changed-path obligations read through `make verify-changed BASE=<ref>` (optional `checks` reported, optional `enforced` run before tests) |
| `pyproject.toml` `[tool.tdt.seam_checks]` | Executable seam checks for touched boundaries |
| `harness/harness.toml` | Other harness settings (capacity profiles, doc triggers, domain paths) |

Key behavior:

- **Internal modules:** `tools/test_visibility/{obligations,selection,install_plan,ci_plan,merge_shards,shard_support,reconcile*}.py`, `scripts/impact.py`, and `scripts/impact_frontend.py` sit behind `verify_changed` and the lake — not separate user entry points.
- **Shadow reconciliation:** `make verify-changed ARGS='--scope edit|domain|prepush|candidate|audit' [--explain <claim>] [--json] [--plan]'` runs no child, writes no lake row or pin, and reports dispositions (`pass`, `fail`, `not applicable`, `deferred`, `unknown`+HOLD). Partial edit scopes always print `EDIT ONLY — candidate not evaluated`.
- **Fail-closed config:** Missing or malformed TOML raises `ConfigError` and exits `2`.
- **Telemetry switch:** `TDT_LOCAL_TELEMETRY` (legacy `TDT_TELEMETRY` accepted) controls local telemetry shared with the frontend web span switch; `TDT_TEST_VISIBILITY` remains a tooling obligation.
- **CI shard merging:** In `verify.yml`, the blocking `backend` aggregate checks job results alone. The non-blocking `telemetry` job (`if: always()`) downloads shard reports, writes `merged-pytest.xml` + `merge-manifest.json` (synthesizing `NOT RUN` rows for missing/cancelled shards), uploads merged visibility, posts the PR comment, and records one selector shadow row.

## Limits

- **Absence is not a zero:** Missing or unreadable signals print their reason and exit `2`, never green. A fresh clone has no receipts until it runs something.
- **Redaction:** Scrubbing runs at capture and ingest; artifacts carry no raw failure text.
- **Shadow-only features:** The affected-test selector and error budgets are shadow-only — nothing is skipped because of them.
- **Fixture/hook closure (`tools/test_visibility/fixture_closure.py`):** Preview-only (`observe affected --fixture-closure-preview`, default off). Autouse fixtures, unknown hooks, dynamic requests, and parse failures fail closed to the directory fanout.
- **Deletion rung:** Falls back only for a deleted non-test module that no survivor names and no `replaces` row maps.
