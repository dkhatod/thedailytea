# ADR-0094 amendment 07: a picture offers a cut-out, and states the size its edge holds

- **Status:** accepted (owner-delegated, D218; the manager accepted it as part of the MK1 brief, D223)
- **Date:** 2026-12-02
- **Deciders:** the manager, on the owner's delegation
- **Related:** ADR-0094 and amendments 01 (optional fields), 03 (subject), 04 (enlargement);
  ADR-0121 (the page negotiates with its material); ADR-0122 item 9 (a mask clip states its model and
  its hold); `docs/art-direction.md` §5 and §9–§10; `evidence/models/BRIEF-MK1.md`,
  `evidence/models/KICKOFF-MK1.md`, `evidence/models/DESIGN-MK1.md`

**Merge order.** Amendments 01–06 are accepted; this is the next free number over `20f893b9`.

## Context

Every figure move the owner chose — the atelier's break-out, the cover's figure in front of the
masthead, a contour wrap — begins with one question: *where is the subject, with an edge clean at the
size it prints*. The engine answers the first half. `core/subject_mask.py` runs U-2-Net's small
variant at 320 px and stores the mask at **32 columns**, and that mask is a shape to draw *behind*, not
a cut-out: the style states that it holds `32 × print_px_per_cell` = **256 px**, and its own edge
measures **17–56 px** wide on the 12 hand-picked pictures (measured, BRIEF-MK1). The stated hold is
the eye's refusal: composited on a flat ground at 256 px it shows stair steps, and its band still
carries the ground the picture was photographed against, because an alpha replaces nothing.

A matting model does the second half. BiRefNet-portrait (MIT), IS-Net anime (Apache-2.0) and IS-Net
general (Apache-2.0) run through the `onnxruntime` the subject mask already ships, in 1.2–8 s per
picture on the CPU. The lane reproduced the manager's own `rembg -m birefnet-portrait` cut of the
2040 px Jensen photograph **exactly** (IoU 1.000, the same edge) with no `rembg` dependency, and the
decontamination step below removed the fringe that cut still carried.

## Decision

**A picture's facts offer a cut-out, and the offer states the print size its edge holds, measured from
the plate it ships.**

1. **The field is FD1's, not a second one.** `PictureFacts.cutout: PictureCutout | None` —
   `{url, model, kind, px_w, px_h, holds_px}` — landed with the drawing vocabulary on
   `lane/integration` at `cd97da9d` (D214, ADR-0122 item 9): `kind` is what the cut is *for*
   (`portrait`, `object`, `general`), and an absent `holds_px` means the file holds at its own
   `px_w`. MK1 is the producer and states the measured `holds_px`, so the field is never absent from
   a picture a matte cut. Additive and optional: a stored fact states none, and the page falls back
   to the whole picture. `PictureFacts.cutout_absent` (MK1's addition) states one closed reason when
   an offer was not made: `small_size`, `over_budget`, `model_absent`, `no_subject`, `not_eligible`.
   An offer and an absence are never both stated. The material a row cuts (`photo`, `anime`) stays
   on the row: the offer states what the cut is for, the row states what the model was told.
2. **`holds_px` is a measure, not the file's width.** The plate's edge is measured as the typical
   outside-to-inside crossing of its alpha (a run of partial alpha bounded by a real outside and a
   real inside, along rows and columns; the median). `holds_px = px_w × min(1, hold_tolerance_px /
   ramp_px)`, never above `px_w`. `hold_tolerance_px` is a row at **5.0 px**, measured from the
   accepted reference: the art director passed `jensen-cut.png` on cover A at the size it prints
   there, where its own crossing is 2.8–5 px. A softer matte states a smaller hold, and the page
   refuses a clip above it (`clip.mask_too_small {holds_px, need_px}`) and falls back.
3. **The plate is decontaminated.** A matte states *where* the figure is; the pixels in its band are
   still a blend of figure and the ground the photograph was taken against, and composited on another
   ground that blend is the halo. The stored plate's RGB is solved for the figure
   (`F = C + ((1−a)/a)(C − B)`, `B` a normalised blur of the pixels the matte calls background). The
   plate is lossless WebP, so no lossy alpha frays a hair.
4. **The plate is keyed by what made it.** `digest = sha256(model ‖ sha256(picture bytes))`; the plate
   and its fact live in the disposable derived cache (`DERIVED_PICTURE_DIR/cutouts/`), the plan carries
   only the reference `/cutouts/<digest>.webp`. A model change re-measures loudly; a repeat pass is a
   read, not an inference.
5. **Which model cuts what is a row.** `backend/app/core/models/tools.json` states, per kind: the
   model file (with its md5, licence and size, none of them in git), the material's hosts and stated
   picture kinds, the minimum pixels that can win a cut-out, the resident megabytes it costs, and the
   per-run cap. The first row for the kind whose `peak_mb` fits the run's ceiling and whose file is on
   disk runs; a machine that cannot spare the heavy model states a lighter row for the same kind and
   runs the same code (measured: `birefnet-portrait` 10.9–11.7 GB peak, 5.7–7.7 s;
   `isnet-general-use` 2.2 GB, 1.2 s).
6. **The pass runs where a plan prints, ranked by page (D237).** `scripts/measure_printed.py`
   already measures the pictures a composed plan draws; the matte is a pass there now. The set is
   the plan's printed items, ordered by what the page prints them as — cover, then a feature or the
   lead story, then the rest — and the run states its own ceilings (`MATTE_PER_ROW`,
   `MATTE_SECONDS`) because its set is small and known. A picture a page prints is re-read until it
   states a cut-out or the reason it has none (`DecodePasses.owed_cutouts`), which is how a night
   whose capture predates this pass gains its offers. The ingest-time ranking (`lead_only`, the
   minimum pixels, the material kind) stays as the fallback for a night with no plan yet: one
   source run makes its own allowance, bounded by the rows, and a nightly job that runs many sources
   hands them one (ADR-0094 amendment 07's per-run ceilings are a night's when the caller says so).
   Proven on `day-2026-12-01`: after `measure_printed`, the cover plate and the lead state
   `birefnet-portrait / portrait / holds 1672 px`, the mixed page's 2400, an exhibit's 1400, and the
   pictures the matte refused state `no_subject` or `small_size`.
7. **The plate carries the matte's own resolution.** The plate is the picture at
   `min(picture px, plate_max_px = 2400)`, with the alpha the model measured at its 1024 px input
   resampled to that size. Pixels above the alpha's own resolution are interpolated; the measured
   `holds_px` is what keeps a page from printing them. (The guided-filter refine step of D223 is
   shipped as a row and measured: at 2× it blurs rather than sharpens — Jensen's crossing went 5 → 6–8
   px, and a low `eps` speckles a face — so `refine.method` defaults to `none` and a 4× or 8× upscale
   is a row, not a code path.)
8. **The same matte states the subject.** `capacity.subject` is re-stated from the alpha at full
   resolution (box, coverage, figures, the 32-column shape), with `source: subject.mask.matte` added
   to that closed set. The crop rules read the record they already read; the full-resolution box is a
   better measurement behind the same contract, not a new one.
9. **A run spends what a row allows.** One `DecodePasses` per night (the subject's allowance and the
   cut-out's), threaded through `store_batch` → `measure_changed` → the decode. Per row
   `max_per_run` (4 for a photograph, 8 for drawn art) and per night `max_seconds` and `peak_mb`.
   Real ingest now spends the subject pass too: `store_batch` never passed an allowance before this,
   so no stored night carried a subject (the finding MK1 fixed).

## Consequences

### Positive

- A page can clip a figure and believe it: the offer states the size at which the edge is clean, and a
  page that asks for more falls back with a reason instead of printing a halo.
- A better model changes the offer, never a layout: the row is data, and the digest makes a model
  change re-measure loudly.
- The subject facts on every night improve at no extra model cost, because the same pass measures
  them: the crop rules get a full-resolution box through their existing contract.
- Today's 32-column mask keeps working. Nothing it states changes; a page that clips on it still
  states its own smaller hold.

### Negative

- **The models are 1.4 GB and are not in git.** A machine without them states `model_absent` and
  prints the whole picture: the paper degrades to today, never to a lie. `scripts/fetch_models.py`
  fetches and verifies by md5.
- **A photograph's matte costs ~11 GB of resident memory.** The ceiling is a row, the per-run cap is a
  row, and the pass runs one picture at a time; a smaller machine states the lighter row.
- **`holds_px` is a measure the eye can disagree with.** The tolerance is one row (5.0 px) and the
  evidence names where it came from; a different art direction changes it in data.

### Neutral

- No `SCHEMA_VERSION` bump: every field is optional, every stored plan still validates and draws
  identically, and the reader ships with the composer.
- `backend/app/curated/` is a gated tier: this ADR is the gate's document and merges with the code.

## Alternatives considered

- **Keep U-2-Net and store the mask at 512 columns instead of 32.** Sixteen times the bytes, one
  constant, no model change — and it loses: the model's own output is 320 px, so its edge stays 17–56
  px at any column count. The model's resolution is the ceiling, not the storage.
- **Threshold the alpha hard (a > 0.5 → 1) and ship a 1-bit mask.** Crisp and tiny, and it bites the
  edge: fingers, hair and anti-aliasing all go (the old mask's stair steps on the sheet are exactly
  this failure).
- **Store the plate at the picture's own size (2040 px) and call it a 2040 px hold.** Four times the
  bytes for interpolated pixels the model never produced (3.7 MB vs 1.0 MB for the same edge), and it
  promises a hold the bytes cannot keep.
- **Add `rembg` as a dependency.** It is MIT and does the same inference, but it brings pooch, a
  downloader and a second model directory for four pre/post-processing lines; `onnxruntime` is already
  a dependency and the rows state each file's md5.

## References

- `docs/data-model.md` (the fact family), `docs/art-direction.md` §5 and §9–§10
- `backend/app/core/matte.py`, `backend/app/core/models/tools.json`,
  `backend/app/curated/contracts/picture_cutout.py`, `backend/app/services/cutout_store.py`
- `evidence/models/KICKOFF-MK1.md` (the measured probes), `evidence/models/DESIGN-MK1.md` (the design
  packet), `evidence/models/EXIT-MK1.md` (the evidence)
- The manager's proof of concept: `harness-local/review/cover-2026-12-02/assets/jensen-cut.png` and
  `shot-r5.png`
