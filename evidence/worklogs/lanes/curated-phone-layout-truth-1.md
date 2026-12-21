# curated-phone-layout-truth-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T03:55:37-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-19T04:00:31-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_exhibit_corpus.py backend/tests/test_curated_spine_rules.py backend/tests/test_curated_back_page_geometry.py backend/tests/test_curated_real_pictures.py backend/tests/test_curated_picture_shape_corpus.py", "exit": 1, "why": "baseline owning corpus reds: 7 failed, 8 passed, 1 skipped, 1 xfailed"}
{"t": "2026-12-19T04:00:31-05:00", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base d04faa03d", "exit": 0, "why": "static delta PASS"}
{"t": "2026-12-19T04:00:31-05:00", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base d04faa03d", "exit": 0, "why": "seam gate passed"}
{"t": "2026-12-19T04:14:43-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_exhibit_corpus.py backend/tests/test_curated_spine_rules.py backend/tests/test_curated_back_page_geometry.py backend/tests/test_curated_real_pictures.py backend/tests/test_curated_picture_shape_corpus.py", "exit": 1, "why": "product fixes green (11 passed); picture tests exposed plate franchise + rendition address issues"}
{"t": "2026-12-19T04:43:35-05:00", "stamp": "observed", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_real_pictures.py backend/tests/test_curated_picture_shape_corpus.py", "exit": 0, "why": "picture tests green on warm cache: 5 passed, 1 xfailed"}
```

**Wall clock:** 2026-12-19T03:55:37-05:00 → 2026-12-19T04:47:50-05:00 (52 min)   **Commands:** 6   **Guarded seconds:** unknown
**Tip at start:** d04faa03d   **Tip at end:** f4e82c2f5   **Files touched:** 14

## 1. Where I started, and why there

Started from lane/curated-oracles-repin-1 @ d04faa03d with the private corpus present in a
shared-block worktree `/tmp/wt-phone1`. Baseline owning run reproduced seven corpus reds:
exhibit phone p17 overflow 12 px on fullstory/live, 136 flush rule-text contacts, a4 p41 113 px
empty back page, three real-picture nodes and 264 unmatched picture primitives in the shape corpus.

## 2. The recon that paid, and the recon that did not

Paid: cached bundle JSON dumps pinpointed the phone p17 card picture (350 px) on a fresh page
whose head left 338 px; colophon p41's next owners row needed 36 px with 28 px left; flush
contacts were consecutive `agenda-row` rows each closed by a rule; generated colophon SVG art
has no item owner; width-host renditions (substack `w_907` vs `w_1456`) are proven by
`contracts.renditions.provable`; Anime plate pages called `series_cover(list(items), ...)` and
picked a sibling show's larger cover under the page item's owner; all 42 crop overages were
`shape.unmeasured` art already owned by the xfail debt test. Not paid: assuming the square
heavy-day picture was unsized; its payload is a decoded 3000x3000 square, and the vertical
YouTube short carries a 0.569 content-frame shape, so boxes compare to shape facts.

## 3. Decisions, and what decided them

- Head-below air yields to the first stream item (`pour_section._begin`) and a fresh page with a
  head never force-prints an overflowing item.
- Desk rows and group heads take the style's smallest spacing token (6 px) for clearance.
- Colophon foot air is 12 px so the next owners row fits column 1; reversible constant.
- Cover family admits an unsized lead picture (no shape fact) when `has_still` holds; `can_dominate`
  keeps its unmeasured rule.
- Plate page filters `series_cover` owners to the item's own `series_id`.
- Picture tests scope generated `data:image/svg+xml` paper art explicitly, keep unmeasured crop
  debt in its existing xfail test while enforcing measured crop budget, map item + entry +
  host-form/width-normalized addresses, compare boxes to shape facts or style, and use `provable`
  for ownership.

## 4. Dead ends, with their price

- `Picture()` as stripped lead cleared the URL; fixed test preserves URL and clears capacity only.
- Keeping helpers in `test_curated_real_pictures.py` broke its size budget; moved shared helpers to
  `backend/tests/picture_corpus_facts.py` and trimmed verbose docstrings.
- A single global picture-address map collided across days/duplicate editions on YouTube forms;
  per-day maps with first-pool facts plus union of names fixed the 2 remaining unknowns.
- The first pass missed the Anime plate cross-franchise cover because the test stopped at the
  earlier ownerless colophon SVG; cached bundle inspection located it.

## 5. What I could not find

No item-owned picture lacks `picture_item_id` in composed real bundles; only generated colophon
SVG furniture lacks one. The brief's card/notice ownership premise did not reproduce; the real
ownership defect found was the Anime plate drawing another show's cover under the page item's id.

## 6. Where I waited

Cold corpus composition took ~7 min per fresh engine hash; the `spine_rules` desk fixture composes
separately (~6 min under machine load). Baseline owning suite 1051.81 s; fixed product suite
1110.68 s (11 passed, 4 picture-test failures); final picture suite 81.46 s on warm cache.

## 7. What I would delete, and what I would keep

Delete verbose explanatory docstrings in touched functions; keep the explicit `PAPER_ART` scope
constant so generated paper art is never silently skipped.

## 8. What I would tell the next lane, in three lines

- Run owning corpus tests untimed and let the compose cache warm; cold bundle read is minutes.
- Dump cached bundle JSON and `picture_scale` reasons before guessing a layout seam.
- Size budgets refuse raises; trim redundant docstrings or move shared helpers to a new module.

## 9. Honest numbers

- Baseline owning corpus: 1051.81 s for 17 tests, 7 failed (evidenced: /tmp/phone1-base.log).
- Fixed product suite: 1110.68 s, 11 passed / 4 failed (evidenced: /tmp/phone1-final.log).
- Final picture suite: 5 passed, 1 xfailed in 81.46 s (evidenced: final pytest command output).
- Full check_sizes: 2242 files, 1556 budgets, 0 over budget (evidenced).
- verify-static-changed BASE=d04faa03d green for 9 files; static_delta PASS; seam gate passed; tip-audit 96/97 (only lander suite_green receipt red) at f4e82c2f5.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_known until late; used pi grep/read directly.
- `make explain` — not_used; failures named their own assertion lines.
- `make cost` — not_used; timings came from pytest.
- `make verdict` — not_run; no merge requested.
- `make lanes` — not_used; no lane claim lookup needed.
