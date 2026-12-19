# curated-phone-layout-truth-1-pass2 — work log

**Wall clock:** 2026-12-19T05:51:45-05:00 → 2026-12-19T06:25:00-05:00 (70 min)   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** aa8d97899   **Tip at end:** c74961cc9 (+ this docs commit)   **Files touched:** 12

## LOG

```jsonl
{"t": "2026-12-19T05:51:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --check", "exit": 1, "why": "blocker 1 reproduced: 3 of 6 plans moved (quiet a4 pages[2] colophon 4->3 reading_order; watching a4 pages[6] colophon; watching phone pages[8] colophon reading_order)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --write", "exit": 0, "why": "re-pin 3 colophon-moved plans; diff touches only pages/reading_order and page list of those plans"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_page_hashes.py", "exit": 0, "why": "7 passed in 2.23 s after re-pin"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_page_hashes.py backend/tests/test_curated_cover_admission.py backend/tests/test_curated_picture_renditions.py backend/tests/test_curated_covers.py backend/tests/test_curated_picture_shape_corpus.py backend/tests/test_curated_real_pictures.py", "exit": 0, "why": "owning suite 55 passed, 1 xfailed in 534.25 s on warm cache"}
{"t": null, "stamp": "none", "cmd": "git checkout d04faa03d -- backend/app/curated/flow/plate_page.py && pytest ...test_every_picture_names_the_item_whose_picture_it_is", "exit": 1, "why": "mutation proof: owner 02b3fa69 prints sibling Anime cover /large/bx209219-3yhKlRx0LX3p.jpg on live-2026-11-28-events-desks a4 p21; 1 failed in 363.55 s cold; restored"}
{"t": null, "stamp": "none", "cmd": "reverse owned() to provable(src, one) && pytest ...test_ownership_rejects_a_width_the_rule_cannot_reach", "exit": 1, "why": "mutation proof: w_9999 invented width accepted when args reversed; 1 failed in 0.16 s; restored"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write <4 changed budgeted files>", "exit": 0, "why": "lower-only budget rows: renditions 391->390, shape_corpus 142->140, real_pictures 193->192; covers stays 265/265"}
```

## 1. Where I started, and why there

Started from lane/curated-phone-layout-truth-1 @ aa8d97899 in /tmp/wt-phone1p2 with the private
corpus copied by `git coworktree add`. The review named two blockers: 3 cheap-day page pins moved
by `COLOPHON_FOOT_AIR_PX 26 -> 12` but not re-pinned, and the `plate_page` ownership fix had no
red-first guard because the ownership test only read `_real_days()` (14 legacy days).

## 2. The recon that paid and the recon that did not

Paid: composing the three moved plans at `COLOPHON_FOOT_AIR_PX` 12 vs 26 in one process and diffing
the plan dumps proved every difference is a colophon page (quiet a4 page 2 colophon 4 -> 3 pages;
watching a4 page 6; watching phone pages 8 and 9, both colophon record/sheet) and its
`reading_order`, with no other page touched. Comparing the re-pin to `land/land-79` page_hashes
showed land-79 is identical to base and our diff keeps the repin `findings` digests. Listing all
22 real bundles showed 446 non-paper pictures and 95 generated `ground` paper-art primitives.
Not paid: guessing that `real_day_plans()` names are unique (30 plans collapse to 22 bundles:
room-wire and live-2026-11-28 share edition names); the bundle's own `items` keys identify the
pool that composed it, which is how `bundle_pools` maps each bundle to its exact pool.

## 3. Decisions, and what decided them

- Re-pin only via `scripts/page_hashes.py --write`; record the colophon air rationale in
  `docs/decisions.md` (Provisional, 19 Dec) and the plan moves in `test_page_hashes.py`'s docstring.
- Ownership guard iterates all 22 bundles (not 14 legacy days), maps each bundle to the pool its
  `items` match, checks per-entity addresses (item = own picture/body; entry = own picture/banner)
  and accounts for every generated paper-art `ground` primitive with no owner/item_id.
- `owned()` now asks `provable(one, src)` from stated address to printed address, with a
  rejected `w_9999` mutant case in `test_curated_picture_renditions.py`.
- Shape corpus names its census skips: 95 paper, 6 unsized, 398 unmeasured, 42 drawn (0 over
  budget), and its xfail reason states the 42 unmeasured crop overages on desks/refetched desks.
- `_can_dominate` admits a lead only when `capacity` has no shape and no px (the truly unsized
  picture), not any shape-None picture; guard in `test_curated_cover_admission.py`.

## 4. Dead ends, with their price

- Reverting `plate_page.py` for the mutation proof changed the engine hash and forced a cold
  22-bundle compose (363 s, after a first 300 s timeout because root conftest's SIGALRM default
  needed `TDTOBS_TEST_TIMEOUT_SECONDS=0`; it cached base bundles on the retry).
- Simulating a merge with `land/land-79` required resolving conflicts in 9 files; keeping our
  versions showed `quiet-2026-11-10` a4 agrees with the new pin, while `watching-2026-11-15`
  a4/phone still move at `findings, ledger, pages, score` on land-79 alone (verified at
  `land/land-79` tip 03e32b06a), independent of this lane.

## 5. What I could not find

No corpus picture currently prints an entry-owned picture under its item id; the strict
per-entity map passes 446/446, so the cross-entry overbreadth was latent test leniency, not a live
printing defect. No non-colophon page moved with the colophon air change.

## 6. Where I waited

Warm owning suite took 534.25 s; cold mutation revert 363.55 s; both ran untimed with the root
conftest alarm disabled; no memguard contention after running scripts directly.

## 7. What I would delete, and what I would keep

Delete the stale `LEGACY_UNMEASURED_CROP` legacy-day story and the silent `PAPER_ART` continues;
keep the explicit census numbers and the per-entity address map.

## 8. What I would tell the next lane, in three lines

- The 22 bundles are keyed by edition name; pick the pool whose item ids cover `bundle["items"]`.
- `COLOPHON_FOOT_AIR_PX` 12 moves quiet a4 page 4 into page 3 and shifts watching's colophon
  sheet; any new colophon pin change needs `page_hashes.py --write` plus the decisions row.
- Untimed corpus runs need both `--timeout=0` and `TDTOBS_TEST_TIMEOUT_SECONDS=0`.

## 9. Honest numbers

- Page hashes before re-pin: 3 of 6 plans moved; after --write: 7 passed (2.23 s).
- Owning suite: 55 passed, 1 xfailed in 534.25 s.
- Red-first mutation `plate_page` revert: 1 failed in 363.55 s at
  `live-2026-11-28-events-desks/a4 p21` (owner 02b3fa69, sibling
  `cover/large/bx209219-3yhKlRx0LX3p.jpg`); restored.
- Owned orientation mutant `w_9999`: 1 failed in 0.16 s; restored.
- Bundle coverage: 22 bundles, 446 non-paper owned pictures, 95 generated paper-art grounds;
  legacy-only fixture would check 14 days.
- verify-static-changed BASE=aa8d97899: green for 7 files; static_delta PASS; seam gate passed
  (2 seam checks executed); check_sizes --changed 0 over budget; full check_sizes 2243 files,
  1556 budgets, 0 over budget, 29 over ceiling; check_comments --changed 0 unmarked; context-map
  green; rederive clean fixed point; worklog_lint 0 red; tip_audit 96/97 (only suite_green
  receipt red).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used; the brief named the files.
- `make explain` — not_used; assertions named their own lines.
- `make cost` — not_used; timings came from pytest.
- `make verdict` — not_run; no merge requested.
- `make lanes` — not_used; worktree isolated.
