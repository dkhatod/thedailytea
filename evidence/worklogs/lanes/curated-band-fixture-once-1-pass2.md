# curated-band-fixture-once-1-pass2 — work log

**Wall clock:** 2026-12-19T12:00:36-05:00 → ~12:15-05:00 (~15 min)   **Commands:** 12 named   **Guarded seconds:** ~55 s checks + 12 s scenarios/walls
**Tip at start:** b47e3955e   **Tip at end:** final lane tree (this commit; report names sha)   **Files touched:** 5 (parent worklog + this worklog + STATE + evidence/context-map.json + scripts/tip_stamps.json)
**Parent lane commits (8):** 17767ff29, b953140a6, 7e1cdf0ab, f63b20772, e5415d81e, d11983150, 08f5e9d39, b47e3955e

## LOG

```jsonl
{"t": "2026-12-19T12:00:36-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~11:57", "stamp": "derived", "cmd": "git coworktree add -b lane/curated-band-fixture-once-1-pass2 /tmp/wt-band1p2 lane/curated-band-fixture-once-1", "exit": 0, "why": "created pass2 worktree at base b47e3955e; read brief, be-ambitious and reframe skills, review followup"}
{"t": "2026-12-19T17:03:23Z", "stamp": "observed", "cmd": "make log-lint", "exit": 0, "why": "LOG + §10: 0 red enforced logs (252 tracked; 254 LOG blocks)"}
{"t": "2026-12-19T17:03:24Z", "stamp": "observed", "cmd": "make check-sizes-changed BASE=b47e3955e", "exit": 0, "why": "green (vacuous: nothing changed) because docs-only diff has 0 python files"}
{"t": "2026-12-19T17:03:25Z", "stamp": "observed", "cmd": "uv run python scripts/check_comments.py --changed b47e3955e", "exit": 0, "why": "comments: 0 unmarked comments added since b47e3955e"}
{"t": "2026-12-19T17:03:26Z", "stamp": "observed", "cmd": "make verify-static-delta BASE=b47e3955e", "exit": 0, "why": "static_delta PASS: 0 introduced, 0 pre-existing, 0 fixed (ruff/format/pyrefly/sizes)"}
{"t": "2026-12-19T17:03:35Z", "stamp": "observed", "cmd": "make check-sizes", "exit": 0, "why": "2267 files, 1507 budgets, 0 over budget, 29 over ceiling recorded debt"}
{"t": "2026-12-19T17:04:26Z", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "first run at 9108cc68c (later reset after owner correction): every pin matches; walls-refresh 1 of 4 (scenarios) green in 6.0s"}
{"t": "2026-12-19T17:06:40Z", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean tree at c81425fe5: walls-refresh 1 of 4 scenarios green in 5.8s (49 cases), done every pin matches"}
{"t": "2026-12-19T17:07:29Z", "stamp": "observed", "cmd": "make verify-static-changed BASE=b47e3955e", "exit": 2, "why": "docs-only 0 python arm; red at context-map STALE only because context-map is written LAST after final worklog/STATE commit"}
{"t": "2026-12-19T17:07:30Z", "stamp": "observed", "cmd": "make tip-audit", "exit": 2, "why": "97/98 checks pass, 1 red = suite receipt stale only, 0 of 4 wall(s) STALE, tree clean at 1b7b0f7d4"}
{"t": "2026-12-19T17:08:49Z", "stamp": "observed", "cmd": "make verify-static-changed BASE=b47e3955e", "exit": 0, "why": "after context-map --write: doc sweeps green · 0 python file(s) selected, so no linter ran; context-map green; import-contracts skipped (0 files changed)"}
{"t": "2026-12-19T17:08:57Z", "stamp": "observed", "cmd": "uv run python scripts/context_map.py --check", "exit": 0, "why": "context-map: green — context-map.json matches this tree (written LAST after worklog/STATE edits)"}
```

## 1. Where I started, and why there
Read the pass2 brief, docs/harness/HEAD.md, docs/harness/WORKLOG.md, review brief review-curated-band-fixture-once-1.md, briefs/curated-band-fixture-once-1.md, the lane worklog/STATE on lane/curated-band-fixture-once-1 @ b47e3955e, be-ambitious and reframe skills. Confirmed the parent worklog already has its `## Ambition and reframe` section (lines 84-95, fixture observability / unprinted-offer seam; Altitude/Depth/Range) and it stays intact. Review followup is metadata precision only: `Tip at end` placeholder "see final sha below" → `b47e3955e3d8f7236b8f2ed6f0be96b95520f8df`; Files touched 5-item description → actual 12-file diff (3 tests/fixtures + STATE + worklog + 7 derived); record the 8 parent commits. Docs/worklog only; no test or product logic changed.

## 2. The recon that paid, and the recon that did not
- Paid: `git diff --stat 0d2fa215b..b47e3955e` showed 12 files = 3 tests/fixtures + STATE + worklog + 7 derived (context-map, report.md/html, concepts, size_budgets, test_check_sizes_write_tree pin, tip_stamps), confirming the metadata Files-touched list.
- Paid: `tip_audit.wall_paths` showed scenarios watches `evidence/worklogs/lanes/` (174 inputs), so any worklog edit moves the scenarios wall input and needs clean-tree scenarios refresh; parameter-proofs only if docs watched (docs/concepts.md).
- Paid: adding a tracked worklog changes `evidence/context-map.json` (702 docs, 549 orphans), so context-map must be written after the final worklog/STATE edit ("context-map LAST").
- Did not pay: re-running owning pytest groups — this pass touches no test/product logic and the parent lane's measurements are cited as historical, not re-claimed here.

## 3. Decisions, and what decided them
- Keep the parent worklog's `## Ambition and reframe` section byte-for-byte intact (lines 84-95); do not add a duplicate section or rewrite its meaning.
- Fix metadata only in `evidence/worklogs/lanes/curated-band-fixture-once-1.md`: `Tip at end` → `b47e3955e3d8f7236b8f2ed6f0be96b95520f8df`, Files touched → 12 (3 tests/fixtures + STATE + worklog + 7 derived), plus a Commits line naming the 8 parent commits 17767ff29…b47e3955e.
- Add this pass2 worklog with LOG, checks and review-followup note; update STATE; run clean-tree rederive to refresh the scenarios wall and commit derived stamps; write context-map LAST; no merge/push.

## 4. Dead ends, with their price
- Initially rewrote the parent `## Ambition and reframe` section to the brief's test-double wording; owner correction confirmed the existing section (fixture observability / unprinted-offer seam) must stay intact and the followup is metadata precision only. Reverted the rewrite (final diff of that file touches metadata lines only) at the cost of one reset and a second scenarios refresh.

## 5. What I could not find
Nothing unresolved for this docs fix. The original lane's open product question (whether unprinted ALSO/More-curated desk material should be offered) remains the owner's ruling, unchanged by pass2.

## 6. Where I waited
Capacity waits during lane-start while other lanes held CPU slots (observed by memguard message). No test/product compose waits in this pass; scenarios wall took 5.8-6.0 s per refresh.

## 7. What I would delete, and what I would keep
Delete the placeholder "see final sha below" habit; keep the tracked worklog's original Ambition/reframe section untouched and use metadata lines for the real sha/counts.

## 8. What I would tell the next lane, in three lines
1. Keep the existing `## Ambition and reframe` section intact; this followup is metadata precision only (real tip sha, 12-file Files touched, 8 commit shas).
2. A worklog edit moves the scenarios wall input because scenarios imports `evidence/worklogs/lanes/`; run clean-tree `rederive.py` / `make walls-refresh` and commit the stamp.
3. Write worklog/STATE edits first, commit, rederive committed pins/stamps, and write `context_map.py --write` LAST; finish with clean-tree checks.

## 9. Honest numbers
- Parent lane diff: 12 files (3 tests/fixtures + STATE + worklog + 7 derived), confirmed via `git diff --stat 0d2fa215b..b47e3955e`.
- Parent commits: 8 (17767ff29, b953140a6, 7e1cdf0ab, f63b20772, e5415d81e, d11983150, 08f5e9d39, b47e3955e).
- This pass: docs/worklog only; 0 test/product files changed; 5 files touched (2 worklogs + STATE + context-map + tip_stamps).

## Checks (docs-only)
- `verify-static-changed BASE=b47e3955e`: exit 0 docs-only arm — 0 python file(s) selected, linters not run (NOT MEASURED for linters); doc sweeps green, context-map green, import-contracts skipped (0 files changed). First run was red only at context-map STALE before the LAST write.
- `verify-static-delta BASE=b47e3955e`: PASS — 0 introduced, 0 pre-existing, 0 fixed (ruff/format/pyrefly/sizes).
- `check-sizes-changed BASE=b47e3955e`: exit 0 green (vacuous: nothing changed because docs-only); `make check-sizes`: 2267 files, 1507 budgets, 0 over budget, 29 over ceiling recorded debt.
- `check_comments.py --changed b47e3955e`: 0 unmarked comments added.
- `context_map.py --check`: green after LAST write (702 docs, 549 orphans; context-map.json matches tree).
- `rederive.py`: first at c81425fe5 refreshed scenarios (1 of 4 walls, green 49 cases in 5.8 s); final clean-tree run reports every pin matches this tree, 0 of 4 walls to re-read.
- `log-lint`: 0 red enforced logs (252 tracked; 254 LOG blocks, 0 carry only opening row).
- `tip-audit`: 97/98 checks pass, 1 red = stale lander suite receipt only, 0 of 4 wall(s) STALE, staleness checked, tree clean.
- No merge/push; review queued separately as `curated-band-fixture-once-1-pass2`.

## Ambition and reframe
The parent lane's `## Ambition and reframe` section (evidence/worklogs/lanes/curated-band-fixture-once-1.md lines 84-95) is kept intact and unchanged; pass2's own scope is docs-only metadata precision (review followup), not a new reframe claim.

## 10. Tools I did not use, and why
- `make explain`: `not_used` — brief named files/commands directly.
- `make cost`: `not_used` — docs-only, no heavy run.
- `make verdict`: `not_used` — no merge/land; lander folds after review.
- `make lanes`: `not_used` — single docs lane worktree.
