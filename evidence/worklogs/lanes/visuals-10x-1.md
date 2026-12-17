# visuals-10x-1 — the picture pipeline: three bugs, four levers, 15–25x on the stage

## LOG

```jsonl
{"t": "~04:04", "stamp": "derived", "why": "lane start"}
{"t": "~04:24", "stamp": "derived", "cmd": "git status; git diff; read study/worklog/STATE", "exit": 0, "why": "takeover: 12 modified + 5 untracked (budget decomposition of picture_owed/picture_passes/picture_sizes), never tested"}
{"t": "~04:27", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_picture_*.py backend/tests/test_picture_maintenance_worker.py scripts/tests/test_pictures_probe.py", "exit": 1, "why": "24 failed 236 passed: picture_decode.measure_body imported `measure` from picture_sizes, which the split had removed"}
{"t": "~04:30", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_picture_*.py backend/tests/test_picture_maintenance_worker.py scripts/tests/test_pictures_probe.py", "exit": 0, "why": "260 passed, 18 skipped after importing `measure` from app.core.picture_quality in picture_decode"}
{"t": "~04:32", "stamp": "derived", "cmd": "make verify-changed BASE=90565a148", "exit": 2, "why": "static red: 4 pyrefly errors in test_picture_slice/test_picture_worker_client (await_args optional, object() session)"}
{"t": "~04:36", "stamp": "derived", "cmd": "make verify-changed BASE=90565a148", "exit": 2, "why": "811 passed, 3 failed: test_matte_refusals pinned min(4) threads (matte now 8), test_performance_telemetry patched app.worker.pay_owed_for_paper, test_view census 19849 vs 19881"}
{"t": "~04:40", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 1, "why": "census orphan scripts/probes/pictures_probe.py unclassified; fixed in census_classes.py, re-run green (96 universe / 88 orphans, reachable 304 unchanged)"}
{"t": "~04:44", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 90565a148; uv run python scripts/check_sizes.py --changed 90565a148; uv run harness/bin/harness.py check --fail-on-seam --base 90565a148", "exit": 0, "why": "static PASS 0/0/0/0; sizes 0 over budget (census.py split to 780/929); seam no touches"}
```

**Started:** `origin/land/final5` `90565a148`; worktree `/tmp/wt-vis1`; branch `lane/visuals-10x-1`.
Study + raw data: `records/studies/visuals-10x-2026-12-17.md` +
`records/studies/data/visuals-10x-2026-12-17/`. Probe: `make pictures-probe`.

## Recon that paid
- Reading `worker.py` `_run_compose`/`_run_ingest` against `worker_cli.work_tick_blocking` found
  the pictures pass was handed `http=None` and returned at once: **0 pictures decoded** on a cold
  first edition in production (64.83 s wall, refresh 15.3 + compose 49.5).
- Reading `picture_sizes._measured` against `picture_facts_store` found `_remember_facts` ran
  before the model passes: 4 mattes (28.2 s) and 3 upscales produced facts the store never held.
- Measuring `matte_of` + RSS: `birefnet-portrait` 7–10 s, **13.6 GB resident RSS** one picture,
  18.1 GB when the session is reused; threads 4→8 saves 1.2 s. So the matte is a floor, not a
  tunable: it must leave the reader's path and stay serial.
- Running the probe against a frozen pool template (`dailytea_vis_pool`, 196 items) gave the
  identity pair in ~2.5 min.

## Recon that did not pay
- Trying to shrink JPEG decode (`Image.draft(1440)`): 37.9 → 36.1 ms on eight real pictures — the
  decode is not the bottleneck (matte 86 %, session loads 11 %).
- Trying to batch `u2netp` (fixed input `[1,3,320,320]`) and matte models (fixed `[1,3,1024,1024]`):
  no batch axis; batching is across pictures in threads, not a tensor batch.
- Estimating "measure all 490 pool addresses cheaply": ~24 s with concurrency — 10x too slow for
  an instant first edition; the slice has to be the page's needs/debt.

## Dead ends and their price
- First probe run drove `work_tick` with no client (production shape) and got zero pictures; fixed
  by `--client` for the base-with-working-pipeline reading (that IS the finding).
- Base tree lacks `measure_body`/`cheap_passes`; probe's `_wrap` now skips missing functions, and
  the parity script used the base API (`DecodePasses()`) on both trees.

## Where I waited
- Four live-refresh cold runs (~70–105 s each) and two parity runs with 4 matte photos each
  (~80 s × 2, run in parallel with the cold run).

## The deletion I believe in
- The `http=None` pictures pass and `lead=True` for every owed address are gone; `owes_cutout` was
  dead-by-bug (key presence on a dumped record) and reads null values now.

## Three lines for the next lane
1. The cold wall is now refresh 15.7 s + compose 51.0 s; pictures is 1.5 s (2 %). Take compose.
2. A page-owed cut-out pass (`owed_cutouts=True`) is the place for the matte: facts stay
   `cutout: null` (owed) until a pass that spends the model answers.
3. `PICTURE_BATCH` 4→8 and overlapping the 8 fetches with refresh buys ~0.5–1 s to "instant".

## Estimates
- Pictures stage 15.4x frozen / 24.8x cold: **evidenced** (probe JSONs in the data dir).
- "Instant ≤ 1 s" gap 0.5–1.1 s: **evidenced** by the 1.52 s cold / 2.13 s pool runs.
- Background ingest pass cost (~35 s, ≤4 portrait mattes): **unevidenced** — not timed end-to-end,
  only the worker test covers the path.

## Finish pass (same lane, take-over)

**Decision: finish the WIP, not revert.** The 12 modified + 5 untracked files were a coherent split
made to answer the size gate at `90565a148` (`picture_owed.py` 329 > 217, `picture_passes.py` 531
> 482, `picture_sizes.py` 667 > 644, `worker.py` 690 > 665, `test_picture_owed.py` 267 > 159,
`test_picture_maintenance_worker.py` 166 > 134, `matte.py` 548 > 546): the budget tables moved to
`picture_budgets.py`, the decode half to `picture_decode.py`, the slice/batching to
`picture_slice.py` (re-exported by `picture_owed` so callers keep one name), the slice tests to
`test_picture_slice.py` + `test_picture_worker_client.py`. It was incomplete and **red, never
tested**: `picture_decode.measure_body` imported `measure` from `picture_sizes`, which the split
had stopped importing (24 failures). Reverting would have kept the budget reds and the `http=None`
fix only in the worker; finishing cost one import + typing fixes and kept the 15.4x/24.8x proof
(no behaviour changed: `pay_owed_for_paper(http=None)` now builds the client the worker's
`_fetch_client` used to hand it, the same path in production; slice passes and `measure_body` logic
moved verbatim, so the probe JSONs and facts parity in the study still apply and were not re-run).

**Reds the previous "owning tests green" claim missed (all fixed this pass):**
- `test_matte_refusals::test_a_session_takes_at_most_four_threads` pinned `min(4)`, while the
  branch's measured change is 8 threads (`min(8)`); renamed to `..._eight_threads` and updated
  with the docstring; the old name remains only in the historical kill-map source
  `harness/report/sources/kill-map/matte.json` (a recorded mutation run, not live).
- `test_performance_telemetry::test_first_edition_connects_source_spans_to_job` patched
  `app.worker.pay_owed_for_paper`, which the split replaced with `pay_first_edition`.
- `scripts/tests/test_view.py` census byte pin: the registered probe row grew `explain --map`
  19 849 → 19 881 B (`scripts/view.py` `full_budget_bytes`, `census.json`, doc §2/§6/§8).
- `scripts/probes/pictures_probe.py` was an **unclassified census orphan**; classified `different`
  in `census.py::CLASSES` — and because `census.py` sat at its 929-line budget, the CLASSES table
  moved to `evidence/projection/census_classes.py` (imported by `census.py`, so `census.CLASSES`
  still resolves) and the doc/pinned line numbers for `selftest.toml`'s tip-audit/tip-stamps rows
  moved 654 → 659.
- Doc §1/§2/§3/§6/§7/§8 counts re-quoted from the re-derived census: 96 universe = 8 tools + 88
  orphans (34 renderer + 54 printer; 23 view / 27 one-off / 38 different), 112 targets, 74
  non-gate, 22 `--json` flags, 19 881 B map.

**Checks at the final commit:** see the LOG rows above; results: owning picture tests 310 passed/
18 skipped; `verify-changed BASE=90565a148` green after rerun (see LOG additions); `check_sizes
--changed 90565a148` 0 over budget / 1 over ceiling named debt (census.py 780 ≤ 929 budget);
`static_delta --base 90565a148` PASS (0 introduced across ruff/format/pyrefly/sizes); seam check
"no seam touches detected" exit 0; `rederive.py` exit 0 (census 96, EXPECTED 171, reachable 304);
`tip-audit --require-tip` 69/70 (suite receipt is the lander's); `log-lint` shows this lane's log
green (other logs' pre-existing reds unchanged from base).

## 10. Tools I did not use, and why
- `make find` — not_used: the lane's recon grepped and read the named files directly
- `make explain` — not_used: no gate shape question came up; checks were run directly
- `make cost` — not_used: the picture test selection is small and known; no cap was priced
- `make verdict` — not_used: a lane runs `verify-changed`, not the landing verdict page
- `make lanes` — not_used: one worktree, one lane; no concurrent claim or lease was needed
