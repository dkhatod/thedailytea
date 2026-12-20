# curated-band-gap-fill-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-19T19:20:19-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-band-gap-fill-1-pass2 /tmp/wt-bg1p2 lane/curated-band-gap-fill-1", "exit": 0, "why": "worktree at base 8b1dc68e7"}
{"t": null, "stamp": "none", "cmd": "fullstory-2026-11-16 station phone probe at 8b1dc68e7", "exit": 0, "why": "reproduced 43 pages, total slack 2988, p38 slack 605, arrangement news@crowned_cast"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_desk_paper_truth.py", "exit": 0, "why": "station/More pins green after guard and restatement"}
{"t": null, "stamp": "none", "cmd": "mutation A: disable candidate_walk crown floor_rank guard", "exit": 1, "why": "phone pin failed 43 != 41; restored"}
{"t": null, "stamp": "none", "cmd": "mutation B: band_rows.restate_more early return", "exit": 1, "why": "More restatement pin failed fit.more_last_page rows; restored"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --write && --check", "exit": 0, "why": "4 of 6 frames moved; 6 of 6 match"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_compositions_baseline.py --write && --check", "exit": 0, "why": "4 pages per night x 2 nights = 8 total moved; 2 nights match"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py at ed879cdad", "exit": 0, "why": "wrote 2 stale wall stamps and left the tree dirty; pass3 refresh owed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py at ed879cdad", "exit": 1, "why": "97/100, 3 red, 2 of 4 walls STALE (parameter-proofs, scenarios) plus stale lander suite receipt"}
```

**Pass3 repair note:** this block was repaired in lane/curated-band-gap-fill-1-pass3 from the pass2 record above and reviews/curated-band-gap-fill-1-pass2.json; the opening row uses the pass2 commit time observed from git history and the remaining timestamps were not observed and are stamped `none`.

- Start: base lane/curated-band-gap-fill-1 @ 8b1dc68e7; skip OptMem; corpus present; worktree /tmp/wt-bg1p2.
- Blocker root cause: subject station phone produced 43 pages, total slack 2988, new p38 slack 605, arrangement flip news@briefing_lead -> news@crowned_cast. Walk ranks showed briefing_lead incumbent rank (pass 0.2778, -cast -0.0556) and crown trial news@crowned_cast rank (pass 0.2632, cast 0) clearing its cast page; candidate_walk.crown_one_page accepted it without ADR-0088 amendment 05's rank guard. Product fix in backend/app/curated/flow/candidate_walk.py: crown_one_page floor_rank guard (cast penalty falls, pass share does not, trial_rank > floor_rank), passed candidate_rank from crowns.
- After guard: station phone 41 pages, total slack 2657 <= base 2718, max slack 596 <= 600, p9 band fc51940c slack 18 'From More · 1', p23 band f3cce6b3 slack 18, a4 p11 2-story band slack 18, once 0, 39 items printed, 0 lost, 2 moved More->band.
- Followup 1: band_rows.restate_more brings More head figure (9->7 items from 3 sources and 1 desk), desk/source counts (7, MATT_D 3->2, DARRYL 3->2, zero groups removed), front/contents 7 in More, row numbering 01..07, fit.more_last_page rows 5/2, slack_px 138/54 in line after strip.
- Followup 2: test_curated_desk_paper_truth now pytest.skips when corpus absent (NOT MEASURED), band predicate accepts preview:band:, band:, preview:band-rows: (also fixtures _bands), asserts both withheld and warm all-pictures production passes; added More restatement test.
- Mutation proofs: (A) disable crown floor_rank guard -> phone station test fails len(pages) 43 != 41; restored. (B) restate_more early return -> More restatement test fails fit.more_last_page rows; restored. Red-first: at 8b1dc68e7 the headline was 43 pages (reproduced probe) before fix.
- Followups 3/4: prior lane worklog corrected to tip 8b1dc68e7 and 6 pages/night lane-caused moves; trial-merge + one-writer/duplicate-writer notes recorded; pass2 owns followups on 8b1dc68e7.
- Checks: page_hashes --write (4/6 moved: nopictures a4/phone, watching a4/phone; quiet unchanged; written); page_compositions_baseline --write via scripts/page_compositions_baseline.py (measured move 4 pages per night x 2 nights = 8 total vs 8b1dc68e7: 12-01 contents#1/news#1/body#16/body#17; 11-30 contents#1/news#1/body#17/body#18; one tracked writer only); static_delta BASE=8b1dc68e7 PASS 0/0/0; check_sizes --changed 0 over (page_end 699/700), comments 0 unmarked; owning tests: 3 passed (two new station pins + band rows test). **NOT MEASURED / gap (pass3 record):** pass2 did not run make verify-changed, verify-fast, verify-full or land-suite; it ran only the 3 band pin tests and omitted the pre-existing crown/walk-reuse tests (red at ed879cdad); rederive at ed879cdad did not leave a clean 0/4-wall tree — tip_audit was 97/100 with 3 red (stale lander suite receipt plus STALE parameter-proofs and scenarios certificates) and the dirty scripts/tip_stamps.json refresh was reverted without a stamp commit; pass3 owns the wall refresh and the guard reconciliation.

## Ambition and reframe
- **Altitude:** the outcome is not just a green p9 pin; the paper's page-end band must fill the gap without buying a worse paper elsewhere, and More must tell the truth after its row is taken. Restoring the ADR crown rank guard keeps the band's gain (p9 344 -> 18 px) while the station's arrangement/pagination stays at 41 pages, total slack 2657 <= base 2718, no page >600; More's head, contents, source counts, numbering, fit rows and slack all follow the strip.
- **Depth:** reproduced both station passes (warm 39-page and withheld 41-page), instrumented the walk ranks per candidate, traced the flip to the missing floor_rank comparison, and verified the post-strip More primitive layout (7 rows, 3 sources, 1 desk, 01..07, fit 5/2, slack 138/54) from the composed bundle rather than trusting the plan.
- **Range:** applied the same discipline as the paper's other restatement passes (desk_more_count): one authority recomputes what the reader sees; no hiding the regression by widening the slack bound or filtering the test.

## Three lines for the next lane
- The reconciled crown guard rejects a trial that lowers the pass share or raises the cast charge; cost and clarity below the floor may pay (owner ruling 19 November, c6006dd9; pass3).
- More strip restatement is in band_rows.restate_more called from page_end; update counts/numbering/fit/slack together.
- Station pin covers both production passes and broad band families; baseline writer is scripts/page_compositions_baseline.py only.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named files and symbols directly)
- `make explain` — not_used (the brief and docstrings owned the gate contracts)
- `make cost` — not_used (the station compose and 3 pin tests ran in 6-25 s)
- `make verdict` — not_used (no merge/land; lander folds after review)
- `make lanes` — not_used (single lane worktree)
