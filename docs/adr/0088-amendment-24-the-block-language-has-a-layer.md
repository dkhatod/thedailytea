# ADR-0088 amendment 24: the block language has a layer

- **Status:** Accepted, 2026-11-30, by the project manager under the owner's written delegation ("You make the calls on the ADR's … while i'm out"); merged with its code in batch 3 (lane/integration). The owner may reopen it on return.
- **Date:** 2026-11-30
- **Deciders:** the owner accepted the owner line on 2026-11-29
  (`harness-local/agent-workflow/evidence/taste-ledger/owner-notes/2026-11-29.md`); manager
  ruling `evidence/composition-language/RULING-DESIGN.md`; design `DESIGN.md` in that folder.
- **Related:** ADR-0088 and amendments 4, 6, 11, 15, 17, 19, 22, 23; implementation plan §3
  and §2.4; `docs/extension-seams.md` (no reserved seam crossed).

## Owner rule

> A look may be written as style data that names one art mass per layer and four closed
> effects; the first News paragraph can print a drop cap from a stated type role.

## Context

`Style.Primitive` had flow nodes only: stack, row, flow and leaves. The Anime r7 look was
hand-drawn in `flow/form_anime.py`, `form_geometry.py` and `form_render.py` (873 raw lines),
so a new look needed Python. The page plan already carried roles and form marks; the gap was
the hand that laid one mass over another, not the brain that chose the look (GAMEPLAN §49–75;
that page was pruned on 15 Dec 2026 — for the original sections use
`git show e6b7a216c:docs/harness/GAMEPLAN.md`).
Fixed templates were tried and rejected (implementation plan §2.4). The ruling makes the
BASE engine's own r7 plans the parity oracle; those plans replace the whole department's
pages, so this amendment keeps one whole-department composition path for a route whose
recipe names a composition.

## Decision

1. **The vocabulary lives in one contract.** `contracts/block_language.py` owns `Glue`,
   `Primitive`, `Block`, `FactSlot` and `PrimitiveType`; `style.py` re-exports them. `layer`
   is the tenth primitive. A layer arranges children, may not nest, holds at most one
   picture and one stated source, and only a layer may state an anchor. `align_anchor` is an
   enum, never a pixel offset. `EffectCode` closes at four values:
   `field.from_palette`, `scrim`, `numeral.clip`, `bleed`.

2. **Effects compile onto existing plan fields.** `flow/composition_effects.py` writes tone,
   src, role, position or a form mark. No effect adds a `Primitive.type`, a CSS-only sky
   layer or a new `Reason.kind`. `FormMarks.effects` records the applied codes for the
   judge's generic `form.effect` check path. The one bleed *mark* remains the form
   compiler's single decision; a layer's bleed only claims the frame's width.

3. **A recipe names blocks, not items or pixels.** `FormRecipe` gains `composition`,
   `follow_composition`, `wall_composition` and `body_opening_block`. `forms.json` names
   `watch.p1`, `watch.follower` and `watch.wall`; `blocks.json` states their layers and
   effects; `tokens.json` states the floors and frame cells. Episode labels bind to typed
   fact paths and style sentences, so a later typed batch range lands as data. No Python
   format string assumes one episode. Band height is a style value fed by a fact.

4. **One interpreter, one reader.** `flow/composition.py` resolves typed facts through
   `FormRoute`'s allowlist, measures text with the shipped cuts, places a layer in its
   measured quiet region or on the paper when no region qualifies, and writes the same
   closed plan the reader already draws. `Primitive.type` and `page-plan.ts` stay closed
   except the optional `initial_lines` field. `Primitive.svelte` draws `::first-letter`
   from the plan's stated size; the composer broke the lines around the initial.

5. **Accessibility is part of the language.** A positioned layer stays HTML text in
   reading order: the plan's `reading_order` is the draw order, and a heading role is a
   heading element in the reader. Text over a picture needs a measured quiet region or a
   scrim and WCAG AA contrast against the measured chord; otherwise the layer refuses the
   words and states one structured reason. A flat colour field states its whole area.

6. **Parity and cost.** The base engine's r7 plans on the rig3 days, A4 and phone, are the
   oracle: identity, order, reasons, src, picture factor, numeral and franchise are exact,
   with 4 px on text boxes. A control at the accepted integration base separates this
   refactor from batch-1's additive reason fields. The three hand-drawn modules are deleted;
   the generated schema version rises from 10 to 12 (11 is reserved for the Score lane).

## Consequences

- BL-2 (News r4) and BL-3 (B-FIELD) need no Python outside the block contract, the effect
  compiler and the shared composition pass. A new look states layers, effects, floors and
  type cells.
- A route with a composition owns the whole department after furniture. A body recipe
  without one still contributes pages inside the pour (amendment 19); the two paths do not
  mix. This is the one deviation from DESIGN §5's "no whole-plan overwrite", required by
  the ruling's exact base-plan oracle.
- The drop cap is a type role, not an effect; one opening block may state one initial.
- A look needing alpha masks, a new detector or browser-measured type still needs one new
  generic capability, not another block row.

## Not proved

This draft records the contract and the r7 port only. News r4 and B-FIELD are other lanes;
no owner visual verdict is claimed here. The parity oracle tolerates 4 px on text boxes and
declares the batch-1 additions (`PictureScale.layer`, `blur_sigma_px`, `floor_px`, `reasons`,
`layout.candidate_budget`, critic loudness/flatness) as engine evolution, not refactor drift.
