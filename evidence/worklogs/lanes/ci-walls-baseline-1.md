# ci-walls-baseline-1 — work log

Lane: ci-walls-baseline-1 (base 682f0295c) + pass2 closing the trial-merge blocker on
origin/land/final5 @ d07086b32 (59 sabotage anchors). Branch lane/ci-walls-baseline-1-pass2,
worktree /tmp/wt-cwb1p2. No merge, no push; never land-suite/verify-fast/verify-full.

## Root cause
CI `land-suite` red on `scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline`
at 682f0295c. The walls page is platform-independent; the pinned denominator was stale:
`evidence/projection/census.py` pinned `tip-audit checks: 70` while the clean tree's page ran
78 checks. The sabotage catalogue grew from 47 anchors at the pin commit (182e7cece) to 55 at the
base (8 `impact-deletion-*` rows added in merge 6f0f1c847). The page stayed 413 B, so the byte
assertion could not see the denominator move, and the old test only compared the page on a clean
tree: lane trees are dirty, the test skipped, and the first clean reader (CI) failed.

## Reproduction
- Clean worktree at 682f0295c: `scripts/view.py walls` -> `tip-audit: 78/78 check(s) pass ... 413 B`;
  census pin 70 -> `assert "tip-audit: 70/70 check(s) pass" in "tip-audit: 78/78 ..."`.
- Dirty tree: the old test skipped before the comparison, so the pin drift was invisible locally.

## Fix
- Lane commit 7a7235a4b: pin `tip-audit checks` 70 -> 78 in census.py, regenerate census.json,
  update docs/projection-layer-design.md §2 table + §7 row/note and the test docstring to 78 checks
  (55 anchors), re-read the sabotage wall (7a7235a4b, 55/55).
- Strengthened guard in `test_view.py`: parse the verdict line's total/stale/hand and assert
  `total == checks + stale + hand` on any tree (each non-ok wall adds one `sha` red in `certs`; the
  clean-tree count is `checks`); the clean-only byte/exit assertions skip only when the tree is
  dirty or a wall certificate is stale.
- Red-first + mutation: checked states clean 78=78+0+0, dirty 78=78+0+0, one stale 79=78+1+0,
  hand-signed 79=78+0+1, pin-commit 71=70+1+0, four stale 74=70+4; reverting the pin to 70 reds the
  guard on the dirty tree too (`the walls page runs 78 checks; the recorded pin is 70 ...`); the
  clean branch still compares count + 413 B + full_budget + 512 B.

## Trial merge (pass2, floor d07086b32)
- `git merge origin/land/final5` conflicted only in `scripts/tip_stamps.json` (both sides had a
  sabotage stamp); resolved by re-reading at the merged tree, not by picking a side.
- Merged clean tree page: `tip-audit: 82/82 check(s) pass ... 413 B` (82 = 59+18+2+1+1+1); the
  lane's pin 78 reds the guard (`assert 82 == 78`). Re-recorded `tip-audit checks` to 82 in
  census.py, regenerated census.json, updated §2 table (82 checks), §7 row (70/70 -> 78/78 ->
  82/82 at 59 anchors), §7 note (82 checks; 47 gave 70, 55 gave 78, 59 give 82) and the test
  docstring; wrapped the docstring to fit 100 cols.
- Re-ran `rederive.py` clean: pins matched, report updated (static delta 0 introduced), then
  `walls-refresh` re-read all four walls (sabotage, parameter-proofs, scenarios, parity) at the
  merged tree and recorded the stamps; final rederive clean reaches 0/4 stale.
- The floor moved twice while the lane ran: 18fa51fe7, then dc03238a2 (land-73-continue). Re-merged
  both; conflicts stayed in derived `census.json` / projection quotes and `scripts/tip_stamps.json`.
  Re-regenerated census at dc03238a2 (tip-audit 142 mentions / 92 records); the pin remained 82
  checks / 59 anchors. Re-read all four walls at 115f25663 (sabotage 59/59, proofs 17/17,
  scenarios 49, parity 76) and committed stamps 1a97aee2e; rederive clean 0/4 walls.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used: searched with grep directly.
- `make explain` — not_used: not needed for the walls pin.
- `make cost` — not_used: no cost question in this lane.
- `make verdict` — not_run: lane gates ran the individual checks; verdict is the merge gate.
- `make lanes` — not_used: lane records written directly under evidence/worklogs/lanes/.
- `verify-fast` — not_run: forbidden in a lane.
- `verify-full` — not_run: forbidden in a lane.
- `land-suite` — not_run: forbidden in a lane.
- `static_delta` — not_used: verify-static-changed / verify-changed cover the static check.

## LOG

```jsonl
{"t": "2026-12-17T19:50:04-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "scripts/view.py walls (clean merged tree d4b983a9f)", "exit": 1, "why": "81/86 check(s) pass, 5 red, 4/4 stale: total 86 = pin 82 + 4 stale"}
{"t": null, "stamp": "none", "cmd": "evidence/projection/census.py", "exit": 0, "why": "census.json regenerated with tip-audit checks 82"}
{"t": null, "stamp": "none", "cmd": "scripts/rederive.py", "exit": 0, "why": "pins matched, report updated, four walls re-read and stamps recorded"}
{"t": null, "stamp": "none", "cmd": "git merge origin/land/final5 (dc03238a2); census.py; rederive.py", "exit": 0, "why": "pin remained 82 checks / 59 anchors; walls re-read green at 115f25663; rederive 0/4 stale"}
```
