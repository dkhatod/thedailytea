# ADR-0075 amendment 01: a divider is deleted wherever it appears

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

> **Historical proposal:** accepted [amendment 03](0075-amendment-03-image-repeats.md)
> supersedes this proposal's repeat and divider-classification policy; its implementation is
> pending. This document preserves the earlier reasoning and measurements.

- **Status:** **superseded** by accepted [amendment 03](0075-amendment-03-image-repeats.md). Historical
  record; its measurements and reasoning stay, its rule does not.
  records it, and a human merges it with the code. It amends
  [ADR-0075](0075-a-repeat-prints-unless-it-proves-itself-a-divider.md); it does not replace it.
- **Date:** 2026-11-11
- **Deciders:** owner (policy), agent (implementation)
- **Amends:** ADR-0075 items 3, 4 and 5 of the Decision, and the shape bound they state. ADR-0075's
  default — a repeat prints unless *that occurrence* proves itself a divider — stands.
- **Related:** `docs/studies/slice-state.md` §4.1 (rewritten to this rule), ADR-0074 item 6
- **Artifacts:** `harness-local/slice/out*` (git-ignored: `contract-{a4,phone}.json`,
  `plan-{a4,phone}.json`, `dom-{1440,390}.json`), surface `a38344e4`, revision `c02cd45` + this
  change. The numbers below are bound to that round; a clone cannot reproduce them without the
  frozen material.

## Context

ADR-0075 said a repeated picture prints **unless that occurrence proves itself a divider**, and it
kept one thing from ADR-0074: *the first occurrence still prints*. The reason was that a rule with no
record of a first print could delete a picture on a guess.

The measured cost of that rule: `image-heavy` A4 page 7 printed a 172.1px strip immediately above a
219.2px graphic, because the strip was that asset's first occurrence. Two stacked pictures read as
"two assets happened here" — which is the opposite of what a divider is for. The count of occurrences
was never the question; the question is whether *this block* is a divider.

Two facts from the same round made the decision cheap rather than risky:

- the evidence was already structured as `_divider_evidence`: an explicit `alt`/`role`, or a shape;
- the shape test was calibrated **in rendered pixels** in the previous commit (`c02cd45`), and every
  publisher divider in this corpus renders 172.1px tall at 3.82:1 while the nearest picture that must
  keep printing (`image-heavy` block 28) renders 219.2px at 3.0:1.

## Decision

1. **Divider evidence is evaluated for every image block, before the repeat bookkeeping.** A block
   that carries it is suppressed — first occurrence or fifth — as `separator.divider`, and it does
   not become a "first print" for a later copy of the same asset.
2. **The evidence is unchanged in kind and rendered in its numbers:** an explicit `alt` or `role`
   naming a divider, rule, separator or ornament; or a rendered aspect ratio ≥ 3.5:1 with rendered
   height ≤ 180px. The height is what the surface draws at the full column width
   (`column_w * h / w`), not the asset's own height: a 600px-wide asset is upscaled to the 657.6px
   column and costs the page 172.1px, not 157px. ADR-0075's `height ≤ 100` / `width/height ≥ 4`
   bound is withdrawn: it was written in source pixels, and no publisher divider in this corpus met it.
3. **The record is `separator.divider`** with `identity`, `block`, `height_px`, `ratio` and
   `evidence` (`alt`, `role` or `shape`). `separator.repeat` is deleted, not aliased: one meaning,
   one code. A repeat without evidence keeps printing, with its `picture.repeat-kept` record.
4. Items 5–6 of ADR-0075 stand. A kept repeat is a picture on the printed side; a suppressed divider
   is on **neither** side of `printed + excluded = source`, and its space collapses with no mark.

## Consequences

### Positive

- A page no longer carries a rule above a graphic just because the publisher used that asset once.
- One reason code for one meaning, and the record states the rendered numbers it was decided on, so a
  reader can check the claim against the plan.

### Negative

- The shape half deletes wide *screenshots* as well as rules. Four of the eight pictures this
  amendment newly deletes are screenshots (`long-read` blocks 55, 57; `image-heavy` blocks 57, 59) at
  4.09:1–4.65:1. Every one of them was already `pagination.picture-below-floor` — shorter than the
  184.1px floor at the column, so the paper had already recorded them as unreadable at the measure.
  A second signal would be needed to keep them; that is a decision for the owner, not a tweak here.
- A rule that appears once is now invisible, so a publisher who used a divider deliberately as the
  only mark between two halves gets no mark. That is the owner's chosen trade.

### Neutral

- Page counts moved on two snapshots (`long-read` A4 11 → 10, `image-heavy` A4 16 → 14, phone
  24 → 23); no page became thin or unbalanced, and the accounting balances on all eight records.

## Falsification

`backend/tests/test_composition_dividers.py`: a divider-shaped image that appears **once** is
suppressed; a repeat of one is suppressed with the same code; a repeat without evidence prints and is
recorded as `picture.repeat-kept`; a 1.5:1 photograph prints once and, repeated, prints again; the
`image-heavy` p7 pair loses the strip and keeps the 219.2px graphic; the accounting balances with a
deleted divider; a divider claims no boundary and opens no page. `test_composition_slice.py` proves
the fixture's divider is deleted on its own `alt`, that the record carries `height_px: null` when no
shape reached the engine, and that nothing blocks.

## What this does not prove

- the look of any page (no capture was taken in this pass);
- the phone drawn boxes of `long-read` and `image-heavy`: the measured round alternates between two
  plans there (the same two at `c02cd45`), so their phone numbers are plan-level, not drawn-page.
