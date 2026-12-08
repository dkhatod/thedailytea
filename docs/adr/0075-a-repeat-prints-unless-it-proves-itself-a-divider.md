# ADR-0075: A repeat prints, unless that occurrence proves itself a divider

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

> **Historical proposal:** the repeat policy below is superseded by accepted
> [amendment 03](0075-amendment-03-image-repeats.md). Its implementation is pending. This document
> remains the record of the earlier reasoning.

- **Status:** **superseded** by accepted [amendment 03](0075-amendment-03-image-repeats.md). Historical
  record of the earlier reasoning; do not implement from this file.
  [amendment 1](0075-amendment-01-a-divider-is-deleted-wherever-it-appears.md)** — a divider is
  deleted wherever it appears, not only after a first print
- **Date:** 2026-11-11
- **Deciders:** owner (policy), agent (implementation)
- **Related:** ADR-0074 item 6 (superseded in part by this ADR), `docs/studies/slice-state.md` §4.1

## Context

ADR-0074 item 6 made identity the whole test: a later occurrence of a picture already printed, in
the same item, was the publisher's paragraph separator — not content — so it was removed and its
space collapsed. That rule answers a real need: publishers do drop one image into a long piece to
break it up, and printing the same rule twice reads as a mistake.

It overreaches, because **identity is not evidence of intent**. A chart discussed twice, a map
repeated beside its own paragraph and a photograph deliberately reused all repeat one identity and
are content. Under item 6 the second copy was invisible and removed from picture accounting, so a
real picture could vanish with a record that said "separator". Two further facts made that unsafe:

- the frozen image blocks carry `kind`, `url` and sometimes `alt`, with **no populated caption or
  credit field**. A caption would have been positive evidence that an occurrence is content — but
  the *absence* of one is not evidence that it is decorative, so item 6 could not be repaired by
  adding a caption test to these inputs;
- `terms.asset_identity` percent-decoded the URL before splitting it at `?` and `#`, so
  `…/a%23b/one.png` and `…/a%23b/two.png` collapsed to one identity. An identity that is not unique
  cannot be evidence for anything.

## Decision

We will keep a repeated picture and suppress one only on **positive evidence about that
occurrence**. Concretely:

1. `terms.asset_identity` parses structure on the **raw** URL and percent-decodes only the path.
   Two distinct pictures stay two identities; a signed resize parameter stays one picture.
2. A later same-identity occurrence inside one item **prints** by default, and the engine records
   `Reason("repeat", "picture.repeat-kept", {identity, block, first_printed_at_block})`.
3. Suppression needs one of two signals, measured on that occurrence:
   - an explicit `alt` or `role` naming a divider, rule, separator or ornament;
   - a stated shape that is a thin wide strip (`height ≤ 100` and `width/height ≥ 4`).
   Everything else prints. "No caption" and "no credit" are not signals.
4. The first occurrence still prints, and the walk runs against what has **printed**, so a copy
   whose earlier occurrence was dropped still prints.
5. `picture.repeat-kept` is an observation, not a refusal: it rides the contract, the plan and the
   build report with a count per shape, and it is listed in `RECORDED_CODES`, so the gate stays
   green with the record present.
6. A kept repeat is a picture like any other: it is a source block and, when drawn, a printed block,
   so it stays on the printed side of `printed + excluded = source`.

## Consequences

### Positive

- A real picture can no longer disappear on identity alone, and the reason it stayed is recorded
  with the block, the identity and the block whose picture printed first.
- A reader seeing one photograph twice is something the build report counts, not something a rule
  hides.
- The `%23` collision is fixed before identity is used as evidence for anything.

### Negative

- Every divider this corpus carries is one 600×157 asset (3.8:1). It satisfies neither half of the
  shape test, so it now prints — measured as one kept repeat on `long-read` and two on
  `image-heavy`, with break reasons moving on five pages and no page count or role changing. The
  shape bound is narrower than a real publisher's rule; widening it is a decision for evidence, not
  a tweak to make the corpus pass again.
- A divider that carries neither an `alt` nor a stated shape prints, and two pictures stacked read
  as "two assets happened here".

### Neutral

- `separator.repeat` remains the code for a suppressed divider, with the same parameters. A
  suppressed divider still claims no boundary, still closes the space, and still counts as no source
  block.

## Falsification

`backend/tests/test_composition_dividers.py` carries both directions: a square repeat prints, no
shape means no suppression, a 12:1 strip is suppressed, a 900×300 banner is not, an explicit
divider `alt` is evidence on its own, and a kept repeat is counted on the printed side.
`test_composition_slice.py` proves the count reaches the build report and does not block.

