# lane/curated-band-fixture-once-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T16:28:19Z", "stamp": "observed", "why": "lane start"}
{"t": "~15:55", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_edition_shape.py backend/tests/test_curated_band_pool.py", "exit": 1, "why": "baseline red before edit: 9 failed, 10 passed (edition_shape 7 failed, band_pool 2 failed)"}
{"t": "~16:08", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_edition_shape.py backend/tests/test_curated_band_pool.py", "exit": 0, "why": "after fixture/test update: 19 passed in 4.17 s"}
{"t": "~16:14", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_large_band.py backend/tests/test_page_end_side_picture.py backend/tests/test_page_end_hole.py backend/tests/test_curated_desk_paper_truth.py", "exit": 0, "why": "synthetic band tests + GAP-71/72 truth pins: 29 passed in 70.64 s"}
{"t": "~16:16", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_watching_aired.py backend/tests/test_curated_desk_flow.py::test_every_item_prints_once_and_no_item_is_foreign", "exit": 0, "why": "watching aired + desk-flow once neighbour: 8 passed in 8.77 s"}
{"t": "2026-12-19T16:25:12Z", "stamp": "observed", "why": "mutation proof: page_end band_for pool emptied -> 9 failed / 10 passed; restored 19 passed"}
{"t": "2026-12-19T16:36:06Z", "stamp": "observed", "cmd": "make verify-changed BASE=0d2fa215b", "exit": 0, "why": "32 passed, 0 failed, 0 skipped · 18 s tests + 13.4 s static; static-changed, static_delta PASS, sizes 0 over, comments 0 unmarked, seam none, context-map green, log-lint 0, tip-audit 97/98 red suite only 0/4 walls stale"}
```

**Wall clock:** ~15:50 → 16:40 (50 min)   **Commands:** 9 named   **Guarded seconds:** ~140 s pytest
**Tip at start:** 0d2fa215b   **Tip at end:** b47e3955e3d8f7236b8f2ed6f0be96b95520f8df   **Files touched:** 12 (3 tests/fixtures + STATE + this worklog + 7 derived: context-map, report.md/html, concepts, size_budgets, test_check_sizes_write_tree pin, tip_stamps)
**Commits (8):** 17767ff29, b953140a6, 7e1cdf0ab, f63b20772, e5415d81e, d11983150, 08f5e9d39, b47e3955e

## 1. Where I started, and why there
Read docs/harness/HEAD.md, AGENTS.md, curated-desk-paper-truth-1-pass2 review/brief, the two failing test files,
flow/pages/page_end.py, flow/printed.py, flow/more_entries.py, flow/deskflow.py and the synthetic band tests.
Baseline on the prescribed worktree: 9 failed, 10 passed in 4.41 s (edition_shape 7 failed, band_pool 2 failed).
No product code was edited.

## 2. The recon that paid, and the recon that did not
- Paid: decomposing `_with_spares` showed the `m*` spares became **pairings** of the News features (`plan.pairings` =
  [m0,m1], [m2]) and were printed as returned rows on News p8 plus More rids; after restoring
  `PrintedIds.of_pages` those ids are blocked, so the band pool is empty and every hole refuses `no_form_fits`/no_material.
- Paid: scanning all 14 real corpus days at 0d2fa215b found `unprinted_pool(plan) - PrintedIds.of_pages(paper.pages).ids` = 0
  on every day and bands = 0; in a valid composed desk paper every desk item prints (feature/row/pairing/coming), so a band
  needs a paper with genuinely unprinted candidate material.
- Paid: `page_end.fill_last_page` is one idempotent ladder (balance, coda, picture, band, air); calling it twice after an
  internal pass shrinks hole shares (0.252 → 0.115) and loses the band. The fixture therefore has to compose with the spare
  facts withheld and run the one ladder pass with the full plan/facts.
- Did not pay: trying to hide spares through More's cap/source rule or a feature-format desk; all valid desk categories still
  print (silently tested in probes, no committed change).

## 3. Decisions, and what decided them
- Fork A, tests-only, no product rewrite, no assertion weakening. New `_band_spares` owns the clean two-sentence spare facts;
  `_with_spares` uses it and still returns a real editor plan with real spare pairings.
- New `band_paper(style, plan, item_facts)` withholds only the `m*` ids from the compose facts (so desk rows/More rids
  never print them), monkeypatches `page_end.fill_last_page` to identity during compose, then invokes the real fill pass once
  with the full plan/facts. The helper asserts the spares are absent from `PrintedIds.of_pages`, `page.rids`, `page.feats`
  and every non-`preview:band:` primitive, so the fixture cannot silently drift back to printed spares.
- The two second-consumer fixtures gain two `band_spares(2)` items mapped to the essays desk and use `band_paper`; the
  existing band/ration/form/ladder assertions are unchanged.
- Spend: one helper module `backend/tests/curated_band_fixtures.py` (band_spares + band_paper, 54 lines) shared by both
  test files; test_curated_edition_shape.py stays under its recorded 710 budget (688 lines); reverse cost is deleting the
  helper and restoring the three compose calls.

## 4. Dead ends, with their price
- Believed a valid desk plan could hold unprinted desk offer material; all five desk formats print every item a valid desk
  owns (feature, rows, returned pairings, coming/end), so no valid fixture could leave it unprinted. Price: ~20 min of probes.
- Believed a second `fill_last_page` on a composed paper would fill the band; internal fill had already added coda/balance
  and reduced the hole below the family window. Price: one 4-second probe and the monkeypatched single-pass design.
- Believed the 29 cited synthetic nodes were one group; measured: large_band 12 + side_picture 8 + hole 6 = 26 synthetic,
  plus truth pins 3 = 29 passed in the combined run. Brief count is the combined count, not a missing file.

## 5. What I could not find
A valid composed desk paper (no test double, no withheld facts) whose `unprinted_pool` contains an unprinted id that
`desk_offer_ids` offers to a band. Every one of the 14 corpus days has zero such ids and zero bands at 0d2fa215b. If the owner
wants bands to draw on unprinted ALSO/More-curated desk material, that is a product seam (`desk_offer_ids` /`unprinted_pool`)
and a separate ruling; this lane deliberately did not change it.

## 6. Where I waited
No external wait; the corpus truth-pin compose in the 29-test group took 70.64 s wall; other runs were 4-9 s.

## 7. What I would delete, and what I would keep
Delete the old duplicate clean-sentence literal by keeping one `_band_spares` owner. Keep the synthetic page-end band tests
untouched: they remain the product-mechanics proof; this lane only fixes the integration fixture's once overlap.

## 8. What I would tell the next lane, in three lines
1. Spares in `_with_spares` become pairings and print as News returned rows + More rids; `PrintedIds.of_pages` blocks them.
2. Compose the fixture with `m*` facts withheld, then call `page_end.fill_last_page` once with full plan/facts; never call
   the ladder twice after a real compose.
3. Run the mutation by emptying `band_for`'s pool: exactly the same 9 nodes fail; restore gives 19 passed.

## 9. Honest numbers
- Baseline 9 failed / 10 passed (evidenced, 4.41 s) → post-edit 19 passed (evidenced, 4.17 s).
- Mutation `page_end.py:429 if False and ...` → 9 failed / 10 passed (evidenced, 4.24 s); restored 19 passed (4.12 s).
- Synthetic band + truth pins 26 + 3 = 29 passed (evidenced, 70.64 s); watching aired + desk-flow once 8 passed (8.77 s).
- Product observation: 14 corpus days, bands 0, unprinted eligible material 0 (evidenced by probe at base; no code change).
- Final checks: static_delta PASS 0/0/0; check_sizes 4 changed 0 over (band_pool 108/108, edition_shape 688/688, new helper 54/700); comments 0 unmarked; seam no seam touches; context_map green; rederive every pin matches (0/4 walls to re-read); log-lint 0; tip-audit 97/98 (only suite receipt stale; 0/4 walls stale; base 0d2fa215b measured 97/100 with 2 walls already stale before lane); verify-changed 32 passed / 0 failed / 0 skipped in 35.1 s.

## Ambition and reframe
- **Altitude:** beyond making 9 reds green, the outcome is that the band ladder still meets genuinely unprinted material while
  the once rule stays exact; the fixture now asserts its own spare-unprinted invariant and we measured the real-corpus
  consequence (0 bands/14 days) so the owner can rule on the product seam instead of mistaking a fixture green for coverage.
- **Depth:** traced the plan from editor pairings through deskflow returned rows, More rids, PrintedIds.of_pages and
  page_end's one-pass ladder, then proved the fixture bites by mutating the candidate pool, not by trusting the green.
- **Range:** borrowed the fixture-honesty notion from evidence discipline: a test may withhold inputs from the pour but must
  assert the withheld material is absent from every printed-id surface; the test now fails if that premise breaks.
- **Reframe term:** this is a **fixture observability / unprinted-offer seam** problem, not a band-selection bug: the rival
  shape was "product defect in band printing" (sign: a valid composed paper with an unprinted desk offer id); the measured
  sign (0/14 corpus days, every valid desk item printed) shows it is the fixture's offer source that was already printed.
  The next product question, if any, is whether unprinted ALSO/More-curated desk material should be offered at all.

## 10. Tools I did not use, and why
- `make explain`: `not_used` — brief named files and commands directly; no target lookup needed.
- `make cost`: `not_used` — no benchmark or hot-path change; tests-only fixture.
- `make verdict`: `not_used` — no merge/land; lander folds after review.
- `make lanes`: `not_used` — no lane registry decision in this worktree.
- none needed elsewhere: this change only touched two test files and lane state/worklog; product gates run directly.
