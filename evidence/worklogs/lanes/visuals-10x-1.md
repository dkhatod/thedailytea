# visuals-10x-1 — the picture pipeline: three bugs, four levers, 15–25x on the stage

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
