# ADR-0088 amendment 17: every placed picture states its scale

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: Draft (owner approved the design and option A, 2026-11-28; a human merges this with the code)
- **Date:** 2026-11-28
- **Deciders:** the owner
- **Related:** ADR-0088 amendments 11 and 15 (one art authority), ADR-0090 (byte proxy),
  ADR-0094 (true pixels), `docs/curated-edition-design.md` §15 rule 6, design
  `harness-local/agent-workflow/evidence/picture-guard/DESIGN.md`

**Merge order.** Amendment 16 is reserved for ONE-JUDGE. This is 17, checked as the
highest free number over main and every workspace at the build base `58f7ba6d`.

## Context

`flow.block_parts.picture_width` honoured a picture's own pixels only when the style primitive
set `at_most_natural`; one cover primitive did, body primitives did not. A read-only probe
of 22 real corpus days at `57dfce35` counted 92 placed pictures and 27 drawn past their
pixels; a `320×180` still was printed as `646×363`. The critic saw no `px_w`, so no judge
could name the defect. The opt-in was a trap for the next primitive and could not say that
a picture is architecture rather than detail.

Design §15 rule 6 already decides that a plate is never upscaled; ADR-0094 states the
true pixels and ADR-0090 the separate retina byte request. What was missing was one typed
vocabulary for a picture's use, a fact on the plan, and a judge that reads it.

## Decision

1. **Scale is a fact on the plan.** Every placed picture carries `PictureScale`: its
   native `(px_w, px_h)`, the drawn factor, the basis (`css_px` or `unstated`), the fit
   mode (`cover`, `width`, `height` — the round-7 study's three modes) and its role and
   treatment. A source with no usable pixel pair states `unstated`; no size is guessed.
   Flow writes the fact from ADR-0094 facts; `flow.measure.fits._grown` updates it when a head's
   picture grows; the reader and the critic never measure a source.

2. **Two roles, style-owned tolerances.** `detail` is a picture read as a photograph:
   its ceiling is `1.0`. `ground` is architecture: the style's `picture_tolerances` state
   `max_factor: 1.6` and the treatments that earn it. Without one of those treatments a
   ground's ceiling is also `1.0`. The opt-in `at_most_natural` flag is removed; detail
   pictures honour native size by default. Design §15 and ADR-0094 own the principle;
   style data owns the numbers; the editor's FormDirection owns which instance is ground;
   flow owns the arithmetic; the critic owns the refusal.

3. **One extensible treatment set.** R0's only permission is `plane_art`, the mark
   FormRoute already stamps on an art-ground picture. `none` is no permission. Adding a
   treatment later is one vocabulary entry plus its renderer; the guard's arithmetic does
   not change. **Named gaps owned by the R3 Anime-look lane:** blur, duotone, halftone,
   numeral fill and scrim backdrops. This amendment does not pretend the reader can draw
   them today.

4. **The critic refuses two cases, at plan level.** `fit.picture_upscale` charges a detail
   past its tolerance, a treated ground past `1.6`, or a recorded factor that disagrees
   with the box. `fit.picture_ground_untreated` charges a ground past `1.0` with no allowed
   treatment. Both are `{kind:"limit", code, params}` with the role, factor, limit, basis,
   fit, native and drawn sizes, treatment and a device note; no prose reason code and no
   nested params. Device sharpness is stated only: the reader's 2× proxy width (ADR-0090)
   is bytes, not a drawn CSS pixel, and never causes a refusal.

5. **Slot give-back, not stretching.** `flow.compose_page.PageFiller._fits` refuses a zone
   a picture cannot fill; `flow.settle.arrange.choose` lets the existing rhythm judge and cost
   pick another arrangement or template. A clamped picture leaves slack; `flow.measure.fits.grow`
   may take it only inside the picture's stated ceiling. No new search dimension.

6. **Schema.** The added style and page-plan fields raise the curated schema from `6` to
   `7`. Stored editions and item versions stay immutable; new fields are written with new
   plans. Reason sentences are added to `words.json` in the same change.

## Consequences

### Positive

- A reader, a dev renderer and the critic can all read one honest number from the plan.
- Small pictures remain bold: a ground may take more room with a named treatment.
- The frozen Watching·Anime round-7 boxes (`1900×400` banner, `460×652` cover, native
  numeral patch) pass unchanged: their study scales are `1.0`, `0.418`, `1.0`, `1.0`.
  A `2400×1350` still still fills a `646` plate.

### Negative

- One more field on every picture primitive and one more rule in the critic.
- 18 of 92 base corpus pictures state no usable pixel pair: the guard records no verdict
  for them. Refusing them would change which items print and is not part of this
  amendment.

### Neutral

- The plan's `fit` mode is a fact for the guard; the current reader draws `cover`. Making
  a `width`/`height` sky look identical to round 7 belongs to FormRoute's renderer lane.

## Alternatives considered

- **Set the old flag on every primitive:** the default stays a trap and the flag cannot
  name a ground. Rejected.
- **A renderer-only CSS clamp:** the plan would still claim the upscale and the critic
  could not see it. Rejected.
- **A single 1.0 cap for all pictures:** it would cut the ground treatments the owner
  requires and confuse DPR bytes with drawn pixels. Rejected.

## References

- `harness-local/agent-workflow/evidence/picture-guard/DESIGN.md` and `SELF-REVIEW.md`
- `harness-local/agent-workflow/evidence/composition-audit/DECISIONS.md` row #9
- `harness-local/agent-workflow/evidence/anilist-art/render-round7.py:66-99`
