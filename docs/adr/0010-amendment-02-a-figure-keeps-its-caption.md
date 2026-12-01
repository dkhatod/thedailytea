# ADR-0010 amendment 02: a figure keeps its caption, and a body picture states where it sits

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: **draft** from the PICTURE SOURCING build (C1). Gated: `backend/app/plugins/`,
  `backend/app/curated/` and `docs/` are gated doc triggers (`harness/harness.toml`). A human
  merges it with the code.
- **Date:** 2026-12-01
- **Deciders:** agent (the record and its tests); owner for the shape the photo essay reads.
- **Amends:** ADR-0010's block set, additively. The six block kinds stand. The `image` block gains
  one optional field, and a body picture gains one record beside the block.
- **Related:** `docs/picture-facts.md`; ADR-0088 amendment 22; ADR-0094 amendments 01–04;
  `docs/art-direction.md` §5 and §8.

## Context

A story's `<figure>` is transparent to the block walk today (`app/plugins/blocks.py`). Its
`<img>` becomes an `image` block and its `<figcaption>` text becomes a **paragraph** — so a
photo editor's caption prints as body prose, and a credit-only line is dropped as chrome. The
photo essay cannot be built on that: it needs the caption beside its picture, the credit as a
field, and the picture's place in the read.

Three facts make this a decision:

1. `body` is in `content_hash` (`STABLE_FIELDS`). The caption text moves from a paragraph block to
   the image block, so the stored block list changes once, at the next version. The text is not
   lost, and no word count is added: a caption names an item without adding body minutes
   (`contracts/minutes.py`).
2. `caption` already names a measured fact on `PictureCapacity`: the share of a frame that carries
   **burned-in** lettering. The figure's words must not take that name on a block, or one word has
   two authorities. The plugin block states `figcaption`; the record states `caption`.
3. `Picture.credit` is the source's stated credit on the picture. A credit parsed out of a caption
   is a different fact, so it lives on the body record and never fills `Picture.credit`.

## Decision

- **The plugin SDK keeps the figure.** `blocks.py` tracks `<figure>` depth and attaches the first
  `<figcaption>`'s text to the figure's first `<img>` as `figcaption`. The caption does not print
  as a paragraph. The SDK decides nothing about what the words are: no credit rule, no cleaning.
- **`BodyBlock` gains `caption: str | None`**, and only an image block may carry it (the same
  validator shape as a quote's `by`).
- **A body picture is a record a consumer reads**: `BodyPicture` with `picture` (unchanged),
  `caption`, `credit`, `position`, `dedupe_key`, and `unmeasured_reason` read from the picture's
  facts. The drop record `BodyPictureDrop` states one `Reason`.
- **The credit split is one label table** in `facts/pictures.py`, widened from the label list
  `facts/frame_signals.py` already uses for a standalone credit line.
- **The dedupe is `photo_key`**: the lead photograph at another size is one photograph.
- **Both new fields are additive and optional: no `SCHEMA_VERSION` bump** (ADR-0094 amendment 01's
  rule). An older payload states no `figcaption`; an older body states no caption.

## Why not the alternatives

- **Reuse `caption` on the block.** It already means the burned-in band's share on the same picture
  dict, which ingest writes. One word, two meanings, one silent drop (`_unit` refuses a string).
- **Parse the credit in the plugin SDK.** It puts a judgment in the walk and a second copy of the
  label vocabulary beside `frame_signals`. The SDK emits the source's words; the facts layer names
  the credit.
- **Drop a captioned picture from the body list when it repeats the lead.** The record is a fact
  about the story. A consumer that wants only new pictures reads `dedupe_key`; a consumer that
  wants the reason reads the drop.

## Consequences

- A page shape reads one record per in-body picture and states its own earning rule. The photo
  essay's rule (three at `column_figure`, one at `half_page`) is the shape's, not the record's.
- `content_hash` moves once for a body with figures. That is a new version of an item, never an
  update of a stored one (the immutability invariant stands).
- A caption no longer counts as body prose, so a body's printed words can fall by the caption's
  length. The caption prints beside its picture instead.
