# land-q56 — `lane/nightly-coverage-red` rebased onto a moved `land/final5`; every conflict was a derived file

Lane `land-q56`, worktree `/tmp/wt-lq56b` (fresh: the previous attempt's `/tmp/wt-lq56` was left
stale by a watchdog and ignored), branch `land-q56b-work`. Landed
`lane/nightly-coverage-red` @ `4822fa348` (never pushed; local branch) onto
`origin/land/final5` = `9b6d5adb5`. Rebase → merge `--no-ff`, push `HEAD:refs/heads/land/final5`.

## What the rebase cost

Four lane commits replayed on `9b6d5adb5` (merge base `7d95332c6`); three of the four conflicted,
and every conflict was a **derived number or stamp, not a prose choice**:

| conflict | base said | lane said | resolution |
|---|---|---|---|
| `STATE.md` | landing-floor's state | nightly-coverage-red lanes state (`7d95332c6` base) | took the lane's commit side in the rebase; this landing writes its own at the tip |
| `scripts/tip_stamps.json` | walls at land/final5 shas | walls read at `4701e1e22` | took the base's stamps; re-read only the wall whose inputs moved |
| `evidence/projection/census.json` | 95 in universe, `check_dead_names.py` 529 L, tip-audit 59·25·3·11·20, `orphan_lines` 38936 | old base's numbers | took the base's file; `rederive.py` re-derived at the rebased tip (`check_dead_names.py` 528 L, `59→60` total, `20→21` records, `orphan_lines` 38935) |
| `docs/projection-layer-design.md` §3/§6 | row 529 / 59·25·3·11·20 / sum 267 | old counts | took the base's doc; followed the re-derived census (528, 60·25·3·11·21, sum 268) and `test_projection_census.py` 10 passed |

Commit 4 (the lane's worklog note) replayed without conflict.

## Re-derived at the rebased tip (`4e8b4c065`)

- `scripts/rederive.py`: census updated (95 in universe), `EXPECTED 169` unchanged, reachable
  `296/9/1/2` unchanged, report green, stamps untouched (skipped on the dirty tree, then re-run).
- `docs/projection-layer-design.md` §3/§6 followed the census (above).

## Walls re-read at the rebased tip (`edaa71830`)

`make walls-refresh` at `4e8b4c065`: **1 of 4 walls stale — scenarios**, 4 of 125 inputs changed
(the backend test files this lane edited plus `docs/composition-engine-gaps.md`); sabotage,
parameter-proofs and parity inputs did not move, so their stamps stayed at their own shas.
Scenarios re-read green: `scenarios: 49 cases · 5.2 s · every instrument at or above its floor`.
`make sabotage` at `edaa71830` on the same input tree: **43/43 guards bit (43 BITE); 43 file(s)
touched and restored; tree unchanged (0 -> 0 paths); 116.6s; exit 0**; coverage line `43 guard(s)
· 43 with a mutation · 43 bit · 11/25 instrument(s) with a parameter proof`.

## Checks at the rebased tip

- owning tests at the rebased tip → **`48 passed in 23.54s`**; at the lane's base `7d95332c6`
  (detached worktree) the same five files are **`5 failed, 29 passed, 14 errors`** — the 19 reds
  are gone.
- `check_sizes.py --changed 9b6d5adb5` → `4 changed file(s) checked, 0 over budget, 0 over
  ceiling` · `ruff check` 0 · `ruff format --check` 0 (1683 files) · `pyrefly check` 0 errors
  (13 suppressed).
- `lint-imports` → **exit 1, pre-existing at the floor tip**: `app.curated.flow.page_air ->
  app.curated.styles (l.72)`. Not this lane's; left for the branch that fixes it.
- `test_projection_census.py` → 10 passed.

## Left as-is (reviewed followups, one-off)

The blind review's two followups (the lane worklog's "four test files" wording in one line, and
the `WIRED` pin granularity in `test_curated_tokens.py`) are recorded as one-offs, not blockers;
neither is re-reviewed or changed here.

## Three lines for the next lane

1. `scripts/tip_stamps.json` and `evidence/projection/census.json` conflicts on this floor are
   never hand-merged: take the base's file, then `rederive.py` and `walls-refresh` re-derive.
2. `census.py` own counts move when a landing worklog names `tip-audit`; re-derive after adding
   it and follow §6's row and the sum line.
3. The suite receipt's digest covers the tracked tree minus the receipt; every doc re-derive must
   be committed before `make land-suite`, or the receipt reads stale.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T17:33:26-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make sabotage", "exit": 0, "why": "43/43 guards bit (43 BITE); 43 file(s) touched and restored; tree unchanged (0 -> 0 paths); 116.6s"}
```
