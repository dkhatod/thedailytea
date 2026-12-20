# curated-band-gap-fill-1-pass2 — work log

## LOG
- Start: base lane/curated-band-gap-fill-1 @ 8b1dc68e7; skip OptMem; corpus present; worktree /tmp/wt-bg1p2.
- Blocker root cause: subject station phone produced 43 pages, total slack 2988, new p38 slack 605, arrangement flip news@briefing_lead -> news@crowned_cast. Walk ranks showed briefing_lead incumbent rank (pass 0.2778, -cast -0.0556) and crown trial news@crowned_cast rank (pass 0.2632, cast 0) clearing its cast page; candidate_walk.crown_one_page accepted it without ADR-0088 amendment 05's rank guard. Product fix in backend/app/curated/flow/candidate_walk.py: crown_one_page floor_rank guard (cast penalty falls, pass share does not, trial_rank > floor_rank), passed candidate_rank from crowns.
- After guard: station phone 41 pages, total slack 2657 <= base 2718, max slack 596 <= 600, p9 band fc51940c slack 18 'From More · 1', p23 band f3cce6b3 slack 18, a4 p11 2-story band slack 18, once 0, 39 items printed, 0 lost, 2 moved More->band.
- Followup 1: band_rows.restate_more brings More head figure (9->7 items from 3 sources and 1 desk), desk/source counts (7, MATT_D 3->2, DARRYL 3->2, zero groups removed), front/contents 7 in More, row numbering 01..07, fit.more_last_page rows 5/2, slack_px 138/54 in line after strip.
- Followup 2: test_curated_desk_paper_truth now pytest.skips when corpus absent (NOT MEASURED), band predicate accepts preview:band:, band:, preview:band-rows: (also fixtures _bands), asserts both withheld and warm all-pictures production passes; added More restatement test.
- Mutation proofs: (A) disable crown floor_rank guard -> phone station test fails len(pages) 43 != 41; restored. (B) restate_more early return -> More restatement test fails fit.more_last_page rows; restored. Red-first: at 8b1dc68e7 the headline was 43 pages (reproduced probe) before fix.
- Followups 3/4: prior lane worklog corrected to tip 8b1dc68e7 and 6 pages/night lane-caused moves; trial-merge + one-writer/duplicate-writer notes recorded; pass2 owns followups on 8b1dc68e7.
- Checks: page_hashes --write (4/6 moved, written); page_compositions_baseline --write via scripts/page_compositions_baseline.py (8 pages/night moved vs 8b1dc68e7: 12-01 contents#1/news#1/body#16/body#17; 11-30 contents#1/news#1/body#17/body#18; one tracked writer only); rederive pins match; static_delta BASE=8b1dc68e7 PASS 0/0/0; check_sizes --changed 0 over (page_end 699/700), comments 0 unmarked; owning tests: 3 passed (two new station pins + band rows test).

## Ambition and reframe
- **Altitude:** the outcome is not just a green p9 pin; the paper's page-end band must fill the gap without buying a worse paper elsewhere, and More must tell the truth after its row is taken. Restoring the ADR crown rank guard keeps the band's gain (p9 344 -> 18 px) while the station's arrangement/pagination stays at 41 pages, total slack 2657 <= base 2718, no page >600; More's head, contents, source counts, numbering, fit rows and slack all follow the strip.
- **Depth:** reproduced both station passes (warm 39-page and withheld 41-page), instrumented the walk ranks per candidate, traced the flip to the missing floor_rank comparison, and verified the post-strip More primitive layout (7 rows, 3 sources, 1 desk, 01..07, fit 5/2, slack 138/54) from the composed bundle rather than trusting the plan.
- **Range:** applied the same discipline as the paper's other restatement passes (desk_more_count): one authority recomputes what the reader sees; no hiding the regression by widening the slack bound or filtering the test.

## Three lines for the next lane
- Crown trials must pass the ROOT rank guard; a clearing cast page alone is not acceptance.
- More strip restatement is in band_rows.restate_more called from page_end; update counts/numbering/fit/slack together.
- Station pin covers both production passes and broad band families; baseline writer is scripts/page_compositions_baseline.py only.
