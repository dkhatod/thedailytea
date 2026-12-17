# STATE — lane refresh-10x-1 (grabbing of sources: measured, local work cut, wall decomposed)

Branch `lane/refresh-10x-1` from `origin/land/final5` = `90565a148`. Worktree `/tmp/wt-rf1`.

## Next command

Run the lane checks at the final commit: `make verify-changed BASE=90565a148`,
`check_sizes --changed`, `static_delta --base 90565a148`, the seam gate, `rederive.py`,
`tip-audit --require-tip`. Then report.

## Result in one block

- Base warm grab wall p50 **12 373 ms** → tip **10 479 ms** (1.18×). Local: parse stalls 1 345 → 0 ms,
  header reads 2 013 → 1 130 ms (1 → 4 in flight), state write skipped when unchanged.
- Wall 10× is blocked by (1) ADR-0091 rule 4 story pacing sleep (9.0–9.4 s/run, owner-gated) and
  (2) youtube's own fan-out floor 3 559 ms. Projections + decisions: study §"The wall 10×".
- Identical stored items: fixed-input stub differential byte-identical (14 rows, sha256 a32ffd6d…).

## Study and raw data

`harness-local/agent-workflow/records/studies/source-grab-10x-2026-12-17.md` (+ `-proof.md`),
raw in `.../data/source-grab-10x-2026-12-17/` (`analyze.py` recomputes every table).
Worklog `evidence/worklogs/lanes/refresh-10x-1.md`.

## Last thing that worked

`python3 analyze.py` reproduces base/tip/stub tables; `pytest` owning tests 29 + 3 + 82 + 3 pass;
stub differential `diff stub_base/items.txt stub_tip/items.txt` empty.

## Open question / handoff

ADR-0091 rule 4 (story fetch concurrency / fetch-layer per-host budget with deferral), youtube plugin
fan-out, `MAX_CONCURRENT` 4→8, manual-press decoupling (ADR-0009) — all owner decisions, measured.
