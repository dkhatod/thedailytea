# log-lint-preexisting-2 — finish the log-lint sweep at the moved floor

**Wall clock:** 2026-12-17T22:37:32-05:00 (worktree created) → 2026-12-17T23:05-05:00   **Commands:** ~30   **Guarded seconds:** 155.0 s sabotage wall (scripts/tip_stamps.json)
**Tip at start:** `1fd088849` (`lane/log-lint-preexisting-1`) merged with `origin/land/final5` `9c079cb3b`   **Files touched:** 4 post-base logs repaired, 5 inferred exits dropped, the lane-1 worklog corrected, derived pins, this log

## LOG

```jsonl
{"t": "2026-12-17T22:37:32-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge origin/land/final5", "why": "merge commit cb96ceac4; 3 derived conflicts (docs/projection-layer-design.md, evidence/projection/census.json, scripts/tip_stamps.json) resolved to the floor side"}
{"t": null, "stamp": "none", "cmd": "make log-lint (at the merged floor cb96ceac4)", "exit": 1, "why": "4 tracked logs red: curated-prune-axes-trials.md, demo-sample-removal.md, demo-sample-removal-pass2.md, test-taxonomy-subset.md; §10 140 of 155, LOG 144 of 155"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (after repair commit a969680c7)", "why": "census moved to tip-audit 152/102 and doc row 152 | 29 | 4 | 17 | 102, sum 111+90+152+46=399; report and stamps skipped on the dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests/test_worklog_lint.py scripts/tests/test_evidence_lane_start.py -q", "exit": 0, "why": "56 passed in 0.33s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/devx/tests -q", "exit": 0, "why": "39 passed in 0.08s (log-lint's own tests)"}
{"t": null, "stamp": "none", "cmd": "make check-sizes", "exit": 0, "why": "2235 files, 1671 budgets, 0 over budget, 31 over ceiling (recorded debt)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=origin/land/final5", "exit": 0, "why": "doc sweeps green, 0 python files selected, vulture ratchet skipped (nothing under backend/app)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base origin/land/final5", "exit": 0, "why": "no seam touches detected (gated doc change noted)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at worklog commit ddfa220c3)", "why": "census moved to tip-audit 153/103 and doc row 153 | 29 | 4 | 17 | 103, sum 111+90+153+46=400; report and stamps skipped on the dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at fccf1f29b)", "exit": 0, "why": "report page unchanged; 1 of 4 walls to re-read: sabotage green in 155.0 s (60/60 guards bit, exit 0), recorded in scripts/tip_stamps.json; every pin matches this tree"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "82/83 checks pass; the one red is the suite receipt stale (evidence/suite_green.json read at cf67759f20ad) — the lander's make land-suite, forbidden in a lane"}
```

## 1. Where I started, and why there

Read the brief, the lane-1 review JSON (verdict 0 blockers at `1fd088849`, four followups), the lane-1 worklog and `STATE.md`. Created the worktree from `lane/log-lint-preexisting-1` and merged `origin/land/final5` (`9c079cb3b`) per the brief. At the merged floor `make log-lint` was rc 1 with exactly the 4 red logs the brief named: 3 missing `lane start` rows and 4 missing §10 blocks, with `test-taxonomy-subset.md` lacking `## LOG` entirely.

## 2. The recon that paid, and the recon that did not

The linter's own error lines named every defect and its fix, so the repair table was complete from one run. `harness/devx/worklog_log.py` showed the `derived`/`none` stamp enum and the opening-row rule; the line-1 repair commit `1fd088849` showed the exact after-the-fact §10 convention (five `not_known` rows with the shared sentence, or the enum the log's own text supports).

Recon that did not pay: starting `rederive.py` from a killed foreground tool call orphaned `make sabotage`; it restored the tree but its stamp was never recorded, so the final clean run paid the wall again. Price: one extra ~3 min wall.

## 3. Decisions, and what decided them

- **Resolve derived conflicts to the floor, then re-derive.** `docs/projection-layer-design.md`, `evidence/projection/census.json`, and `scripts/tip_stamps.json` took `--theirs`; `rederive.py` at the merged tree produced census tip-audit 152/102 and doc row `152 | 29 | 4 | 17 | 102`, sum 399 — matching the review's forecast without hand-picking.
- **Repair the 4 post-base logs with the lane-1 convention.** `curated-prune-axes-trials.md`, `demo-sample-removal.md`, and `demo-sample-removal-pass2.md` gained the opening `{"t": …, "stamp": "derived", "why": "lane start"}` row using the author date of the commit that first added each log (`bf1886219`, `44578bced`, `d14729fe4`). Their §10 blocks are marked after-the-fact: all five verbs `not_known` except `curated-prune-axes-trials.md`'s `make verdict`, which the log records as `exit 2 UNKNOWN` (working tree differed from HEAD; no lake at the unlanded base), so its row is `blocked`.
- **`test-taxonomy-subset.md` got its missing `## LOG`.** Opening row derived from first-add commit `76d6a102d`'s author date; one command row taken verbatim from its Checks prose (`pytest` → 69 passed), stamped `none` with no invented exit code. Its §10 block is all `not_known`.
- **Drop the five inferred exits.** Removed `"exit": 0` from the derived command rows in `ci-calls-floor.md`, `ci-green-workflow.md`, `land-q61.md`, `selection-cost-pass2.md`, and `telemetry-followups.md`; the prose results stayed and no outcome changed.
- **Correct lane-1's two stale prose facts.** Section 4 now states that `backend` and `Makefile` are unchanged and names the three derived pins (2+/2−, 2+/2−, 3+/3−) instead of claiming an empty diff against the moving floor; section 9 says 474/16 for the 34 repaired logs (551/16 including lane-1's log).

## 4. Dead ends, with their price

- Foreground `rederive.py` exceeded the tool timeout and its `make sabotage` child was orphaned; tree restored clean but no stamp. Re-running clean at the final commit was the fix. Price: one duplicate wall.
- `make verify-static` whole-tree carries the pre-existing vulture @60 debt; the lane-scoped `make verify-static-changed BASE=origin/land/final5` is the green check and changed no static input.

## 5. What I could not find

No log states the exact terminal exit for the five derived command rows, so the followup removed the inferred `exit` rather than inventing one. The 36 pinned names absent from a clean worktree remain corpus-only (not carried here). The orphaned sabotage run's seconds were not recorded; the clean final run's seconds are the ones in `scripts/tip_stamps.json`.

## 6. Where I waited

The sabotage wall (155.0 s measured) was the only long wait; it ran inside `rederive.py`'s stamp refresh. All lints and tests were seconds.

## 7. What I would delete, and what I would keep

Delete the habit of starting the wall-refresh inside a foreground tool call with a short timer; use a background task so the wall's own `--record` can complete. Keep the linter and both baselines untouched — every red here was missing log data, never a false positive.

## 8. What I would tell the next lane, in three lines

1. Merge the floor, resolve derived pins to the floor side, commit, then let `rederive.py` re-derive at the clean tree.
2. Repair logs only, with the first-add author date as the `derived` opening anchor and `not_known` where the log never names a verb.
3. Add your own worklog before the final re-derive: it is a tip-audit consumer (152/102 → 153/103) and moves the sabotage input digest again; run the wall at the final commit and re-run `rederive.py` to confirm 0/4.

## 9. Honest numbers

- Merged floor before repair: §10 140 of 155 have a block, LOG 144 of 155 have the block, 4 unique tracked logs red, rc 1 — `evidenced` (`make log-lint` at `cb96ceac4`).
- After repair plus this log: §10 145 of 156, LOG 146 of 156, 0 red — `evidenced` (`make log-lint` at the final commit); 56 worklog/lane-start tests and 39 `harness/devx/tests` passed; `make check-sizes` 0 over budget (31 recorded debt); `make verify-static-changed BASE=origin/land/final5` green; seam check `no seam touches detected`.
- Census moved by this lane: merge/repair re-quote 152/102 (doc row `152 | 29 | 4 | 17 | 102`, sum 399), then this worklog moved tip-audit to 153/103 (doc row `153 | 29 | 4 | 17 | 103`, sum 400) — `evidenced` (`rederive.py` and `git diff`).
- Walls at the final commit: `rederive.py` refreshed 1 of 4 walls — sabotage green in 155.0 s (60/60 guards bit) recorded at `fccf1f29b`; parameter-proofs, parity and scenarios stayed current; every pin matches this tree — `evidenced` (`rederive.py` / `scripts/tip_stamps.json`). `make tip-audit ARGS=--require-tip`: 82/83 checks pass; the one red is the suite receipt stale (evidence/suite_green.json read at cf67759f20ad) — the lander's make land-suite, forbidden in a lane — `evidenced`.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the exact logs, pins, and followups; direct reads were faster.
- `make explain` — `not_used`: the linter printed each red with its fix.
- `make cost` — `not_used`: the only heavy command was the measured sabotage wall, whose seconds are in `scripts/tip_stamps.json`.
- `make verdict` — `not_run`: a lane hands off a branch; no merge decision.
- `make lanes` — `not_used`: single worktree `/tmp/wt-llp2`; no shared checkout edited.
