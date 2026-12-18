# compose-prefix-cache-1-pass4 — work log

**Wall clock:** 2026-12-17T18:55:00-05:00 → 2026-12-17T20:20:00-05:00   **Commands:** ~60   **Guarded seconds:** ~750
**Tip at start:** `103229ee7` (lane/compose-prefix-cache-1-pass3)   **Tip at end:** see `git log -1`
**Files touched:** merge of `origin/land/final5` (`d07086b32` then `18fa51fe7`; 21 + 15
conflicts), `size_budgets.json`, `vulture_baseline.txt` / `vulture_whitelist.py`,
`harness/harness.toml` + blind pin + sabotage mutation, re-derived docs/census/pins/report/stamps.

## LOG

```jsonl
{"t": "2026-12-17T20:25:15-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~19:00", "stamp": "derived", "why": "lane start; fetch showed origin/land/final5 682f0295c, then land-72 moved it to d07086b32"}
{"t": "~19:05", "stamp": "derived", "cmd": "git coworktree add -b lane/compose-prefix-cache-1-pass4 /tmp/wt-cpc1p4 lane/compose-prefix-cache-1-pass3", "exit": 0}
{"t": "2026-12-17T19:09:38-05:00", "stamp": "observed", "cmd": "git merge --no-edit origin/land/final5 (d07086b32, rerere disabled)", "exit": 1, "why": "21 conflicts: worker.py auto-merged to final5's worker_boot + services.worker_refresh + JobTelemetry; arrange.py kept lane; derived/docs to final5"}
{"t": "~19:15", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_worker_*.py backend/tests/test_telemetry_*.py backend/tests/test_first_edition_worker.py backend/tests/test_performance_telemetry.py", "exit": 0, "why": "76 passed at the merged worker/telemetry split"}
{"t": "~19:22", "stamp": "derived", "cmd": "size_budgets resolved to final5 + hand raises (config 347, arrange 319, book 653, curated_compose 683, explain_provenance_rows 684); uv run python scripts/size_pins.py --write", "exit": 0, "why": "size_pins refused the five raises; recorded, then 12 lowerings, 1 drop, 2 pins"}
{"t": "~19:28", "stamp": "derived", "cmd": "triage vulture @60 NEW findings: 2 baseline moves, delete dead source_state.STATES, 11 whitelist false positives, drop 5 stale rows", "exit": 0, "why": "ratchet 454 current / 0 new / 0 removed; base d07086b32 was red with 10 land-72 findings"}
{"t": "2026-12-17T19:31:30-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=d07086b32", "exit": 0, "why": "green for 61 files; vulture ratchet 0 new"}
{"t": "2026-12-17T19:32:14-05:00", "stamp": "observed", "cmd": "git commit merge (18d1d9fd3); uv run python scripts/rederive.py cycles", "exit": 0, "why": "census 100, EXPECTED 190, reachable 338, report page, stamps"}
{"t": "2026-12-17T19:39:48-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (clean tip ce4026e2f)", "exit": 0, "why": "walls re-read: sabotage 59/59 154.7 s, parameter-proofs 17/17 59.5 s, scenarios 49 6.3 s; parity kept"}
{"t": "2026-12-17T19:44:40-05:00", "stamp": "observed", "cmd": "uv run pytest -q <owning 12 files>", "exit": 0, "why": "97 passed, 1 xfailed in 165.78 s"}
{"t": "2026-12-17T19:53:29-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=d07086b32", "why": "selected 613 test files / 6715 tests; 2 workers under shared capacity, 219 done at 90 s; stopped per brief's memguard fallback, owning + static stand in"}
{"t": "2026-12-17T19:56:09-05:00", "stamp": "observed", "cmd": "harness.toml data_edge for backend/vulture_whitelist.py; drop blind pin (16->15, BLIND_PINNED 15); commit acbe23ac9", "exit": 0, "why": "verify-changed --plan attributes the whitelist edit; test_blind_inventory 14 passed"}
{"t": "2026-12-17T19:58:00-05:00", "stamp": "derived", "why": "API/VPN blip ended the run; resumed with origin/land/final5 moved to 18fa51fe7 (land-73-continue)"}
{"t": "2026-12-17T20:06:34-05:00", "stamp": "observed", "cmd": "git merge --no-edit origin/land/final5 (18fa51fe7, rerere disabled)", "exit": 1, "why": "15 conflicts from curated-prune-levers-2-pass2; arrange kept lane with final5 declined_offers extraction; wording/derived to final5; same five budget raises"}
{"t": "2026-12-17T20:08:36-05:00", "stamp": "observed", "cmd": "git commit merge (071db02c0); rederive commits", "exit": 0, "why": "census 100, EXPECTED 190, reachable 338; size_pins green after raises"}
{"t": "2026-12-17T20:08:59-05:00", "stamp": "observed", "cmd": "git commit f9ffee211 (rederive docs/census at 18fa51fe7 merge)", "exit": 0}
{"t": "2026-12-17T20:09:29-05:00", "stamp": "observed", "cmd": "make verify-static-delta BASE=18fa51fe7", "exit": 0, "why": "PASS: 0 introduced ruff/format/pyrefly/sizes"}
{"t": "2026-12-17T20:09:45-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=18fa51fe7", "exit": 0, "why": "green for 60 files; sizes 59 changed, 0 over budget, 0 over ceiling"}
{"t": "2026-12-17T20:11:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/sabotage.py --only blind-inventory-pin-ratchet", "exit": 0, "why": "1/1 BITE after updating the mutation to find pinned 15 and bump 16; the old find 16 was INEFFECTIVE and redded the wall"}
{"t": "2026-12-17T20:13:26-05:00", "stamp": "observed", "cmd": "uv run pytest -q <owning 12 files>", "exit": 0, "why": "97 passed, 1 xfailed in 159.51 s at merge tip f9ffee211"}
{"t": "2026-12-17T20:14:00-05:00", "stamp": "observed", "cmd": "uv run lint-imports; scripts/vulture_ratchet.py; harness.py check --fail-on-seam --base 18fa51fe7", "exit": 0, "why": "15 kept/0 broken; ratchet 454/0/0; seam gate passed 2 curated checks"}
```

## What changed

- **Genuine backend conflict `backend/app/worker.py`** — final5's merged worker already carries
  both intents: `worker_boot` split, `app.services.worker_refresh` pool-as-it-stands rule, and
  `JobTelemetry` spans in `_run_ingest`/`_run_compose`; the lane's unused `run_once` was
  removed upstream. **76 worker/telemetry tests pass** after both merges.
- **First merge (`d07086b32`, 21 conflicts)** — `Makefile` keeps both `bench` and
  `grab-probe`; `harness/harness.toml` took final5's census edges; `explain_provenance.py`
  took final5's door and the lane's `bench` row went back into `explain_provenance_rows.py`;
  `rederive_docs.py` got final5's four STEPS plus the lane's `flags` fix (with the same-tree
  test restored); `arrange.py` kept the lane's newer walk.
- **Second merge (`18fa51fe7`, 15 conflicts)** — took final5's newer wording in ADR-39,
  composition-engine, decisions and walk tests; kept our `counted_batch` hunk in
  `arrange.py` with final5's `declined_offers` extraction and dropped the now-unused
  `arrangement_offer` module import; docstring conflict in `arrangement_offer.py` took final5's
  "pool-filling issue 0" wording; derived/census/pins/state to final5 then re-derived. The
  `docs/decisions.md` fanout Provisional edge, `pyproject.toml` 15 contracts and
  `explain_provenance_rows` bench row remained.
- **Census class union** — final5's `census_classes*.py` split already carries the lane's
  `compose_bench.py` "different" row in `census_classes_perf.py`; all 89 lane keys match final5's
  94; `census_classes_different.py` stays at its recorded 88 budget (no 88->92 raise needed).
- **Budgets** — five hand-raised files recorded (config 347, arrange 314, book 653,
  curated_compose 683, explain_provenance_rows 684); `size_pins.py --write` lowered 12 rows,
  dropped 1, re-pinned both >=50 hashes.
- **Vulture @60 triage** — moved two baseline rows for relocated code, deleted dead
  `source_state.STATES`, whitelisted 11 structural/test-facing false positives, dropped 5 stale
  baseline rows; the whitelist became a `harness.toml` data edge (blind pin 15, `BLIND_PINNED` 15)
  without reviving the old pin's sabotage mismatch: the blind-pin mutation now finds
  `"pinned": 15,` and bumps 16 (1/1 BITE).
- **Derived/docs/state** re-derived at the final commit: census **100**, **EXPECTED 190**,
  reachable **338 live / 9 manual / 1 one-shot / 0 orphan**, report page green, stamps refreshed.

## Checks at the final tree

- Merged worker/telemetry tests: **76 passed** (6.05 s) after the second merge.
- Owning 12 files: **97 passed, 1 xfailed in 159.51 s** at `f9ffee211`.
- `rederive.py` clean: exit 0, every pin matches, **0 of 4 walls stale**.
- `make check-sizes-changed BASE=18fa51fe7`: **59 changed, 0 over budget, 0 over ceiling**.
- `make verify-static-delta BASE=18fa51fe7`: **PASS** (0 introduced ruff/format/pyrefly/sizes).
- `make verify-static-changed BASE=18fa51fe7`: **green for 60 files** (vulture ratchet 0 new).
- Seam gate: **passed** (2 curated checks). `lint-imports`: **15 kept, 0 broken**.
- `tip-audit --require-tip`: only red = lander's suite receipt (never run land-suite).
- `verify-changed BASE=18fa51fe7`: plan selects **619 test files**; the d070 run (613 files /
  6715 tests) ran at 2 workers under shared capacity and stalled on two corpus tests, so per the
  brief's memguard fallback owning + static stand in.

## Dead ends and notes for the next lane

- **The tip moved twice:** `682f0295c` -> `d07086b32` -> `18fa51fe7`. The later tip already had
  the telemetry/worker integration, `census_classes_perf.py`, and curated-prune-levers-2-pass2,
  so two rounds of conflicts were semantic (wording versions + budget table) rather than new
  design.
- **Whitelisting the vulture findings touched a blind python file:** verify-changed then fell
  back to the whole suite until `backend/vulture_whitelist.py` got a `[[visibility.data_edges]]`
  row and the stale blind pin was dropped; changing `blind_pins.json` also required updating the
  blind-pin sabotage mutation so the wall still has a BITE.
- **The land-train fixture requires STATE.md to name the audit tool:** its census counts
  root `STATE.md` as a doc consumer; a floor whose STATE lacks `tip-audit` lets the train add the
  word and stale the census inside the fixture (`test_projection_census` red). Our final STATE
  names `tip-audit --require-tip` so the count is stable.
- **Census is a derived sabotage wall input:** changing `census.json` moves the sabotage stamp
  (via `tip_inputs.wall_inputs`), so the wall was re-read after the census settled; worklog/STATE
  edits alone do not move it.
- **Next three lines:** (1) the merged tree still carries land-72's triaged vulture findings,
  so a base-side cleanup would shrink this patch; (2) `arrange.py` is the lane's newer walk with
  final5's declined-offers extraction and inherits prefix-cache followups; (3) keep size raises
  hand-recorded via `size_budgets.json` + worklog, not via `size_pins --write`.

## §10 Tools I did not use

- `make find` — not_used: brief, review JSON and pass3 worklog named every file.
- `make explain` — not_used: no gate explanation needed; sizes/static/seam read directly.
- `make cost` — not_used: owning tests under 3 minutes; the long selection was stopped per the brief.
- `make verdict` — not_used: brief named the checks; failures reproduced directly.
- `make lanes` — not_used: single lane worktree; no shared ledger claims.
