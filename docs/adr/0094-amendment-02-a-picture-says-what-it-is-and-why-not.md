# ADR-0094 amendment 02: a picture states what it is, and why it holds no number

- **Status:** Draft (a human merges this with the code; the owner owns the kind vocabulary)
- **Date:** 2026-11-30
- **Deciders:** the owner
- **Related:** ADR-0094 (a picture states what its pixels are), ADR-0094 amendment 01 (an
  optional field needs no schema bump), ADR-0088 (the curated engine's contracts),
  `docs/curated-edition-design.md` §13 "Pictures (owner, 30 November 2026, evening)",
  `harness-local/agent-workflow/evidence/picture-sourcing/DESIGN.md` §§1-4 and
  `EXIT-BUILD-1.md`

**Merge order.** Amendment 01 of ADR-0094 is the optional-field rule this one relies on. This is
the next free number checked over the base `e93c4601`.

## Context

ADR-0094 gave every picture a measured size, sharpness, contrast, colour, focus point and the
`whole` trio. Two questions stayed unanswerable, and both blocked a page:

1. **What is it?** §13 says "every item carries the best picture its source offers, measured, with
   its kind known (photograph, title card, avatar or logo, screenshot, video still)". `Picture.kind`
   existed, but only a source or an adapter could state it: a video said `video still`, and nothing
   else said anything. On the 13 real days of the corpus, 137 items led with an avatar, a writer's
   headshot or a logotype, all refused under the single code `beacon`, which is a *counter's* name
   for a broken frame. So the opener could not refuse "an avatar as a lead" in words the owner
   asked for, and a title card could not be kept away from its own headline.
2. **Why does it hold no number?** One code, `missing_file`, covered three different events: a run
   that would not spend the bytes (`MAX_DECODE_BYTES = 3 MB`), a run whose allowance was spent, and
   a file that is genuinely gone. 204 items on the 13 real days read as broken files; heavy-14's
   lead answers `Content-Length: 4 457 951` and is a photograph, not an absence. A budget is not a
   fact about a file, and a page that cannot print the difference cannot be curated.

## Decision

We will state the kind where the facts can measure it, and state *why* a picture holds no number.
Both are additive optional fields: **no `SCHEMA_VERSION` bump** (ADR-0094 amendment 01's rule).

- **`PictureKind` gains three measured members**: `avatar_or_logo`, `title_card`, `animated`. The
  existing six (`photograph`, `key art`, `video still`, `sleeve`, `screenshot`, `illustration`) stay.
  A kind is measured from facts the engine already holds, never guessed:
  - `animated` — the file's own frame count (`n_frames > 1`), carried as `PictureCapacity.animated`;
    `None` is "not measured", which is not `False`.
  - `avatar_or_logo` — the source's own name for the file (the chrome labels `is_beacon` already
    reads, read narrowly, plus the writer's-headshot rule), never a square shape: a 400×400
    photograph is a photograph.
  - `title_card` — the card rule already calibrated on lettering over a flat ground
    (`CARD_FLAT`, `CARD_INK_MIN/MAX`). No OCR, so the card measure cannot prove the letters are
    *this* item's words; the veto ("never beside its own head") is therefore applied to every
    `title_card`, which is over-inclusive on purpose.
- **A stated kind always wins** over a measured one: a derivation never overwrites a fact, so the
  video adapter's `video still` is untouched and a payload cannot invent vocabulary.
- **`photograph` and `screenshot` are not inferred.** The absence of marks is not a photograph (a
  foggy landscape and a chart both measure flat), and no text measure exists yet. A picture the
  facts cannot name states `None`, and a style row reading `kind` treats `None` as "not known".
- **`PictureAffordance.unmeasured_reason`** is a closed set, `refused | skipped | absent`. It says
  why a picture holds no number and never that it is broken. The refusal code stays `missing_file`
  for a frame the page cannot draw, so no existing reader changes; the reason is what a critic or a
  style row prints. A measured picture states no reason: a reason without an absence is a second
  truth.
- **`PictureCapacity.px_source`** is a closed set, `decoded | header | address | stated`: the trust
  behind `px_w`/`px_h`. A size read from a file's own header (a 64 kB range read,
  `core.image_size.size_of`) is not the same fact as a claim in a feed, and ADR-0094's rule that a
  decode outranks a claim needs the two to be distinguishable.
- **`MAX_DECODE_BYTES` rises from 3 MB to 8 MB.** The ceiling is the direct cause of 204 reasons: a
  refused read leaves the size unset, and an unset size reads as a missing file. 8 MB covers the
  real leads this rule measured (4 457 951 bytes for heavy-14's Verge lead), and a larger file now
  keeps its header size and says `refused` instead of `missing`.
- **`refused` and `skipped` are different reasons**: a byte ceiling (or a refused allowance) is
  `refused`; an address already read, or an allowance spent, is `skipped`.

These fields are data paths for FormPredicate (`facts.picture.kind`,
`facts.picture.facts.affordance.unmeasured_reason`, `facts.picture.facts.capacity.px_source`), so
the opener's refusals are style rows, not code.

## Consequences

### Positive

- An avatar, a headshot or a logotype can be refused as a lead with a reason, and a title card never
  prints directly under its own headline: both are rows over one measured fact family.
- A run that chose not to read a picture no longer reports the file as gone, so the count of
  "missing" pictures becomes a count of missing pictures.
- A size read at a range read's price says where it came from, so a critic can tell a claim from a
  measurement.

### Negative

- One more decode per large picture: a file up to 8 MB is read whole where a 3 MB ceiling used to
  skip it. Bounded by `MAX_QUALITY_PER_RUN` as before; the byte cost per run rises for pictures
  between 3 and 8 MB.
- A payload stored before this amendment states no `px_source`, no `animated` and no
  `unmeasured_reason`. They fill the next time the item changes (amendment 01's re-run rule), so a
  census of old days shows `None` where a fresh ingest would show a fact.
- `title_card` is over-inclusive (it cannot read the letters), so a poster that is not this item's
  card is vetoed the same way. The consequence is a page that does not repeat a title, never a
  false claim about the picture.
