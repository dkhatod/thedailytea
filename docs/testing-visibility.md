---
governs: tools/test_visibility/ tools/observe scripts/verdict.py scripts/verdict_base.py scripts/verify_shard.py scripts/run_drills.py
verified: 2026-12-31
---

# Test visibility Lake

Query the recorded test lake before rerunning a suite. The DuckDB lake lives at `.cache/tdt-visibility/visibility.duckdb` (runs under `.cache/tdt-visibility/runs`); `VISIBILITY_HOME` overrides both. Reports read the lake and never run tests.

For change-check commands, see [tooling](tooling.md): `make prepush` is the local pre-push route. To judge whether a test earns its place, see [test value](test-value.md).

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

## PR test-visibility comment

`tools/observe pr-comment --post` upserts one marked comment (`<!-- tdt-visibility:start -->` … `<!-- tdt-visibility:end -->`) in place. It does not repeat the green/red check verdict or a pass/fail/skip counts table, because PR checks already show status. One **Scope** line states the latest run (test count, files, stage) and its selection from `selection_runs`: a row joined to that run is the run selection, while a same-head row from another run is labeled `PR selection:` so a shard run never borrows a PR-wide full-suite label. Selection text names impact-selected test files or tests, full suite when selection fell back or used the safety valve, changed path count, or `selection not recorded for this run`. It also carries 12-character base/head SHA labels (commit links carry the full SHA when `GITHUB_REPOSITORY` is set), an uncommitted-snapshot caveat, and a workflow-run link when the CI environment supplies it. Obligations, dropped and not-run counts are absent from `selection_runs`, so the comment makes no claim about them. It pairs like stages only: a first run or a run with no earlier same-stage run says there is no baseline to compare, and a cross-stage run is never used as a baseline.

Only actionable sections appear: **Failures** lists failed/fail/error nodeids with their reason code, excludes expected failures and unexpected passes (`xfail`/`xfailed`/`xpass`/`xpassed`), and marks `(new)` signatures absent from the previous same-stage run only. A baseline failure is reported under **Fixed** as `now passing` only when the latest run has a passing result for it; baseline failures absent from the latest run or present only as skipped/xfail appear separately as baseline failures without a passing result. **Slow regressions in this run** shows at most three rows from the owned `regressions` report scoped to tests in the latest run, and is absent when no row matches. **Environment changes** shows only Python, Pillow and platform differences against the previous same-stage run where both runs recorded a value, never `None → …` noise or runner `cwd`/`hostname` extras. A clean run ends with `No notable changes.` and stays short. The comment never embeds raw report markdown headings, lake source footers or internal row caps; the writer preserves both markers when it truncates. The full-body contract tests live in `tools/test_visibility/tests/test_visibility_agentloop.py`. The touched-seams section was removed: its receipt was an unimplemented stub and harness seam vocabulary is not a public PR fact.

## Configuration

| Owner | What it controls |
|---|---|
| `pyproject.toml` `[tool.tdt.visibility]` | `path_roots`, `scan_roots`, and `data_edges` (supports `places = false` for global scanners and `replaces` for deleted-path mapping; doc-owner rows make a docs or markdown edit select the tests that pin its phrases and tokens) |
| `pyproject.toml` `[tool.tdt.obligations]` | Changed-path obligations read through `make verify-changed BASE=<ref>` (optional `checks` reported, optional `enforced` run before tests) |
| `pyproject.toml` `[tool.tdt.seam_checks]` | Executable seam checks for touched boundaries |
| `harness/harness.toml` | Other harness settings (capacity profiles, doc triggers, domain paths) |

Key behavior:

- **Internal modules:** `tools/test_visibility/{obligations,selection,install_plan,ci_plan,merge_shards,shard_support,reconcile*}.py`, `scripts/impact.py`, and `scripts/impact_frontend.py` sit behind `verify_changed` and the lake — not separate user entry points.
- **Shadow reconciliation:** `make verify-changed ARGS='--scope edit|domain|prepush|candidate|audit' [--explain <claim>] [--json] [--plan]'` runs no child, writes no lake row or pin, and reports dispositions (`pass`, `fail`, `not applicable`, `deferred`, `unknown`+HOLD). Partial edit scopes always print `EDIT ONLY — candidate not evaluated`.
- **Doc owner selection:** a markdown or `docs/**` edit selects the owner doc-truth tests declared in `[[tool.tdt.visibility.data_edges]]` plus the `docs-static` obligations and cross-cutting vocabulary/boundary guards, so `verify-changed`, CI selected shards and the pre-review capsule run the tests that pin a page instead of the whole suite.
- **Fail-closed config:** Missing or malformed TOML raises `ConfigError` and exits `2`.
- **Telemetry switch:** `TDT_LOCAL_TELEMETRY` (legacy `TDT_TELEMETRY` accepted) controls local telemetry shared with the frontend web span switch; `TDT_TEST_VISIBILITY` remains a tooling obligation.
- **CI shard merging:** In `verify.yml`, the blocking `backend` aggregate checks job results alone. The non-blocking `telemetry` job (`if: always()`) downloads shard reports, writes `merged-pytest.xml` + `merge-manifest.json` (synthesizing `NOT RUN` rows for missing/cancelled shards), uploads merged visibility, posts the PR comment, and records one selector shadow row.

## Limits

- **Absence is not a zero:** Missing or unreadable signals print their reason and exit `2`, never green. A fresh clone has no receipts until it runs something.
- **Redaction:** Scrubbing runs at capture and ingest; artifacts carry no raw failure text.
- **Shadow-only features:** The affected-test selector and error budgets are shadow-only — nothing is skipped because of them.
- **Impact import closure (`tools/test_visibility/selector_symbols.py`):** resolves a re-exported name (`from facade import name`) to the module that defines it with the raw import distance through the chain, while every re-export facade traversed (immediate or intermediate) stays a load edge; package-init ancestor edges reach only the package init's direct imports, so a facade's unrelated import tree no longer selects every test that imports the facade (chain witnesses in `tools/test_visibility/tests/test_visibility_symbol_edges.py`).
- **Fixture/hook closure (`tools/test_visibility/fixture_closure.py`):** Preview-only (`observe affected --fixture-closure-preview`, default off). Autouse fixtures, unknown hooks, dynamic requests, and parse failures fail closed to the directory fanout.
- **Deletion rung:** Falls back only for a deleted non-test module that no survivor names and no `replaces` row maps.
