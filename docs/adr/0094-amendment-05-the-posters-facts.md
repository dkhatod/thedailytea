# ADR-0094 amendment 05: the poster's four facts are stated, not guessed

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: **draft** from the PICTURE SOURCING build 9. Gated: `backend/app/curated/` and
  `backend/app/plugins/` are gated doc triggers; `docs/` is gated. A human merges it with the code.
- **Date:** 2026-12-01
- **Deciders:** agent (the measures and their falsifiers); owner for the poster rung (B1).
- **Amends:** ADR-0094 (a picture states what its pixels are), additively. Amendments 01–04 stand.
- **Related:** `docs/picture-facts.md` §7; `docs/art-direction.md` §1, §2, §5, §8;
  `evidence/watching-cinema/study/RULING-STUDY.md` (the poster study's engine build).

## Context

The poster rung needs four facts the picture record does not state: where lettering is burned into
a frame, where type can stand on the art, whether the source itself calls the picture a photograph,
and the work's title in its own script. Each one is additive, and each one is either measured or
stated — never guessed.

## Decision

1. **`PictureCapacity.baked_text`** states the boxes that carry burned-in lettering, top to bottom.
   The measure is OCR-free (`core/picture_quality._text_boxes`): a band of rows whose edge response
   stands above the frame's median, the columns that do so inside it, and a box that holds
   near-extreme tones. It is a place a crop keeps clear, never a claim about the words. **Measured on
   a 9-image labelled set: precision 1.00, recall 0.67**; it misses a title drawn on busy art. The
   number ships with the fact.
2. **`PictureQuietRegion` states `luma`, `contrast_light` and `contrast_dark`** — the region's mean
   OKLCH lightness and its worst-case WCAG ratio for the house paper's ink and for the house ink, at
   the region's own 1st and 99th luminance percentiles. A rectangle that clears neither 4.5:1 floor
   is not stated. A dark, edge-free ground is quiet: paper ink stands on it (`QUIET_L_MAX_DARK`).
3. **`BodyPicture.credit_label`** is the word a caption put before its credit, as a closed set. It is
   the source's own statement of the medium; no pixel measure of `photograph` exists, and four
   candidates were measured and rejected on a labelled set (palette tail, block texture, colour-bin
   count, edge-orientation entropy — none separates a photograph from key art).
4. **`ItemFacts.native_title`** is the work's title in its own script, from the payload the adapter
   already holds (AniList `title.native`). No network read.
5. All four are additive and optional: **no `SCHEMA_VERSION` bump** (amendment 01's rule). An older
   payload states none, and a consumer that needs one waits for the next decode.

## Why not the alternatives

- **Infer `photograph` from the absence of marks.** The record refuses this in writing (`kind_of`),
  and the four failed measures show why: a foggy landscape, a flat poster and a photograph measure
  alike. A guess would make the essay count illustrations.
- **Keep the quiet map light-only.** The poster study sets cream type on dark art; a dark, edge-free
  band is where cream type stands. The old rule stated none there, so the study borrowed a scrim.
- **Put the credit rule in the plugin SDK.** One label list already exists (`frame_signals`), and the
  SDK decides no judgments.

## Consequences

- The poster rung can place type on a measured region and keep a crop clear of lettering it can see.
  It must not claim a frame is free of lettering: the measure's recall is 0.67.
- The essay's photograph requirement reads `credit_label` until a pixel measure lands; a stored day
  with no captions states no photographs, which is the honest supply answer.
- A future measure of `photograph` adds one vocabulary entry and one test; no shape changes.
