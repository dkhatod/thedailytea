# curated-desk-paper-truth-1-pass2 — work log

**Wall clock:** 2026-12-19T06:31:52-05:00 → 2026-12-19T07:33:12-05:00   **Commands:** 60+   **Guarded seconds:** unknown
**Tip at start:** 03e32b06a   **Tip at end:** final lane tree (this commit; report names sha)   **Files touched:** 17 (11 hand-touched + 6 derived)
**Stamp anchors:** worktree birth 06:31:52; lane-start 06:36:26; truth red log 06:52:47-06:53:54; truth green 06:54:56-06:56:41; rest pin 06:55:54-06:56:39; final logs 06:58:46-07:09:18; base checks 07:03:33-07:04:28.

## LOG

```jsonl
{"t": "2026-12-19T06:31:52-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-19T06:36:26-05:00", "stamp": "observed", "cmd": "make lane-start LANE=curated-desk-paper-truth-1-pass2", "exit": 0, "why": "initialise worklog"}
{"t": "2026-12-19T06:52:12-05:00", "stamp": "observed", "cmd": "compose_one room-wire-2026-12-02 via scripts/edition_reel/compose_days.py", "exit": 0, "why": "rest plate pin evidence (a4 p23 x=0 w=794; phone p45 x=0 w=389)"}
{"t": "2026-12-19T06:52:47-05:00", "stamp": "observed", "cmd": "pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 1, "why": "base land-79 red: fullstory-2026-11-16/a4 once.twice band,rundown (1 failed 2 passed 58.69 s; log 06:52:47 -> 06:53:54)"}
{"t": "2026-12-19T06:54:56-05:00", "stamp": "observed", "cmd": "pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 0, "why": "after restoring PrintedIds in pages/page_end.py: 3 passed 101.25 s (log 06:54:56 -> 06:56:41)"}
{"t": "2026-12-19T06:55:54-05:00", "stamp": "observed", "cmd": "pytest -q -p no:randomly backend/tests/test_curated_rest_plate_night.py --timeout=0", "exit": 0, "why": "new composed rest plate pin: 1 passed 41.45 s (log 06:55:54 -> 06:56:39)"}
{"t": "2026-12-19T06:58:46-05:00", "stamp": "observed", "cmd": "pytest owning groups on final tree", "exit": 0, "why": "final logs 06:58:46-06:59:41: restpin 1 passed 49.76 s; owning 35 passed 207.53 s; more 25 passed 187.76 s; restsheet 3 passed 179.10 s; deskflow owning 3 passed 623.57 s"}
{"t": "2026-12-19T06:58:47-05:00", "stamp": "observed", "cmd": "pytest -q -p no:randomly backend/tests/test_page_hashes.py backend/tests/test_curated_page_compositions.py --timeout=0", "exit": 1, "why": "4 failed 9 passed 135.11 s; 3 pre-existing on land-79 base, 1 inherited from pass1 Watching rule"}
{"t": "2026-12-19T07:03:33-05:00", "stamp": "observed", "cmd": "base worktree 03e32b06a page hash + composition checks", "exit": 1, "why": "page hash red 1.05 s same watching-11-15 paths; compositions 2 failed 1 passed 50.69 s (atelier spine green on base)"}
{"t": null, "stamp": "none", "cmd": "pytest mutations: desks.json claim removed; breather.bleeds False; breather plate None", "exit": 1, "why": "each mutation reddened its pin (0.11 s, 29.98 s, 27.43 s); restored"}
{"t": null, "stamp": "none", "cmd": "git commit wip(lane)", "exit": 0, "why": "code+doc commit 35c620b73 at 06:56:45"}
```

## 1. Where I started, and why there
Lane base land/land-79 @ 03e32b06a in /tmp/wt-deskt1p2 (corpus present). Read the brief, docs/harness/HEAD.md, pass1 brief and reviews/curated-desk-paper-truth-1.json, then the pass1 lane at 6432804a.

**Brief premise corrected at the top:** land-79 is NOT green on the exact GAP-71/72 truth pins. The new pin failed on base land-79 (1 failed, 2 passed, 58.69 s): fullstory-2026-11-16/a4 had once.twice item ff2666f9 in groups band,rundown. Root cause: lander reconcile commit 4397d7771 removed `PrintedIds.of_pages(paper.pages)` from pages/page_end.py (blocked = printed) that base-reds pass2 4915ecfc1 had; More then reprinted an item already drawn in a band. Restoring the two lines from 4915ecfc1 (import + blocked union) gave 3 passed 101.25 s; no other land-79 behavior reverted.

## 2. The recon that paid, and the recon that did not
Paid: blob comparison of every pass1 file against land-79 (git rev-parse rev:path): 21 pass1 code modules under backend/app/curated (22 files with desks.json): 14 byte-identical to land-79, 6 differ only by land-79 scaffolding renames/imports (desk_plan, composition, deskflow, form_compose, route_item_pages, section_exhibits), 1 path moved (flow/page_end.py -> flow/pages/page_end.py). 1 unique style change (desks.json Watching facts.episode claim). Dropped the 20 duplicated/older product copies; kept land-79's route_item_pages extra desk_id block and scaffolding paths; restored only the 2 PrintedIds lines in land-79 pages/page_end.py.
Paid: scanning real/nightly corpus with direct compose found room-wire-2026-12-02 rest page with an unprinted dominating still fc076b69 (plate); compose_one verified both frames (a4 p23 picture air:fc076b69 x=0 w=794 h=446; phone p45 x=0 w=389 h=219) in 45.43 s. This is the real composed integration pin.
Paid: base detached worktree 03e32b06a proved page_hashes watching-11-15 red pre-existing (1.05 s, same paths) and 2 of 3 composition failures pre-existing (both only_the_composed_desk_s_pages_move, 50.69 s); atelier spine passed on base.
Did not pay: trusting the brief's green base-reds assumption (cost one red truth run and diagnosis); 20 s timeout scans under load (most days timed out; direct compose took 14-34 s); assumed a measured overlay day would be needed — room-wire real day carries its own picture facts.

## 3. Decisions, and what decided them
- Drop duplicate ports, keep land-79: subject product diff is a re-port of base-reds already in land-79; only Watching claim (desks.json), Watching note (docs/decisions.md), corrected tests (desk_records, rest_sheet, new truth pins + rest plate pin), budgets land-79 lacks, and worklog/STATE are unique. Cost to reverse: one rebase.
- Restore PrintedIds in pages/page_end.py (2 lines): land-79 truth pin failed red before; restoring makes GAP-71/72 pins and desk_flow owning nodeids green. Cost: one revert.
- New composed rest pin in its own file test_curated_rest_plate_night.py (budget 58) on room-wire-2026-12-02; keep 1 Dec quote oracle in test_curated_rest_sheet.py and unit plate/bleed rules in test_curated_rest_plate.py. New file avoids raising the existing test_curated_rest_plate.py budget (93/93).
- Watching claim ordered facts.episode present first; desk_records oracle updated; Anime article card still routes Anime; mutation proves it.
- Corrected pass1 worklog timestamps/page 24/mutation 1.0/deskflow code-identical claim; pass2 STATE and report carry the same facts.

## 4. Dead ends, with their price
- Believed land-79 base-reds kept GAP-71/72 green per brief; measured once.twice on fullstory a4. Cost: one 58.69 s red + history read of 4397d7771.
- Believed a leftover git stash could test base files; git stash is shared across all worktrees in this repo and another lane's stash was popped onto this tree (book.py/memo.py conflict, untracked page_prefix.py). Recovered by git checkout HEAD and rm; the foreign stash remains intact at stash@{0}. Cost ~2 min; use a base worktree, never stash, in this repo.
- Believed page_hashes/page_compositions would be green owning checks; base proof shows 3 pre-existing land-79 reds, plus atelier spine red inherited from pass1 Watching rule (pass1 tree 6432804a also fails 25.17 s: the 薬 native title belongs to the episode now on Watching; anime show cards carry other natives). No oracle rewrite invented.

## 5. What I could not find
Why lander reconcile 4397d7771 removed PrintedIds from pages/page_end.py; no commit message or worklog names a motivating failure. A tool printing "which test failed before this reconcile edit" would have predicted the base-red GAP regression.
Which design should replace test_the_atelier_spine_prints_the_refetched_native_title under the accepted Watching-owns-episodes rule: Anime now owns 17 show cards whose cover plate prints 5 pictures and no entry words because show-card items have no Entry bodies; deciding whether the plate should fall back to item.native_title or the oracle should assert Watching is a product/design call outside this rebase brief.

## 6. Where I waited
- Shared machine load 16-30: direct compose 14-34 s; compose_one room-wire 45.43 s; rest pin 41.45/49.76 s; truth pins 101.25 s; rest sheet 179.10 s; owning group 207.53 s; more 187.76 s; deskflow owning nodeids 623.57 s; page hashes/compositions 135.11 s; base compositions 50.69 s.
- Detached base worktree creation ~2 s (coWorktree APFS copy).

## 7. What I would delete, and what I would keep
Delete: the pass1 duplicated port of 20 product modules that land-79 already had (done by dropping them from this branch). Keep: the new composed room-wire plate pin plus the 1 Dec quote oracle (each proves one rule on a real night), and land-79's scaffolding renames.

## 8. What I would tell the next lane, in three lines
1. land-79 @ 03e32b06a is not green on GAP-71/72 truth pins: restore PrintedIds in pages/page_end.py as done here before trusting base-reds green.
2. room-wire-2026-12-02 is the real corpus day whose rest builds PLATE and bleeds (a4 p23 x=0 w=794; phone p45 x=0 w=389); keep the 1 Dec quote oracle.
3. page_hashes watching-11-15 and both only_composed_desk_s_pages_move are red on base 03e32b06a; the atelier spine red is inherited from Watching owning the 薬 episode; do not use git stash in this shared repo.

## 9. Honest numbers
- Dedupe: pass1 changed 33 files vs d04faa03d; 21 product files under backend/app/curated (14 byte-identical to land-79, 6 import/scaffolding-only, 1 moved path page_end with 2-line PrintedIds restore); 0 product files taken wholesale; kept unique desks.json claim, decisions Watching note, desk_records/rest_sheet oracle updates, new truth test (adapted app.curated.probes import), missing budgets (reads 70, printed_policy 173, brief_stop 143, more_held 72, route_item_pages 183 for land-79 183-line module; lowered records 88->87 and rest_sheet 113->110; new rest pin budget 58), corrected pass1 worklog.
- GAP-71/72: truth pins red 1 failed 2 passed 58.69 s on land-79 -> restored page_end PrintedIds -> 3 passed 101.25 s; desk_flow owning nodeids 3 passed 623.57 s; more 25 passed 187.76 s.
- Watching: owning group 35 passed 207.53 s (includes watching aired + anime route + desk_records + desk_room); mutation desks.json episode claim removed reds desk_records 0.11 s with anime != watching; restored.
- Rest pins: restsheet 3 passed 179.10 s; rest pin 1 passed 49.76 s; mutation bleeds->False reds x=74 != 0 (29.98 s); mutation plate=None reds StopIteration (27.43 s); restored pass.
- Page hashes/compositions: 4 failed 9 passed 135.11 s; base worktree proves page_hash and both only_composed failures pre-existing (1.05 s, 50.69 s); atelier spine inherited from pass1 tree 25.17 s; no oracle change invented.
- Corrections: pass1 worklog wall clock 03:08:33 -> 04:37:22 with file-mtime anchors and honest null/none LOG rows; page 24 not 23; mutation 1.0 != 9.25 not 0.0; deskflow run code-identical from f95cd2313, ec0661d18 postdates it.
- D149 was already on land-79 (desk_room 9.25 + why marker, decisions record); not changed, no mutation needed.
- Checks: verify-static-changed BASE=03e32b06a green for 6 changed python files (after fixing import order in the truth pin and wrapping two >100-col test lines; first run red 9.02 s); static_delta --base 03e32b06a PASS (0 introduced/pre-existing/fixed); check_sizes --changed 03e32b06a 0 over; seam gate passed (executed 2 curated seam checks); check_comments --changed 03e32b06a 0 unmarked; context_map --check green after last write; rederive every pin matches this tree after route_item_pages budget correction 173->183 (first clean run refused: merged 183 exceeds 173); log-lint 0 red; tip_audit 97/98 with only lander suite receipt red and 0/4 walls stale on the clean final tree; rederive clean with 0 of 4 walls to re-read. verify-changed NOT run: shared load 16-30 and owning selections already measured 100-600 s directly; recorded as honest gap, not claimed green.

## 10. Tools I did not use, and why
- make find — not_used (named paths and rg/git grep directly)
- make explain — not_used (read gates and brief directly)
- make cost — not_used (compose timings measured directly, runs bounded in background)
- make verdict — not_used (owning tests and checks run directly)
- make lanes — not_used (single lane worktree; no claimed-file check needed)
