---
governs: backend/app/curated/critic/art/ backend/app/curated/contracts/art.py backend/app/curated/contracts/type_ground.py
verified: 2026-12-22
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

Picture scale and crops come from `backend/app/curated/contracts/shots.py` (`ShotRules`). The mood row exists as style data (`styles/magazine/mood.json`, read by `contracts/mood.py`), but the engine does not measure a day or set a mood automatically; a style/author row states its values. Quote caps and page rules live in style rules.

## Process and checks

The critic's art readings are under `backend/app/curated/critic/art/`; contracts in `contracts/art.py` and `contracts/type_ground.py`. A page is judged in the real reader at 100 % beside a world-class reference; fix and render until it rewards attention. The measurable checks for the house hand live in the covered tests under `backend/tests/test_curated_*`; a visual claim needs a shot of the real page ([composition-engine-operating](composition-engine-operating.md)).
