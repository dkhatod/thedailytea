# debt-desk-paper-truth-1 — work log

## LOG

```jsonl
{"t": "2026-12-20T11:56:56-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T12:00:23-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 1, "why": "base red corpus-present: 2 failed 3 passed 177.75s; fullstory phone pages 39 vs 41 and More slack [90,54] vs [138,54]; More count assertions 7 pass"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py -k 'fullstory_phone_gap or stripped_more' --timeout=0", "exit": 1, "why": "targeted red: 2 failed 3 deselected 6.24s; failure lines len(pages) 39 != 41 and slack_px [90,54] != [138,54]"}
{"t": "2026-12-20T12:00:24-05:00", "stamp": "observed", "cmd": "uv run python /private/tmp/debt2_diag.py", "exit": 0, "why": "independent composed-paper facts: phone 39p slack 1821 max 309 band p9/p9 slack18; warm 39p band p9/p27; a4 21p slack 532 band p11; More 7 rows numbers 01..07 head 7 items contents 7 in More"}
{"t": "2026-12-20T12:01:04-05:00", "stamp": "observed", "cmd": "uv run python /private/tmp/debt2_diag2.py", "exit": 0, "why": "band findings: p23 hole 0.323 refused no_line_fits/stories_taken; warm p27 second band chosen"}
{"t": "2026-12-20T12:02:06-05:00", "stamp": "observed", "cmd": "uv run python /private/tmp/debt2_diag3.py", "exit": 0, "why": "contract checks pass: once phone/warm/wide empty; printed 39; band&more empty; band refs point to p9; chosen name news@briefing_lead; no desk_crowned"}
{"t": "2026-12-20T12:02:57-05:00", "stamp": "observed", "cmd": "edit backend/tests/test_curated_desk_paper_truth.py", "exit": 0, "why": "update stale layout pins to measured truth and bind head/counts/contents to len(rows) while pinning 7"}
{"t": "2026-12-20T12:05:47-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 0, "why": "green corpus-present: 5 passed 160.50s"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=/private/tmp/no-such-corpus uv run pytest -q -p no:randomly backend/tests/test_curated_desk_paper_truth.py --timeout=0", "exit": 0, "why": "corpus-absent: 1 passed 4 skipped 0.37s (guards skip 4 corpus pins; fixture test passes)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base c95b48ba5 && uv run python scripts/check_comments.py --changed c95b48ba5", "exit": 0, "why": "sizes 0 over budget/ceiling; comments 0 unmarked added"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_truth.py backend/tests/test_curated_desk_more_restate.py backend/tests/test_curated_band_rows.py backend/tests/test_page_end_hole.py backend/tests/test_curated_more_live.py --timeout=0", "exit": 1, "why": "15 neighbor tests passed then test_curated_more_live module fixture timed out (0:10:00) composing the 30-day house snapshot; could_not_check, not an assertion failure"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly backend/tests/test_curated_desk_truth.py backend/tests/test_curated_desk_more_restate.py backend/tests/test_curated_band_rows.py backend/tests/test_page_end_hole.py --timeout=0", "exit": 0, "why": "neighbors green: 15 passed 133.04s (desk_truth 6, desk_more_restate 2, band_rows 1, page_end_hole 6)"}
```

**Wall clock:** 2026-12-20T11:56:56-05:00 → 2026-12-20T12:21:03-0500 (~32 min)   **Commands:** 25+   **Guarded seconds:** unknown
**Tip at start:** c95b48ba5   **Tip at end:** final lane tree (this commit; report names sha)   **Files touched:** 1 hand-touched + worklog + derived

## 1. Where I started, and why there

Started on base c95b48ba5 in /private/tmp/wt-debt2 (branch lane/debt-desk-paper-truth-1, made by git coworktree add from the clean base checkout). Read AGENTS.md, backend/AGENTS.md, AGENT-SKILLS.md, HANDOFF §§9/19/22/51/103/113/125/126/127, SWARM-BOARD, coverage pass2 worklog pre-existing note, test_curated_desk_paper_truth.py, test_curated_desk_truth.py, More/band product code and the real corpus fixture.

Brief premise corrected at the top: the known failure was described as "More 7 vs 6" on fullstory-2026-11-16 phone. At c95b48ba5 the corpus-present red is two stale layout pins: (1) test_the_fullstory_phone_gap_takes_its_band_from_more_and_strips_the_row fails at len(paper.pages) 39 vs 41; (2) test_the_stripped_more_page_restates_its_counts_numbering_fit_and_air fails at More slack [90,54] vs [138,54]. Every More count/numbering/head/contents/fit assertion in that test passes with 7 rows (pages 35/36 = 5+2). The old note "(More rows 6 vs expected 7)" is not reproducible at the final base.

## 2. The recon that paid, and the recon that did not

Paid: running the owning file corpus-present reproduced 2 failed 3 passed 177.75s, and targeted -k reproduced 2 failed 6.24s. Paid: an independent composed-paper probe printed phone 39 pages/slack 1821/max 309/band p9 slack18, warm 39 pages/band p9+p27, a4 21 pages/slack 532/band p11, More 7 rows/numbers 01..07/"7 items from 3 sources and 1 desk"/"7 in More". Paid: contract checks all passed (once phone/warm/wide empty, printed 39 identities, band&more disjoint, band ids absent from More rids/refs, refs point to the band page, chosen arrangement news@briefing_lead, no layout.desk_crowned). Paid: band findings explain p23 (130 px, hole share 0.323, rows/briefs refused no_line_fits, rationed stories_taken) and warm p27 (second band chosen). Did not pay: assuming the More count was wrong; it was right.

## 3. Decisions, and what decided them

- Test-only fix in backend/tests/test_curated_desk_paper_truth.py; no product code changed because current output satisfies every contract and existing coverage/once/More tests. Cost to reverse: one commit.
- Replace stale layout constants with measured current truth: phone pages 39, slack 1821 (still <= BASE_PHONE_SLACK 2718), max 309; p23 slack 130 and no band; a4 pages 21, slack 532, no page >600; More slack [90,54].
- Strengthen the count assertions: pin count == 7 once, then assert numbering range, head "7 items from 3 sources and 1 desk", desk counts and contents "7 in More" all derive from len(rows), so rows/furniture cannot drift apart silently.
- Keep every guard and contract assertion; no assertions deleted except replacing the obsolete p23-banded expectation with the measured no-band/slack pin plus recorded band refusal evidence in this log.

## 4. Dead ends, with their price

Believed the brief's More 7-vs-6 framing; cost ~1 diagnostic script run (~30 s) to see the real failure lines and that count assertions pass. Believed p23 should band from More; band findings print hole_share 0.323 with rows/briefs cause no_line_fits and ration stories_taken, so the old p23 pin is stale layout, not a missing band branch.

## 5. What I could not find

Which exact coverage-pass2 commit moved fullstory phone from 41 to 39 pages and reduced slack; the owning tests pin current output and coverage worklogs record the More pagination/back-stage rework, but no single commit message names this day's page count. A probe that prints test assertion source lines beside current page/More/slack facts would have made the stale-pin diagnosis immediate.

## 6. Where I waited

Owning file 177.75s red (first compose cache cold) and 160.50s green (direct-compose day tests dominate; station frames cached). Neighbor fast run 133.04s (test_curated_desk_truth.py::test_an_end_panel_does_not_land_before_more composes day-2026-11-30). Combined run with test_curated_more_live.py spent 10:00 in its module fixture composing the 30-day house snapshot and hit the global timeout; recorded could_not_check.

## 7. What I would delete, and what I would keep

Delete the stale exact slack/page pins as a class only when a contract assertion can carry the same proof; keep exact truth pins where they caught real layout drift, but derive furniture counts from printed rows. Keep the once/band-strip/printed-identity assertions.

## 8. What I would tell the next lane, in three lines

1. At c95b48ba5 fullstory phone More prints 7 rows (p35 5 + p36 2); the two reds are stale page/slack pins, not More row loss.
2. Compose fullstory-2026-11-16 station frames and read len(pages), sum/max slack, band pages and More slack before editing expectations.
3. Never update a pin without checking once(), printed 39, band&more disjoint and band refs; all pass on current output.

## 9. Honest numbers

- Base red corpus-present: 2 failed 3 passed 177.75s, evidenced /private/tmp/debt2-red-base.log (removed after recording).
- Targeted red: 2 failed 3 deselected 6.24s, evidenced command output (failure lines 39 vs 41; [90,54] vs [138,54]).
- Green corpus-present: 5 passed 160.50s, evidenced /private/tmp/debt2-green.log (removed after recording).
- Corpus-absent: 1 passed 4 skipped 0.37s, evidenced command output.
- Neighbors: 15 passed 133.04s (test_curated_desk_truth 6, desk_more_restate 2, band_rows 1, page_end_hole 6), evidenced /private/tmp/debt2-neighbors-fast.log (removed after recording); test_curated_more_live 2 slow tests could_not_check (10:00 global timeout in 30-day house fixture; no assertion failure).
- Sizes/comments: 0 over budget/ceiling, 0 unmarked comments added, evidenced command output.
- Perf before/after: no perf change (test-only; station bundles from cache, direct compose unchanged).
- Cleanup: removed /private/tmp/debt2_diag*.py and /private/tmp/debt2-*.log after recording; kept lane worktree for review/lander; no old worktrees/storage deleted.
- Report block: Reframe+Ambition — reframed the brief's "More 7 vs 6" into the real defect: stale exact layout pins after coverage pass2 back-stage/More rework while all product contracts pass; ambition stayed at making the test truthful and self-consistent (pin measured paper facts + bind counts to len(rows)), using Depth/outside judge (composed paper probe, existing once/coverage/More tests) and skipping Range/Speed. TDD red->green commands above (red 2 failed 3 passed exit1 -> green 5 passed exit0 same input). Friction: pre-existing failure note named More 7 vs 6 but actual red was page/slack pins -> cost ~30s extra diagnosis and nearly editing the wrong expectation -> smallest fix have station probes print assertion line + current page/More/slack facts. Limits: test-only change; no product/oracle code; no full suite or merge/push; exact layout pins remain day-specific; test_curated_more_live 2 slow tests could_not_check (house snapshot >600s).

## 10. Tools I did not use, and why

- `make explain`: `not_used` — read the brief, gates and code directly.
- `make cost`: `not_needed` — test-only change, timings measured directly.
- `make verdict`: `not_used` — focused owning/neighbor tests run directly.
- `make lanes`: `not_used` — single lane worktree; no shared checkout edits.
