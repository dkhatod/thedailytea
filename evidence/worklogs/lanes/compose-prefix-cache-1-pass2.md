# compose-prefix-cache-1-pass2 — work log

**Wall clock:** ~2026-12-17T15:50:00-05:00 → 2026-12-17T16:30:00-05:00   **Commands:** ~40   **Guarded seconds:** ~200
**Tip at start:** 85b8e0289 (merged origin/land/final5 0ddc4e9c1 as 2e126b600)   **Tip at end:** see `git log -1`   **Files touched:** trimmed lane diff vs 0ddc4e9c1 is the stacked compose-walk-speed-1-pass2 layer + A2/A3/A4/LRU/doc

## LOG

```jsonl
{"t": "2026-12-17T15:50:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T15:51:00-05:00", "stamp": "observed", "cmd": "git fetch; git coworktree add -b lane/compose-prefix-cache-1-pass2 /tmp/wt-cpc1p2 lane/compose-prefix-cache-1", "exit": 0}
{"t": "2026-12-17T15:53:00-05:00", "stamp": "observed", "cmd": "git merge origin/land/final5 (0ddc4e9c1)", "exit": 0, "why": "9 conflicts exactly as the review named (STATE.md, docs/concepts.md, docs/projection-layer-design.md, evidence/projection/census.json, harness/report/report.{md,html}, scripts/reachable_pins.json, scripts/tests/test_script_cli_imports.py EXPECTED 174 vs 177, scripts/tip_stamps.json); resolved derived/docs/state to final5, committed 2e126b600, re-derived next"}
{"t": "2026-12-17T15:56:00-05:00", "stamp": "observed", "cmd": "trim: dropped A1 (render content keys, pour_cached.py, part_ops.py, number_stamp.py, inline word count; test_curated_flow_prefix.py)", "exit": 0, "why": "gate failed: median paired per-issue delta +270.5 ms, 3/5 issues regress, median p50 7439 -> 8899 ms (review)"}
{"t": "2026-12-17T16:02:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q backend/tests/test_curated_budget.py backend/tests/test_curated_flow_fanout.py backend/tests/test_curated_flow_memo.py", "exit": 0, "why": "24 passed at the trimmed tree"}
{"t": null, "stamp": "none", "cmd": "red-first at 92bc9d187 (detached /tmp/wt-cpc1p2-red): test_curated_budget.py + LRU test + width test", "exit": 1, "why": "budget module absent (ImportError); LRU test failed (store [] == ['b','c']); width test did not exist; A2 witness already passed (compose_key content-keyed at base)"}
{"t": "2026-12-17T16:05:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q <12 owning files>", "exit": 0, "why": "85 passed, 1 xfailed in 199 s at the trimmed tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/compose_bench.py --n 5 --warmup 1 --pool /tmp/wt-cpc1/harness-local/performance/bench/pool.sql --label pass2-trim --out /tmp/bench-pass2trim", "exit": 0, "why": "identity vs base-final2.json: edition_items per-issue sha identical (rows 95,92,94,80,80), page_plan normalized bytes identical; sha differs only binding on issues 2 and 5"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=0ddc4e9c1", "exit": 0, "why": "109 changed files, 0 over budget, 1 over ceiling (named debt test_visibility_lake.py, not ours)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=0ddc4e9c1", "exit": 1, "why": "1 introduced format red in test_curated_flow_memo.py -> ruff format -> re-run PASS"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=0ddc4e9c1", "exit": 2, "why": "static-changed green 9.3 s (111 files); 644 selected test files, pytest stage timed out at 600 s (exit 124) at 2154/7311 nodes, 0 failing, peak 3702 MB — recorded; owning tests + static stand in as the brief allows"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (mid-tree)", "exit": 1, "why": "6 red: reachable pin 309 vs 316 (re-derived), suite green stale (lander's), 4 walls stale vs 6c405e8cd (refreshed at the final commit)"}
```

## Kept and dropped commits

- **Kept stack base:** `compose-walk-speed-1-pass2` @ `92bc9d187` stays intact (an ancestor; nothing in that
  layer was reverted or hand-deleted).
- **Kept from the lane (as new code on top of the trimmed base):** A2 witness matrix
  (`test_curated_flow_memo.py::test_the_compose_key_witness_matrix_names_every_field_the_compose_reads`), A3
  width invariance (`test_curated_flow_fanout.py::test_width_invariance_is_an_invariant_for_the_walk`), A4
  `flow/budget.py` + `book.compose(..., deadline_s=...)` + loop-head guards in `arrange`/`search`/
  `compose_settle`/`fill_ladder`/`settle_ends` + `layout.budget_expired {stage, steps}` + R10 +
  no-deadline byte-identical (`test_curated_budget.py`; the `crown_rules.py`/`walk_reasons.py` splits keep
  `search.py`/`arrange.py` on budget for those guards), MeasureMemo true-LRU (`_bounded` drops the oldest
  entry; `move_to_end` on brief/render/band hits), C5 RSS doc in `fanout.py`, ADR 0088 palette citations.
- **Dropped:** `b53732b20` in full (block render content keys, `number_stamp.py` extraction, inline
  `printed_words_by_item`); the A1 pieces of `4a3c91228` (`flow/pour_cached.py` + `hits["pour"]`,
  `flow/part_ops.py` fast copy, content-keyed brief/band/render keys, `item_key`/`scale_key`/
  `slots`/`pour_objs` memo state, `test_curated_flow_prefix.py`); `4e3adec09` (the `part_ops`
  `__post_init__` fix) with the fast path. Because no A1 code stays, the review's `part_ops` guard-test /
  nested-`Poured` followups did not need closing.
- **`MeasureMemo` true-LRU call:** kept — independent of the dropped caches (a plain eviction-policy fix,
  not a key), proven by its own eviction test moved into `test_curated_flow_memo.py`; it is a probe record
  (C4: max store sizes briefs 252 / renders 4054 / bands 250 / composed 8, far from 50k).

## Study fixes

- Row counts corrected: `94, 92, 92, 80, 80` → **`95, 92, 94, 80, 80`** (bench logs and the review's 8
  runs; same edition_items shas and page_plan bytes).
- Recorded the gate-failed decision bench (median paired per-issue delta +270.5 ms, 3/5 regressing, p50
  7439 → 8899 ms) and the trim disposition; marked A1 dropped, probe counters as probe records only, C4
  kept; added the trimmed tree's identity result.
- Data: `records/studies/data/compose-prefix-cache-1/pass2-trim.json`.

## Checks at the final tree

- Owning tests: 85 passed, 1 xfailed (12 files; `test_curated_flow_prefix.py` deleted with A1, LRU test
  moved to `test_curated_flow_memo.py`); red-first at `92bc9d187` recorded above.
- Identity: `edition_items` per-issue sha identical to `base-final2.json` on all 5 issues; normalised
  `page_plan` bytes identical; sha differs only by the random `binding` on issues 2/5.
- `make check-sizes-changed BASE=0ddc4e9c1`: 111 changed files, 0 over budget, 1 named-debt ceiling
  (`harness/tests/test_visibility_lake.py`, not ours).
- `make verify-static-delta BASE=0ddc4e9c1`: PASS (0 introduced ruff/format/pyrefly/sizes).
- seam: `harness.py check --fail-on-seam --base 0ddc4e9c1`: no seam touches, exit 0.
- `make verify-changed BASE=0ddc4e9c1`: static-changed green 9.3 s for 111 files; 644 selected
  test files (7311 nodes); the pytest stage timed out at 600 s (exit 124, killed) at 2154/7311 done,
  0 failing, peak 3702 MB — recorded; owning tests + static stand in per the brief.
- `rederive.py` at the FINAL commit: pins match; census 97, EXPECTED 178 (the stacked base carries
  `scripts/explain_non_gates_probes.py`), reachable 316, quotes/view/report green; 0 of 4 walls stale.
- Walls re-read green at the merged tree `1524a2400`: sabotage 47/47 (167 s), parameter-proofs
  17/17, scenarios 49, parity 76.
- `tip-audit --require-tip`: 69/70, only red = `suite green at this tree` (the lander's suite
  receipt; the lane never runs land-suite/verify-fast/verify-full).
- `log-lint`: this log green (no red for `compose-prefix-cache-1-pass2.md`; the 41 pre-existing
  tracked reds unchanged).
- Identity re-proved on the FINAL tree (n=5, pool_sha 3227f638):
  `records/studies/data/compose-prefix-cache-1/pass2-trim.json` — `edition_items` per-issue sha
  identical to `base-final2.json`, normalised `page_plan` bytes identical, sha only binding on
  issues 2/5.
- No merge, no push; never ran land-suite / verify-fast / verify-full.

## §10 Tools I did not use

- `make find` — not_used: the brief, review JSON and lane worklog named every file.
- `make explain` — not_used: no gate explanation needed; sizes/static were read directly.
- `make cost` — not_used: owning tests are small; the diff is a trim of an already-measured lane.
- `make verdict` — not_used: the brief named the checks; no quick verdict asked.
- `make lanes` — not_used: single lane worktree; no shared ledger claims.
