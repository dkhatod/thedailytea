# ADR-0088 amendment 22 — one picture fact family

Status: accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: draft from the PICTURE FACTS build, steps 1–3. Gated: a human merges it with the
code. Does not yet grant a merge of a reserved seam.

## Decision

1. `Picture` carries identity (`kind`, `url`, `label`, `credit`) and one required
   `PictureFacts` record. Pixels, shape, focus, tones, palette, quiet map and the first
   refusal are measured once at ingest and read through the one accessor `of(picture)`.
   Flat keys are accepted at the construction boundary so a stored payload or an older
   fixture states the same record once; they are not stored on the model.
2. One file-backed classifier reads `facts/picture_chrome.json`. Its rows name URL, alt and
   pixel facts, never a plugin, a department or a form. The first match wins; a headshot is
   never reported as a broken file. Measured refusals are arithmetic on the same capacity.
   A refusal is `{kind, code, params}` in a closed vocabulary; no prose reason is invented.
3. The round-7 `1.6` ground tolerance is retired. Every sharp layer is capped at `1.25`;
   `picture.upscaled_bounded` states a bounded upscale. A declared atmosphere layer may
   scale freely only with `blur_sigma_px ≥ 24` and `picture.atmosphere`; the renderer lands
   in a later step, so product style data does not enable the free branch yet.
4. A sharp picture needs `120 px` wide or `96 px tall` by default; a form may override the
   floor. The floor is copied onto `PictureScale.floor_px` so the plan is the judge's only
   input. The critic's implementation is step 4 and is owned by a later lane.
5. `FORM_REASON_CODES` gains `picture.upscaled_bounded`, `picture.atmosphere` and
   `composition.unaffordable`; the style's `words.json` states one sentence for each and for
   the critic's `fit.picture_upscale_unstated` and the study's `night.no_usable_hue`.
6. The facts schema rises from `9` to `10`; the five magazine style fragments follow it.
   A payload measured before this amendment gains `picture_facts` once, the next time its
   item changes. No stored version is updated.

## Consequences

- A new source arrives as a payload mapping and style rows. No Python changes are needed in
  the picture desk, the guard, the judge or the reader.
- The boundary adapters keep older fixtures and payloads working, but product code no
  longer reads the flat keys; an AST census proves that.
- `facts/body.py` stays under its existing ceiling: its inline refusal ladder is replaced
  by one classifier call, not extended.
