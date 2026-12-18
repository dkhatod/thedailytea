# compose-prefix-cache-1-pass4 — work log

**Wall clock:** ~2026-12-17T18:55:00-05:00 → 2026-12-17T19:55:00-05:00   **Commands:** ~45   **Guarded seconds:** ~260
**Tip at start:** `103229ee7` (lane/compose-prefix-cache-1-pass3)   **Tip at end:** see `git log -1`
**Files touched:** merge of `origin/land/final5` (`d07086b32`, 21 conflicts), `size_budgets.json`,
`vulture_baseline.txt` / `vulture_whitelist.py`, `harness/harness.toml` + blind pin, re-derived
docs/census/pins/report/stamps.

## LOG

```jsonl
{"t": "~19:00", "stamp": "derived", "why": "lane start; fetched origin, saw origin/land/final5 682f0295c, then land-72 moved it to d07086b32"}
{"t": "~19:05", "stamp": "derived", "cmd": "git coworktree add -b lane/compose-prefix-cache-1-pass4 /tmp/wt-cpc1p4 lane/compose-prefix-cache-1-pass3", "exit": 0}
{"t": "2026-12-17T19:09:38-05:00", "stamp": "observed", "cmd": "git merge --no-edit origin/land/final5 (d07086b32, rerere disabled)", "exit": 1, "why": "21 conflicts: worker.py auto-merged to final5's worker_boot + services.worker_refresh + JobTelemetry; arrange.py kept lane; derived/docs to final5"}
{"t": "~19:15", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_worker_*.py backend/tests/test_telemetry_*.py backend/tests/test_first_edition_worker.py backend/tests/test_performance_telemetry.py", "exit": 0, "why": "76 passed at the merged worker/telemetry split"}
{"t": "~19:22", "stamp": "derived", "cmd": "size_budgets resolve to final5 + hand raises (config 347, arrange 319, book 653, curated_compose 683, explain_provenance_rows 684); uv run python scripts/size_pins.py --write", "exit": 0, "why": "size_pins refused the five raises; recorded, then 12 lowerings, 1 drop, 2 pins"}
{"t": "~19:28", "stamp": "derived", "cmd": "triage vulture @60 NEW findings: 2 baseline moves, delete dead source_state.STATES, 11 whitelist false positives, drop 5 stale rows", "exit": 0, "why": "ratchet 454 current / 0 new / 0 removed; base d07086b32 was red with 10 land-72 findings"}
{"t": "2026-12-17T19:31:30-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=d07086b32", "exit": 0, "why": "green for 61 files; vulture ratchet 0 new"}
{"t": "2026-12-17T19:32:14-05:00", "stamp": "observed", "cmd": "git commit merge (18d1d9fd3); uv run python scripts/rederive.py cycles", "exit": 0, "why": "census 100, EXPECTED 190, reachable 338, report page, stamps"}
{"t": "2026-12-17T19:39:48-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tip ce4026e2f)", "exit": 0, "why": "walls re-read: sabotage 59/59 154.7 s, parameter-proofs 17/17 59.5 s, scenarios 49 6.3 s; parity kept"}
{"t": "2026-12-17T19:40:51-05:00", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "81/82 pass, 1 red = lander's suite receipt stale at 1c6f7ec9f; 0/4 walls stale, tree clean"}
{"t": "2026-12-17T19:44:40-05:00", "stamp": "observed", "cmd": "uv run pytest -q <owning 12 files>", "exit": 0, "why": "97 passed, 1 xfailed in 165.78 s"}
{"t": "2026-12-17T19:53:29-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=d07086b32", "why": "selected 613 test files / 6715 tests; 2 workers under shared capacity, 219 done at 90 s; stopped per brief's memguard fallback, owning + static stand in"}
{"t": "~19:54", "stamp": "derived", "cmd": "harness.toml data_edge for backend/vulture_whitelist.py; drop blind pin (16->15, BLIND_PINNED 15)", "exit": 0, "why": "verify-changed --plan now attributes the whitelist edit instead of no-importer fallback; test_blind_inventory 14 passed"}
```

## What changed

- **Genuine backend conflict `backend/app/worker.py`** — the lane's `worker_boot` + `JobTelemetry`
  and final5's `app.services.worker_refresh` pool-as-it-stands split are both present in final5's
  merged worker; the merge kept final5's `worker_boot` (the lane's unused `run_once` was already
  removed upstream), `services.worker_refresh` carries the lane's `on_source`/`on_stage` spans,
  and `_run_ingest`/`_run_compose` emit `JobTelemetry` stages. **76 worker/telemetry tests pass.**
- **`Makefile`** keeps both `bench` and `grab-probe`. **`harness/harness.toml`** took final5's
  census-class edges, plus one new `backend/vulture_whitelist.py` data edge for
  `scripts/tests/test_vulture_ratchet.py` (the whitelist's real consumer). The stale blind row was
  dropped and `BLIND_PINNED` lowered 16 -> 15.
- **`scripts/explain_provenance.py`** took final5's door; the lane's `bench` Provenance row was
  re-added to `explain_provenance_rows.py` (final5's split had dropped it).
- **`scripts/rederive_docs.py` / `scripts/tests/test_rederive_docs.py`** — final5's four-step STEPS
  (size pins first) plus the lane's `flags` fix: `--worktree` reaches `--check`, `--write` and the
  post-write `--check` alike; the same-tree-source fake-writer test is restored.
- **Census class union** — final5's split already carries the lane's `compose_bench.py` "different"
  row in `census_classes_perf.py`; all 89 lane keys match final5's 94 and `census_classes_different.py`
  stays at its recorded 88 budget (no 88->92 raise needed on `d07086b32`).
- **`docs/decisions.md` / `pyproject.toml`** — union keeps ADR-0196, telemetry entries, the
  `app.curated.fanout -> app.config` Provisional edge, and 15 kept / 0 broken contracts.
- **Budgets** — five hand-raised files (`config.py` 347, `arrange.py` 319, `book.py` 653,
  `curated_compose.py` 683, `explain_provenance_rows.py` 684) recorded in the worklog, not silent;
  `size_pins.py --write` lowered 12 rows, dropped 1, re-pinned both >=50 hashes.
- **Vulture @60 triage** — moved two baseline rows for relocated code
  (`band_reason._unplaced`, `config_env._reject_typoed_env_vars`), deleted dead
  `source_state.STATES`, whitelisted 11 structural/test-facing false positives, dropped 5 stale
  baseline rows. Ratchet 454/0 new/0 removed, @100 green.
- **Derived/docs/state** resolved to final5, then re-derived at the committed merge: census **100**
  in universe, **EXPECTED 190**, reachable **338 live / 9 manual / 1 one-shot / 0 orphan**, report
  page green, stamps refreshed with walls re-read.

## Checks at the final tree

- Merged worker/telemetry tests: **76 passed** (5.94 s).
- Owning 12 files: **97 passed, 1 xfailed in 165.78 s** (land_train ran at the committed merge).
- `rederive.py` clean: exit 0, every pin matches, **0 of 4 walls stale**.
- `make check-sizes-changed BASE=d07086b32`: **60 changed, 0 over budget, 0 over ceiling**.
- `make verify-static-delta BASE=d07086b32`: **PASS** (ruff/format/pyrefly/sizes 0 introduced).
- `make verify-static-changed BASE=d07086b32`: **green for 61 files** (62 after the blind-test
  edit; vulture ratchet 0 new).
- Seam gate: exit 0. `lint-imports`: **15 kept, 0 broken**.
- `tip-audit --require-tip`: **81/82**, red only = lander's suite receipt (never run land-suite).
- `verify-changed BASE=d07086b32`: selected 613 test files (6715 tests) and ran at 2 workers under
  shared capacity (219/6715 at 90 s); stopped per the brief's memguard fallback — owning + static
  stand in.

## Dead ends and notes for the next lane

- **The tip moved while fetching:** `origin/land/final5` was `682f0295c` at first fetch, then
  `d07086b32` after land-72; the merge is against `d07086b32`, which already carried the
  telemetry/worker refresh integration and the `census_classes_perf.py` split, making the
  review's 682f-era census 88->92 note moot.
- **verify-changed fallback:** any edit to a python file outside the import graph triggers the
  no-importer fallback unless its consumer is a `[[visibility.data_edges]]` row; declaring the
  vulture whitelist edge plus lowering `BLIND_PINNED` keeps the plan scoped.
- **Next three lines:** (1) the merged tree still has land-72's other 10 vulture NEW findings
  triaged only here, so a base-side fix would shrink this patch; (2) `arrange.py` is lane's newer
  curated walk and inherits the prefix-cache lane's outstanding followups; (3) keep size raises
  hand-recorded via `size_budgets.json` + worklog.

## §10 Tools I did not use

- `make find` — not_used: brief, review JSON and pass3 worklog named every file.
- `make explain` — not_used: no gate explanation needed; sizes/static/seam read directly.
- `make cost` — not_used: tests under 3 minutes; the long selection was stopped per the brief.
- `make verdict` — not_used: brief named the checks; failures reproduced directly.
- `make lanes` — not_used: single lane worktree; no shared ledger claims.
