# ADR-0116 amendment 02: a shot is a fact — the picture offers, the box asks, the choice states why

- **Status:** accepted by the manager on the owner's grant (D252, 2 Dec 2026; ADR-0116 was accepted
  at D79, amendment 01 at D148).
- **Amends:** [ADR-0116](0116-a-crop-is-a-shot.md), and refines amendment 01's rendition ask.
- **Date:** 2026-12-02
- **Related:** ADR-0121 (the page negotiates with its material), ADR-0122 (the drawing vocabulary),
  `contracts/shots.py`, `contracts/picture_crop_rules.py` (`ShotRules`, `ExhibitRules`),
  `facts/picture_crop.py`, `flow/pick_and_crop.py`, `flow/picture_part.py`, `flow/pages/page_offers.py`,
  `flow/exhibit_shots.py`, `contracts/plates.py`, `critic/art/art_finding.py`, D211 (the exhibit's lead),
  D231 (this lane's rulings), D250 (the ground's width rule).

## Context

ADR-0116 made a picture offer shots; it did not say what a shot *is* as a fact, who may ask for one,
or how a page states the answer. In practice two crop paths existed (`facts.picture_crop.safe_crop`
for a block's plate, `flow.pick_and_crop` for a poster), each re-deriving "keep the subject" from
the same facts, and neither could tell the other what it had chosen. Measured on the tip
`cd97da9d`: four plates on 1 December drew a crop that cut 20–29 % of the picture's measured
subject (`harness-local/agent-workflow/evidence/sh1/cuts-1201.png`), because the composer chose a
window and the reader drew its own centred one — and nobody had stated the shot on the plan. The
art judge could not see those plates at all: it resolved a plate's picture by its item, so every
exhibit detail was measured against the article's lead.

## Decision

1. **A shot is a fact.** `contracts/shots.Shot` states a name (`wide`, `band`, `medium`, `close`,
   `detail`, `quiet`), a box in frame shares, the basis it was placed on (`frame`, `subject`,
   `detail`, `lettering`, `quiet`, `focus`), the share of the measured subject it keeps, the
   pixels it has, and the point it frames. `offers(picture)` derives the list from the picture's
   own measurements: `capacity.subject` (MK1's mask and box), `capacity.baked_text`,
   `capacity.quiet_region`, `capacity.focus`, `capacity.frame`. A subject the crop law does not
   trust offers `wide`, plus a `detail` when the picture states lettering — never an invented
   close-up (ADR-0116 §5).
2. **The layout asks.** `Ask(aspect, prefer, fill, shift, focal, px, density, min_keep)` states the
   box it wants. `fill` means the box's aspect is drawn (a hole to fill); without it the box takes
   the shot's own aspect, so the material is never forced. `shift` says the host can place an
   off-centre window (a ground draws it with `background-position`).
3. **One negotiation chooses and states why.** `ask(picture, request)` returns a `Choice` and the
   reasons `shot.chosen {name, basis, kept, aspect, fill, focal?, upscale?}` or
   `shot.refused {name, cause}` with a closed set of causes: `not_offered`, `subject_cut`,
   `pixels_short`, `cannot_place`, `amputation`. When nothing holds the frame's own shot answers
   and every refusal is stated beside it: the layout changes, never the material.
4. **The camera operator's rules are rows** (`ShotRules`, carried by `PictureCropRules.shots`):
   `eye_line` 0.33 (a framed figure's top sits a third down: headroom), `close_foot`/`close_side`
   and `medium_foot`/`medium_side` (the air that separates a close from a medium), `band_share`,
   `detail_share`, `edge_air`, `keep_share` 0.99 (the measure's own rounding, `KEPT_MIN`), and
   `upscale_max` (ADR-0094 am.04's ×4). A style states its own `shot_preference`, `shot_rules`,
   and a block's picture part may state its `picture_shot`.
5. **The crop law's geometry is one procedure.** `contracts/shots.crop_window` holds the window
   chooser both crop paths always shared (the largest window of an aspect that keeps the subject,
   then the mattering words, then the anchor); `facts.picture_crop.crop_of` is a reader of it and
   keeps its codes, and `flow.pick_and_crop` reads offers, asks and choices. `test_picture_crop.py`
   is unchanged: that is the proof the move was a move.
6. **A plate never amputates a measured subject.** When the window the reader would draw keeps
   less of a measured subject than `keep_share`, the plate prints the picture whole inside the box
   (`art.picture.whole_fit {why: subject_cut}`) and states the air it leaves. The trust gate
   decides whether a page may *frame a close-up*, never whether a centred crop may cut a figure.
7. **A full-bleed ground is judged on its width.** A ground prints the file's own width across the
   bleed, so the pixels that must hold are the drawn width at the style's density (L2.6's rule),
   not a crop window's: a 460 px cover cannot bleed a 794 px page at 2×, a 1 900 px banner can.
   A detail plate keeps the crop-window test, because its crop is what it prints.
8. **A plate's picture is found by its address.** `contracts/plates.printed_picture` resolves the
   record from the primitive's `src` (lead or body), so the judge and every pass that re-shapes a
   box measure the picture that is actually on the page.
9. **The exhibit's lead is a row** (`ExhibitRules`, D211/G36): the article's own lead photo wins;
   a lettered or marked picture never leads over a photo; in-body pictures lead only when there is
   no printable lead or the story is told in pictures (`gallery_share` 0.75).

## What this amendment cannot yet do, and names rather than guesses

- **An off-centre shot on a detail plate.** The reader draws a detail plate's crop centred
  (`object-fit: cover`, no `object-position`), and the plan has no focal field. A shot that needs
  placement is refused on such a host (`shot.refused {cause: cannot_place}`) and the whole-fit law
  prints the picture whole. FD1's `picture_focal` (a focal share on the picture primitive, drawn
  as `object-position`) is the field that turns those refusals into choices.
- **Lead room.** A subject's facing direction is not a fact, so "air on the open side" is not
  offered (EXTENSIBILITY-GAPS G43).
- **No amputation at a joint.** The facts state a subject box and no joints (a chin, a wrist, a
  knee), so a shot keeps the whole box (`kept` 1.0) and a box the frame cannot hold is refused by
  name (`amputation`); a joint fact would refine it (G43).

## Consequences

- Positive: one procedure, two readers, and every crop a page draws states the shot that chose it.
  On 1 December the plates that cut 20–29 % of a subject now cut 0.004 or none
  (`evidence/sh1/after-1201.json`); a page-end card takes the height of the shot it can hold; the
  art judge measures every printed plate.
- Negative: `ShotRules` is five more numbers a designer may tune, each with its provenance in the
  row's note; a host that cannot place a window states more refusals than before (they are data,
  and the colophon can read them).
- Neutral: no `SCHEMA_VERSION` rises (every field is additive and optional); plans stored before
  this amendment keep rendering, and a plan that states no shot renders as it did.
