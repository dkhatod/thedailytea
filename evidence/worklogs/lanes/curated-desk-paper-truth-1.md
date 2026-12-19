# curated-desk-paper-truth-1 — work log

**Wall clock:** 2026-12-19T03:08:33-05:00 → 2026-12-19T04:37:22-05:00   **Commands:** 40+   **Guarded seconds:** unknown
**Stamp anchors:** worktree birth 03:08:33 (/tmp/wt-deskt1/.git); lane-start progress 04:22:45; rest log 04:15:46 → 04:24:00; deskflow log 04:15:43 → 04:34:43; red deskflow log 03:13:33 → 03:14:36; static-delta log 04:32:04 → 04:32:19; final verify log 04:37:02 → 04:37:22.
**Tip at start:** d04faa03d   **Tip at end:** final lane tree (this commit; report names sha)   **Files touched:** 35

## LOG

```jsonl
{"t": "2026-12-19T03:08:33-05:00", "stamp": "observed", "why": "lane start (worktree birth)"}
{"t": "2026-12-19T04:22:45-05:00", "stamp": "observed", "cmd": "make lane-start LANE=curated-desk-paper-truth-1", "exit": 0, "why": "initialise worklog (progress birth; work had started 03:08)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_watching_aired.py --timeout=0", "exit": 1, "why": "base red: 0 aired episodes on day-2026-12-01"}
{"t": "2026-12-19T04:15:46-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_rest_sheet.py --timeout=0", "exit": 0, "why": "rest oracle green 3 passed 231.57 s; log birth 04:15:46, mod 04:24:00"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 0, "why": "exact GAP-71/72 pins green"}
{"t": "2026-12-19T04:15:43-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4] ::test_a_captured_days_desks_print_in_order_and_every_item_once[phone] ::test_a_desk_paper_does_not_print_more_than_its_sitting[a4] --timeout=0", "exit": 0, "why": "deskflow owning nodeids 3 passed 876.74 s; log birth 04:15:43, mod 04:34:43"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_watching_aired.py backend/tests/test_curated_desk_records.py backend/tests/test_curated_anime_route.py backend/tests/test_curated_desk_room.py backend/tests/test_curated_more_title_handles.py --timeout=0", "exit": 0, "why": "owning fast group 35 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base d04faa03d", "exit": 0, "why": "0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed d04faa03d", "exit": 0, "why": "0 unmarked comments"}
{"t": "2026-12-19T04:32:47-05:00", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base d04faa03d", "exit": 0, "why": "seam gate passed; static-delta log 04:32:04 → 04:32:19, verify log 04:32:47 → 04:33:40"}
```

## 1. Where I started, and why there
Started from lane/curated-oracles-repin-1 @ d04faa03d in /tmp/wt-deskt1 (corpus present), after reading the brief, HEAD, audit clusters 3/16/17, GAP-71/72, pass2 brief and worklog. Base reds reproduced before edits: watching aired 0 of 6 episodes on day-2026-12-01; rest-sheet StopIteration on both 1 Dec tests; fullstory-2026-11-16 a4 once.missing 9 and live-2026-11-16 a4 once.missing 41/once.foreign 19/once.twice 2; live-2026-11-28-events a4 length.over_sitting 4073 words at stated 13.75 min, live-2026-11-28 3763 at 12.75 min (legacy 0).

## 2. The recon that paid, and the recon that did not
Paid: base-reds-curated-2/pass2 history already carried the product root causes for GAP-71/72 (printed seams counted preview/rids/forms, compose_recipe re-poured spent PageFillers, desk pricing demoted non-feature features to notice, briefing brief stop only counted rundown rows). Ported those fixes onto this base (and kept its template_offers wiring): exact fixtures then gave once [] for fullstory/live 11-16 a4/phone and over_sitting [] for both 11-28 days (extents read 22.0 / 21.0). Paid: desk_for ladder shows Watching's first matching claim wins, so adding facts.episode present ahead of kind==episode gives Watching the six aired episodes while Anime keeps the show cards; anime.grid still passes its poster-rung test. Paid: pre-d8a worktree @ 1b1fd36b5 fails test_the_plate_bleeds... with the same StopIteration (137.9 s), so the rest-sheet red is pre-existing, not d8a.
Did not pay: spending time on the rest plate itself; the accepted rule in flow/furniture/breather.py is "biggest still the paper has not printed yet, else the run's own quote", and on 1 Dec the run's only dominating still (ae884000) is printed with its card picture on page 24, so quote is correct.

## 3. Decisions, and what decided them
- GAP-71/72: port pass1+pass2 product logic (printed_policy, membership_once, brief_stop, contracts/reads, more_held, route_item_pages, band_pool, desk_ids, exhibit_guard, breather_sections) and keep d04faa03d's template_offers filler path. Cost to reverse: one commit.
- Watching aired: style-data fix (facts.episode present first on Watching), update desk_records oracle to watching episode / anime card; anime route unchanged. Recorded in docs/decisions.md.
- Rest sheet: oracle-only update per accepted rule with evidence (pre-d8a red, 1 Dec still printed); style-row test now uses the quote and test_curated_rest_plate keeps plate bleed/share unit proof. Recorded why in test.
- Desk pricing: D149 re-pin extent 1.0 -> 9.25 with why marker; added D149 dated record to docs/decisions.md.

## 4. Dead ends, with their price
- Believed watching aired was a component/route seeding bug in nightly capture; diagnosing showed nightly day has no source_desks and claim routing sent episodes to Anime via series_id specificity. Cost: ~10 min recon.
- Believed rest plate could be restored by changing printed_files; inspecting bundle showed the still is genuinely printed on page 24, contradicting the test's premise. Cost: ~15 min (includes two 60 s composes).
- First nohup launches died because setsid is absent on macOS; cost ~1 min, relaunched with nohup.
- First mutation sed pattern missed `.item`; re-ran with a clean desk_plan mutation (left_by_desk emptied) that failed the pin on assertion.

## 5. What I could not find
Why the 7 Dec rest-sheet test expected a plate on 1 Dec when today's accepted rule yields quote because ae884000's card prints its still: no historical commit message names that change; the likely cause is the story's card now printing its picture (page 24). A tool that printed "still X already on page N group/card" from breather would stop the hunt immediately.

## 6. Where I waited
- make lane-start waited 57 s on the shared CPU cap (parameter_proofs holders), 5/5 cores.
- test_curated_desk_flow owning nodeids: a4 ~3 min, phone ~3 min (composing all captured days; watchdog dumps are not failures).
- test_curated_rest_sheet: 3 composes, 231.6 s total; two oracle composes ~70 s each.
- test_curated_desk_paper_truth pins: 109.3 s.
- test_curated_desk_flow owning nodeids (once a4 + phone, sitting a4): 876.74 s, 3 passed (log /tmp/deskt1-deskflow-green.log, 04:15:43 → 04:34:43; red log /tmp/deskt1-red-deskflow.log 03:13:33 → 03:14:36).
- verify-static-changed BASE=d04faa03d: green for 26 files; static_delta PASS; rederive clean; context_map green; tip_audit 96/97 (only lander land-suite receipt red); log-lint 0 red.

## 7. What I would delete, and what I would keep
Delete: the stale 1 Dec plate assertion that assumed an unprinted still when the rule said otherwise. Keep: test_curated_rest_plate's unit proof of bleed/share, and the pass2 brief stop that keeps cut briefing stories reachable in More.

## 8. What I would tell the next lane, in three lines
1. On this base the pass1/pass2 curated fixes are not present; porting their product files (not their old template wiring) makes GAP-71/72 exact fixtures green.
2. Watching episode ownership is decided by the first matching claim row, not by route seeding; facts.episode present must precede kind==episode.
3. Rest-sheet 1 Dec is a quote under the accepted rule; do not chase a plate unless a dominating still is unprinted.

## 9. Honest numbers
- Product port + exact-fixture proof: red pre-port (9/41 missing, 4073/3763 over) -> green post-port (0 once, 0 over); evidenced by base/post scripts and f95cd2313.
- Rest sheet: 3 passed 231.57 s after oracle update; pre-d8a probe failed 137.93 s; evidenced by logs /tmp/deskt1-rest-green.log and command output.
- Watching/desk/anime/desk-room/more-title group: 35 passed 194.33 s; more.py 25 passed 5.74 s; watching red before fix 1 failed 6 passed, after 7 passed; evidenced.
- Mutation proofs: desk_plan left_by_desk emptied -> new More pin failed on assert (0.74 s); desk_plan notice pricing -> desk room pin failed 1.0 != 9.25 (0.23 s); desks.json episode claim removed -> desk claim pin failed anime != watching (0.22 s); brief_stop drop removed -> new More pin failed (0.33 s). Unevidenced: time saved by CPU cache.
- Deskflow owning nodeids green: 3 passed 876.74 s (a4 once, phone once, a4 sitting), evidenced /tmp/deskt1-deskflow-green.log (04:15:43 → 04:34:43). The run started before f95cd2313 committed and ended after ec0661d18; the backend is code-identical from f95cd2313 through the final 6432804a (no backend change in ec0661d18/6432804a, only docs/pins), so ec0661d18 postdates the run and is not the tree that ran it.

## 10. Tools I did not use, and why
- make find — not_used (used rg/grep directly for the specific files)
- make explain — not_used (read the gates and brief directly)
- make cost — not_needed (single-process pytest and compose runs bounded manually)
- make verdict — not_used (ran owning pytest groups and checks directly)
- make lanes — not_used (no other lane claimed the same files in this worktree)

## Corrections (pass2)
- Wall clock and LOG times corrected from file mtimes/commit times; commands without a stamp are null/none.
- 1 Dec dominating still ae884000 prints on page 24, not page 23.
- Restoring the old notice-pricing block reds the desk_room pin with 1.0 != 9.25, not 0.0 != 9.25.
- The deskflow run is code-identical to final from f95cd2313; ec0661d18 postdates it.
