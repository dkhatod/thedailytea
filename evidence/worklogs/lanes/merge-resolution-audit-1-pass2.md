# merge-resolution-audit-1-pass2 — work log

**Lane:** `lane/merge-resolution-audit-1-pass2` off `lane/merge-resolution-audit-1` @ 7e1623f90
**Files touched:** `scripts/merge_audit.py`, `scripts/tests/test_merge_resolution_audit.py`,
`docs/adr/0198-a-merge-resolution-is-audited-against-every-lane-it-lands.md`,
`docs/harness/LANDING.md`, `evidence/worklogs/lanes/merge-resolution-audit-1.md`, STATE.md,
this worklog (+ derived pins if rederive rewrites them).

## LOG

```jsonl
{"t": "2026-12-18T17:14:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/merge-resolution-audit-1-pass2 /tmp/wt-mra1p2 lane/merge-resolution-audit-1", "exit": 0, "why": "worktree at 7e1623f90"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 6462a4e --tip 9891e39 --root /tmp/mra1-sc3", "exit": 1, "why": "red before fix: DROPPED lane/a x.txt hunk 1"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 7254fef --tip 967727b --root /tmp/mra1-sc4", "exit": 1, "why": "red before fix: DROPPED lane/a f.txt hunk 1 — -two"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_merge_resolution_audit.py -q", "exit": 1, "why": "red-first: 3 failed (2 new + stale-format assertion), 13 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_merge_resolution_audit.py -q", "exit": 0, "why": "green after _outward + stale format: 16 passed in 9.97s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 3b048f13b --tip 8b4a44baa", "exit": 1, "why": "floor land-77: 20 lanes, 385 hunks, 44 findings (was 45), 2.51-2.74 s (3 runs)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/merge_audit.py --base 08386e4eb --tip 3b048f13b", "exit": 1, "why": "floor land-76: 19 lanes, 1879 hunks, 441 findings (was 443), 3.59-3.77 s (3 runs)"}
```

## 1. Where I started, and why there

At the blocker in `reviews/merge-resolution-audit-1.json`: `_outward` subtracted the lane's own
deleted files (`gone - lane_gone`) and removed lines from `removed`, and discarded its added
files/lines (`_back`, `_added`). Reproduced both scratch repos red before the fix:
`/tmp/mra1-sc3` → `DROPPED lane/a x.txt hunk 1`, `/tmp/mra1-sc4` → `DROPPED lane/a f.txt
hunk 1 — -two`. The fix is the exact symmetry the blocker prescribed: `back -= lane_back` and
`added[path] -= lane_added[path]`.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git show HEAD~1:scripts/merge_audit.py` into a temp script and diffing its output
  against the fixed script on both floor ranges. This is what found the brief's false premise.
- **Did not pay:** assuming the brief's "0 occurrences on the 45 land-77 findings" held; it costs
  one 3 s run to check and the first run disagreed (44 not 45).

## 3. The floor premise is false — measured

The brief (and review) said the fix changes 0 floor findings. Measured with both scripts on the
same shas and the same worktree:

- **land-77** `3b048f13b..8b4a44baa`: **45 → 44** findings, same 20 lanes, 385 hunks.
  - Suppressed: `lane/ci-green-after-land75-1 backend/app/curated/fanout.py hunk 3 — -``"""````
    at merge `e4fb8afe4`. The incoming lane's own diff added the closing `    """` of its new
    docstring (hunk 1) and the merged tree equals the incoming lane for that file (`diff(P2,M)`
    empty); the old audit matched the unrelated removed `"""` line by text.
  - Re-attributed (same count, later merge or different matching removed line): `looks.parity.test.ts`
    hunk 11 `b6018b642 → e4fb8afe4`, `tip_stamps.py` hunk 13 (line `-read:…` → `-continue` at
    `acf4e6333`), hunk 18 `acf4e6333 → 27f53f90c` (`+print(`), `test_workflow_eval.py`
    hunk 3 `33b1406d9 → f46acc343`; at the earlier merge the matching line was in that incoming
    lane's own added lines, so it is the lane's visible edit there.
  - Standing: `lane/ci-green-after-land76-1 scripts/tests/test_receipt_lane.py hunk 1 —
    +"    time.sleep(30)\n" (merge e4fb8afe4)`.
- **land-76** `08386e4eb..3b048f13b`: **443 → 441** findings, same 19 lanes, 1879 hunks.
  - Suppressed: `lane/s3-qualifications-test backend/app/api/v1/editions.py hunk 17` and
    `hunk 23`, both `-``)```` at merge `276d9ea81`; the incoming lane's own 27-hunk diff
    on that file added a line whose stripped form is `)` (52 added lines), so the `added` set
    matched the lane's own removed `)` lines. The 12 `compose.py` findings stand.

All changes are consequences of the prescribed subtraction, not a loosening: the contract says an
incoming lane's own added/removed lines are visible edits, and both suppressed findings were
line-text coincidences with the incoming lane's own additions. The line-based limitation is
already stated in ADR 0198 / LANDING.md.

## 4. Followups

- Timing prose: ADR 0198 §4, LANDING.md, the module docstring and the pass1 worklog now say
  ~3 s, measured **2.89 s** land-77 / **3.44 s** land-76 (review measurement; this lane's three
  warm runs: 2.51/2.67/2.74 s and 3.77/3.59/3.59 s). Findings counts in prose updated 45 → 44
  (and 443 → 441 on land-76). ADR §1 sentence now covers added/removed files and lines.
- Stale override: `', '.join(got.stale)` prints `lane/x nope.py` instead of
  `('lane/x nope.py',)`; asserted in `test_an_override_makes_a_deliberate_resolution_green_only_with_a_why`
  (exit 0 unchanged, not a red).

## 5. What I could not find

- Any existing test that pinned the stale-override output format; folded an assertion into the
  existing override test rather than adding a 17th test, so the suite grows 44 → 46 (two new
  tests).

## 6. Where I waited

- `scripts/tests/test_land_precheck.py` scratch-tree cases (~280 s whole file at pass 1); run in
  background while doing size/static checks.

## 7. What I would delete, and what I would keep

- Keep the red-first pairing of the two scratch shapes in the test file: they are the exact
  counterexamples to the old `_outward`, not implementation mirrors.
- `_outward`'s subtraction could be one loop over both line maps, but the explicit two loops match
  the existing `gone`/`removed` shape; no deletion worth the diff.

## 8. What I would tell the next lane, in three lines

- `_outward` subtracts the incoming lane's own **added files** from `back` and its **added lines**
  from `added`, symmetric with `gone`/`lane_removed`.
- Floor numbers after the fix are **44** (land-77) and **441** (land-76); do not "restore" 45/443.
- Timing is ~3 s (2.89 s land-77 / 3.44 s land-76), not 1.5 s.

## 9. Honest numbers

- Red before fix: 3 failed / 13 passed in 11.09 s (evidenced, command above).
- Green after fix: 16 passed in 9.97 s (evidenced).
- Floor re-measure: land-77 44 findings 2.51–2.74 s, land-76 441 findings 3.59–3.77 s (evidenced,
  three warm runs each).
- `check-sizes --changed 8b4a44baa`: 7 changed files, 0 over budget, `merge_audit.py` 671/700
  (evidenced).
- First two-file run (`test_merge_resolution_audit.py` + `test_land_precheck.py`): 45 passed,
  1 failed in 220.15 s — the failure was `test_a_diff_that_selects_this_file_skips_it_inside_the_precheck`
  because `scripts/scripts_inventory.json` still said 661 lines for `merge_audit.py`; `rederive.py`
  fixed it (661 -> 671). Re-run after rederive: **46 passed in 224.76 s** (wall 225.2 s, exit 0).
- `make verify-changed BASE=8b4a44baa`: green at 778b8320a — 371 passed, 0 failed, 1 skipped,
  static 12.4 s + tests 425.3 s = 440.8 s (30 of 880 test files selected; MEM cap default 4000,
  peak 1249 MB, no guard hit). The commits after it change only this worklog, STATE.md and
  evidence/context-map.json; static checks re-run green on that final tree.
- `static_delta --base 8b4a44baa`: PASS, 0 introduced, 11 pre-existing.
- `check_sizes.py --changed 8b4a44baa --base 8b4a44baa`: 7 changed files, 0 over budget/ceiling,
  `merge_audit.py` 671/700 (29 left).
- seam: `harness.py check --fail-on-seam --base 8b4a44baa` → no seam touches detected (exit 0).
- context-map: `context_map.py --write` → 669 docs, 517 orphans, 171 ADR orphans; `--check` green
  (committed after docs/worklog/STATE).
- rederive: `uv run python scripts/rederive.py` on clean tree at 778b8320a — scripts_inventory
  661 -> 671, walls parameter-proofs (66.9 s) + scenarios (8.2 s) re-read at c640becd5, report
  green, 0 of 4 walls to re-read at 778b8320a.
- tip-audit --require-tip: 91/92 pass, 1 red = suite receipt stale at this tree (the lander's
  receipt); 0 of 4 walls stale.
- log-lint: `worklog_lint.py --repo /tmp/wt-mra1p2` — 0 red (219 logs; pass2 LOG opens with
  `lane start`, §10 tools block present).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief named the two scripts and the review JSON).
- `make explain` — not_used (no gate red of mine to explain; seam printed only gated-doc note).
- `make cost` — not_needed (the only heavy run was pytest on the two test files, ~280 s known).
- `make verdict` — not_used (static_delta answered the introduced-failure question directly).
- `make lanes` — not_used (single lane in this worktree, no shared files).
- `make log-lint` — run on own worklog (see checks).

## 11. Handoff to the review lane

- Final tree: worklog + STATE commit on top of 778b8320a (code/docs/derived pins unchanged since
  verify-changed green); the review lane writes `reviews/merge-resolution-audit-1-pass2.json`.
- No merge, no push; the lander owns `make land-suite` receipt and the precheck.
