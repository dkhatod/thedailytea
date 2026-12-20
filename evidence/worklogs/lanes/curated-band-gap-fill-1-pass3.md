# curated-band-gap-fill-1-pass3 — work log

**Wall clock:** 2026-12-19T20:18:36-05:00 → 2026-12-19T20:40:00-05:00 (~21 min, open)   **Commands:** 18   **Guarded seconds:** owning tests 238 s + station rerun 6 s; walls refresh 42.8 s + 5.0 s; verify-static 4 s
**Tip at start:** ed879cdad   **Tip at end:** 50841a40e (code+stamp tree; this worklog/STATE/context-map commit follows)   **Files touched:** 12 code/docs/tests/record + derived stamps/inventory/context-map

## LOG

```jsonl
{"t": "2026-12-19T20:18:36-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-band-gap-fill-1-pass3 /tmp/wt-bg1p3 lane/curated-band-gap-fill-1-pass2", "exit": 0, "why": "worktree at base ed879cdad331947723be6cddbdd437b939ff381b"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost backend/tests/test_curated_walk_reuse.py::test_the_walk_composes_no_candidate_at_a_step_it_composed_already", "exit": 1, "why": "red-first at ed879cdad: 2 failed in 0.16 s"}
{"t": null, "stamp": "none", "cmd": "edit backend/app/curated/flow/candidate_walk.py crown_one_page floor_rank guard", "exit": 0, "why": "reconciled guard: pass share not fall, cast charge not rise; drop lexicographic trial_rank > floor_rank"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost backend/tests/test_curated_walk_reuse.py::test_the_walk_composes_no_candidate_at_a_step_it_composed_already", "exit": 0, "why": "green: 2 passed in 0.09 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_crown.py backend/tests/test_curated_walk_reuse.py backend/tests/test_curated_desk_paper_truth.py backend/tests/test_curated_budget.py backend/tests/test_curated_one_kind.py backend/tests/test_curated_cast.py", "exit": 1, "why": "27 passed, 2 xfailed, 1 failed in own new station assertion typo (layout.arrangement.chosen vs arrangement.chosen); fixed and reran station pin 1 passed 5.99 s"}
{"t": null, "stamp": "none", "cmd": "station probe fullstory-2026-11-16 phone/a4 withheld+warm at reconciled guard", "exit": 0, "why": "phone 41 pages slack 2657 max 596 p9/p23 band 18 arrangement news@briefing_lead; warm 39 pages; a4 22 pages slack 1304 max 816 p12 pre-existing p11 2-story band 18"}
{"t": null, "stamp": "none", "cmd": "mutation A: candidate_walk crown_one_page guard disabled (if False and floor_rank ...)", "exit": 1, "why": "station phone pin failed len(pages) 43 != 41; restored via git checkout"}
{"t": null, "stamp": "none", "cmd": "mutation B: cast comparison trial_rank[4] < floor_rank[4] -> <= floor_rank[4]", "exit": 1, "why": "walk_reuse pin failed CROWNED_CAST absent; restored via git checkout"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=ed879cdad", "exit": 0, "why": "green for 2 changed python files: 20 helper tests, ruff/format/pyrefly, doc checks, 0 errors (context-map written last)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base ed879cdad && uv run python scripts/check_sizes.py --changed ed879cdad && uv run python scripts/check_comments.py --changed ed879cdad", "exit": 0, "why": "static_delta PASS 0/0/0; sizes 2 changed 0 over; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base ed879cdad", "exit": 0, "why": "seam curated touched; lint-imports + book/compose_plans checks passed"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh on clean tree at b88ab47ba", "exit": 0, "why": "parameter-proofs green 42.8 s 17/17; scenarios green 5.0 s 49 cases; signed at b88ab47ba"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py at 8d7e62680", "exit": 1, "why": "97/98 checks pass; 1 red only stale lander suite receipt; 0 of 4 walls STALE; wall reads ok/parameter-proofs/ok/scenarios/ok/parity/ok/sabotage"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "first run updated scripts/scripts_inventory.json (drifted); committed 50841a40e; second run clean: every pin matches, 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red enforced tracked logs after pass2 LOG/§10 repair and pass3 log"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_crown.py backend/tests/test_curated_walk_reuse.py backend/tests/test_curated_desk_paper_truth.py backend/tests/test_curated_budget.py backend/tests/test_curated_one_kind.py backend/tests/test_curated_cast.py backend/tests/test_curated_band_rows.py backend/tests/test_curated_band_pool.py", "exit": 0, "why": "final owning group: 33 passed, 2 xfailed in 140.03 s"}
```

## 1. Where I started, and why there

Read the pass3 brief, reviews/curated-band-gap-fill-1-pass2.json, pass2 brief/worklog/STATE, ADR-0088 amendments 05/38/39, `test_curated_crown.py`, `test_curated_walk_reuse.py`, `candidate_walk.py::crown_one_page`, `settle/arrange.py::walked`, `critic/rhythm.py::score`, `band_rows.py`, the station knobs, `scripts/tip_audit.py`, `scripts/tip_stamps.py`, `scripts/rederive.py`, and `scripts/tip_inputs.py`. The brief's premise was confirmed: the two pre-existing crown/walk-reuse tests are red at ed879cdad and green at base 8b1dc68e7; tip_audit was 97/100 with 2 stale walls and the lander suite red.

## 2. The recon that paid, and the recon that did not

- Paid: the contradiction is tracked in one commit (e9bf68e99): `test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost` quotes the owner's 19 November floor ruling (capture c6006dd9) and expects the p11 trade kept at higher cost/lower clarity; ADR-0088 am05's draft wording said strict lexicographic `trial_rank > floor_rank` and p11 refused, while the code/docstring at r10 implemented no guard. Reading the test JSON + git history avoided inventing a third ruling.
- Paid: `CastJudge` in test_curated_walk_reuse returns the same rank (pass 0.5, cast -1.0) for equal and crowned papers; only `cast_pages` clears. The judged cast pages already strictly shrink before the guard, so a non-rising cast charge (`>= floor_rank[4]`) handles the synthetic judge without weakening the production rhythm judge (whose cast penalty is derived from cast pages).
- Paid: station probe on the production cached_compose (withheld + warm, phone + a4) gave exact numbers to pin: phone 41 pages, slack 2657, max 596, p9 band fc51940c slack 18, p23 band f3cce6b3 slack 18, 39 printed ids, arrangement news@briefing_lead, no crown; warm phone 39 pages, slack 2119, max 596; a4 withheld 22 pages, slack 1304, max 816 at p12 (pre-existing > 600), p11 2-story band (edfa6821, f3cce6b3) slack 18.
- Paid: `make walls-refresh` is the owned verb; it refused on a dirty tree, so the tree was kept clean and stamps committed (8d7e62680).
- Did not pay: a full 6-file owning run before fixing the assertion string in my own new station assertion cost 238 s once and forced a targeted rerun; the code under test was unchanged.

## 3. Decisions, and what decided them

- **Guard reconciliation (product).** Keep the owner's floor ruling without buying it with a passing spread: require the trial clears the judged cast page (already), the cast charge does not rise (`trial_rank[4] >= floor_rank[4]`), and the pass share does not fall (`trial_rank[0] >= floor_rank[0]`). Drop `trial_rank > floor_rank`: it refused the p11 trade at higher cost/clarity (test docstring owner ruling) and was never implemented. This rejects the station's `news@crowned_cast` trial (pass share 0.2778 -> 0.2632) and keeps the 41-page / 2657-slack paper.
- **Docs reconciled rather than silently weakened.** ADR-0088 amendment 05, docs/curated-edition-design.md and docs/decisions.md now state the reconciled rule, quote the tracked ruling, and name the earlier strict-rank wording as drafted from dk0418/superseded. No test was weakened: test_curated_crown and test_curated_walk_reuse are unchanged and green.
- **Station pin strengthened.** Pinned exact slack 2657, max 596, p9/p23 band slack 18, arrangement news@briefing_lead (no crowned_cast, no crown finding), 39 printed items, a4 22 pages / 1304 / p12 816 / p11 2-story band 18.
- **Wall refresh without hand edits.** `make walls-refresh` ran parameter-proofs (17/17, 42.8 s) and scenarios (49 cases, 5.0 s) and signed both at b88ab47ba; the stamp commit is 8d7e62680; rederive then reported 0 of 4 stale.
- **Honest records.** Corrected pass2 log baseline wording to 4 pages per night x 2 nights = 8 total and page_hashes 4 of 6 (nopictures a4/phone, watching a4/phone; quiet unchanged); repaired its LOG/§10 and added the NOT MEASURED/3-red record; fixed decisions line 413 backtick and added a4 numbers plus the crown reconciliation entry.

## 4. Dead ends, with their price

- Tried checking a full 6-file owning group before the station pin's new assertion was exercised; my own `layout.arrangement.chosen` typo (actual code is `arrangement.chosen`) failed only after 238 s. Fixing the string and rerunning the station pin cost 6 s; the recompose cache and all 27 prior passes remained valid.
- Believed `make verify-static-changed` would be green before writing context_map; it reds only on context-map STALE after docs/worklog edits — context_map is written and committed last, as the brief orders.
- Believed a rederive run at ed879cdad meant clean walls; it had only written dirty stamps that were reverted. Running `make walls-refresh` on a clean committed tree (and committing stamps) is the actual proof: tip_audit now reads 97/98, 0/4 STALE.

## 5. What I could not find

No tracked owner text beyond the test docstring/capture c6006dd9 and ADR-0088 amendment 05 decides the contradiction; the ADR and code/test history contradict in the same commit e9bf68e99. I recorded the tracked quote and chose the reconciled rule that satisfies the owner floor ruling, the two pre-existing tests, and the pass2 station fix; the alternative (strict lexicographic guard + changing the p11 test) would contradict the quoted owner ruling and the test's explicit docstring. What would resolve the remaining ambiguity: an owner note amending ADR-0088 amendment 05 directly (this lane only reconciles its wording and records the decision). Also not measured: rendered/pixel proof (page_png/Playwright) and live Playwright smoke; verify-full / verify-fast / land-suite were not run (wide gates belong to owner/lander; verify-changed scoped run is reported below as honest gap/result).

## 6. Where I waited

Full owning test group took 238 s (two live-compose crown tests dominate); the first station rerun took 6 s; walls refresh took 42.8 s + 5.0 s; verify-static 4 s. No external lane wait; no lock contention.

## 7. What I would delete, and what I would keep

Delete the stale strict-rank wording from ADR am05/design doc (done) so no lane re-derives the contradiction; keep the two pre-existing crown/walk-reuse pins untouched as the independent law of the floor and reuse contract. Keep the station pin's exact arrangement/slack assertions — they are what makes a guard mutation fail visibly (43 pages) instead of hiding in a slack bound.

## 8. What I would tell the next lane, in three lines

1. The crown floor guard is: clears judged cast page, `trial_rank[0] >= floor_rank[0]` (pass share) and `trial_rank[4] >= floor_rank[4]` (cast charge); cost/clarity below the floor may pay; do not restore lexicographic `trial_rank > floor_rank` without an owner ruling.
2. Run `test_curated_crown.py` and `test_curated_walk_reuse.py` with the band/truth pins; the walk-reuse synthetic judge keeps the same cast charge while its cast pages clear.
3. On a clean tree run `make walls-refresh`, commit `scripts/tip_stamps.json`, run `scripts/rederive.py`, then `scripts/context_map.py --write` last; tip_audit is 97/98 with only the lander suite receipt red and 0/4 stale at the stamp tree.

## 9. Honest numbers

- Red -> green: at ed879cdad the two pre-existing tests failed in 0.16 s; at reconciled guard both pass in 0.09 s (evidenced). First 6-file group: 27 passed, 2 xfailed, 1 failed in 238.33 s from my new test typo; station pin rerun 1 passed in 5.99 s after fix; final 8-file owning group: 33 passed, 2 xfailed in 140.03 s (evidenced). Mutations: guard disabled -> station pin failed 43 != 41 in 24.16 s; cast `<=` -> `>` -> walk_reuse failed in 0.11 s (evidenced; both restored byte-clean).
- Station: phone withheld 41 pages, total slack 2657 <= base 2718, max 596 <= 600, p9/p23 band slack 18, once 0, 39 printed ids, arrangement news@briefing_lead, no crown; warm phone 39 pages, slack 2119, max 596; a4 withheld 22 pages, slack 1304, max 816 at p12 pre-existing > 600, p11 2-story band slack 18 (evidenced probe + pin).
- Walls: before fix tip_audit 97/100, 3 red, 2/4 STALE; after refresh parameter-proofs green 42.8 s (17/17), scenarios green 5.0 s (49 cases) at b88ab47ba, stamp commit 8d7e62680; rederive clean 0/4 at 50841a40e; tip_audit 97/98, 1 red (stale lander suite receipt), 0/4 STALE (evidenced).
- Static: verify-static-changed BASE=ed879cdad green on 2 changed python files (20 helper tests, ruff/format/pyrefly, 0 errors; context-map green after write); static_delta PASS 0/0/0; check_sizes 2 changed 0 over budget/ceiling; comments 0 unmarked; seam curated check passed (evidenced).
- Baseline: page_compositions_baseline measured move 4 pages per night x 2 nights = 8 total (12-01 contents#1/news#1/body#16/body#17; 11-30 contents#1/news#1/body#17/body#18), 2 nights match; page_hashes 4/6 frames moved (nopictures a4/phone, watching a4/phone; quiet unchanged), --check 6/6 (evidenced by review + committed pin diff).
- Trial merges at 8d7e62680: lane/watching-native-title-1 46893505f = 7 conflicts (STATE, baseline.json, context-map, concepts.json, size_budgets, test_check_sizes_write_tree, tip_stamps); lane/watching-native-title-1-pass2 16b2cecfc = 8 (same 7 + backend/tests/test_curated_page_compositions.py; duplicate writer backend/tests/page_compositions_baseline.py vs scripts/page_compositions_baseline.py); land/land-79 0d2fa215b and origin/land/final5 746ebe584 exit 0 clean merge tree (evidenced).
- NOT MEASURED / gaps (evidenced by omission): make verify-changed, verify-fast, verify-full and land-suite were not run in this lane; rendered/pixel visual proof was not made; land-suite receipt is still stale at f3dab3b70fdc (the 1 red in tip_audit); the two pre-existing tests were only run through their owning files (live crown tests completed green in the full group); no merge/push.

## Ambition and reframe

- **Altitude:** the outcome is not two green tests or a fresh stamp file; it is a crown guard that states the paper law the owner actually ruled — the crowd floor is a floor, never bought with a passing spread or a rising cast charge, while cost and clarity below the floor may pay — and a wall certificate that names the tree it measured. Fixing the guard to the tracked ruling keeps the 41-page/2657-slack station paper and the 344 -> 18 px p9 band without a 43-page regression, and the stamp refresh makes tip_audit's 0/4 STALE a measured fact rather than a prose claim.
- **Depth:** reconstructed the contradiction from the same commit's test docstring, ADR, design doc, and code history; measured station papers in both withheld and warm passes at both frames; pinned exact slack, bands, arrangement and printed ids; reproduced both mutations (guard off -> 43 pages; strict cast inequality -> walk_reuse red) before restoring byte-clean; ran the wall's own commands to mint stamps instead of hand-editing.
- **Range:** borrowed the repo's existing certificate/refusal discipline (a wall stamp names a commit; a red that printed its verdict is signed red, never hand-signed), the station compose as the paper oracle rather than a fixture, and the tracked-ruling method from the crown/cast work. **Reframe term:** this was an **acceptance-law conflict plus certificate-truth gap** (two tracked owner/ADR statements disagree and a wall's green was read at another tree), not a band-selection or fixture bug; rival shapes were strict-rank guard keeping the stale ADR (breaks owner ruling + two tests) and purely reverting the guard (returns the 43-page/605-px station regression) — the reconciled guard matches the ruling and both oracles.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (brief named the files and symbols directly)
- `make explain` — not_used (brief and docstrings owned the gate contracts)
- `make cost` — not_used (owning tests 238 s bounded; no wide suite)
- `make verdict` — not_used (no merge/land; lander folds after review)
- `make lanes` — not_used (single lane worktree)
- `make verify-fast` / `make verify-full` / `make land-suite` — not_run (lane standard forbids wide gates; lander owns the suite receipt)
