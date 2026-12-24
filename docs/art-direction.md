---
governs: backend/app/curated/critic/art/ backend/app/curated/critic/readings.py backend/app/curated/contracts/art.py backend/app/curated/contracts/type_ground.py
verified: 2026-12-23
---

# Art direction: one paper, many voices

The one direction every paper follows: art direction lives in the token sheet and style rows. The art is free; type and furniture are strict.

## The house hand and the material's voice

Every page has two layers:

- **The house hand is constant:** grid and margins, baseline, type pair and scale, rule weight, running head, folio, caption style and reason marks. It lives only in the token sheet.
- **The material's voice is variable:** shape family, picture scale and crop, stock (paper or dark) and colour. The material chooses from measured facts, and every choice states a structured reason naming its knob.

The picture lends its colour; the type keeps its own. One signature: the numeral. An edition is in movements; every picture earns its size. The page is a structure, not a decorative canvas.

## Pictures and frames

Every picture is material, not a rectangle: its measured facts decide the rung, crop and frame. A picture that states no measurable pixels earns no rung and no page fills its box. Never wrap a picture with invented text or crop through its subject; never generate pixels on journalism. The crop law and refusal reasons live in [picture facts](picture-facts.md).

The contact sheet's row floor is style data: a desk's `WallSpec.row_floor_share` (default 0.62) is the share of a row's height below which the sheet refuses to squeeze it and prints its frames in the band instead; `size_floor` separately bounds the shortest screen against the tallest ([style authoring](style-authoring.md)).

Picture scale and crops come from `backend/app/curated/contracts/shots.py` (`ShotRules`). The mood row exists as style data (`styles/magazine/mood.json`, read by `contracts/mood.py`), but the engine does not measure a day or set a mood automatically; a style/author row states its values. Quote caps and page rules live in style rules.

## Process and checks

The critic's art readings are under `backend/app/curated/critic/art/`; contracts in `contracts/art.py` and `contracts/type_ground.py`. A page is judged in the real reader at 100 % beside a world-class reference; fix and render until it rewards attention. The measurable checks for the house hand live in the covered tests under `backend/tests/test_curated_*`; a visual claim needs a shot of the real page ([composition-engine-operating](composition-engine-operating.md)).

## 13. The quality rubric: eight axes, 0-5

`backend/app/curated/critic/readings.py` owns the closed list of eight axes and the `critic.axis_score` reason. A blind judge (a person or a separate model, never the composer's own reasons) marks the printed page at 100 % on 0-5: 0 and 5 are the poles, 1-4 interpolate. The machine readings below name the module that owns them, never a second copy of their values.

| # | axis | 0 | 2 | 5 | machine reading today |
|---:|---|---|---|---|---|
| 1 | **Truth & completeness** (`truth_completeness`) | a number, page, item or reason contradicts the ledger or edition | one soft disagreement, such as a misplaced reason | every item once in order; every number names its quantity and agrees; every reason belongs to its item | measured by the structural rules (`critic/rules/`) and `critic/report.py`; sentences in `styles/magazine/words.json` |
| 2 | **Fit-to-story** (`fit_to_story`) | a shopping list or thin item leads; the significant story is buried | the lead is defensible, the runner-up mis-sized | the lead is the day's most consequential story and size and position prove it; the runner-up is clearly second | partial: lead facts in `critic/checks.py`; consequence is the editor's (`editor/taste_score.py`) |
| 3 | **Hierarchy & entry** (`hierarchy_entry`) | two entry points or a flat cast of equals | one entry, but a rival competes or the cast is one size | one unmistakable entry, supporting cast in at least two sizes, the eye knows where to go | largely: `critic/rhythm.py`; correctness is human (`critic.axis_score`) |
| 4 | **Legibility & comfort** (`legibility_comfort`) | unreadable type, contrast below floor, orphaned heading, broken words | readable flatness at the floor | every run clears its floor with margin; measure, leading and paragraph colour are comfortable; no orphan or touch | partly: `critic/rules/text.py`, `critic/contrast.py`, `critic/art/legible.py`, `critic/rules/measure.py` (`critic.measure_off`) |
| 5 | **Balance & use of space** (`balance_space`) | overflow, a hole, slack past the limit | a hole or air that reads as accidental | ink balanced around the page's centre, air planned, columns end cleanly | largely: `critic/rules/space.py`, `critic/fill.py`, `critic/grid.py`, `critic/art/ma.py`, `critic/art/off_page.py` |
| 6 | **Variety & rhythm across the paper** (`variety_rhythm`) | the same shape repeated; flat pacing | one repeated spread or dominant signature | alternating loud and quiet, distinct shapes, at most two peaks, no adjacent peak | partly: `critic/rules/rhythm_variety.py`, `critic/sequence.py`; cross-issue `critic.variety_distance` (`critic/variety.py`) |
| 7 | **Restraint & the house hand** (`restraint_house_hand`) | the signature everywhere; untraceable colour; decoration | a signature or colour used once too often | one numeral a spread, one native title a page, one dominant a page, every fill traced to the palette | largely: `critic/art/` and `critic/rules/membership.py` |
| 8 | **Surprise & the picture's fit** (`surprise_picture_fit`) | passes every rule and is inert; a picture irrelevant to its story | it does its job, nothing is remembered | it stops the reader; the page surprises; the picture belongs to that story | none: out of reach of the rules; the honest measure is a blind panel on this axis alone |
