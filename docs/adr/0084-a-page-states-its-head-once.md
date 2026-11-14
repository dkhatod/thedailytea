# ADR-0084: A page states its head once, and a boundary may locate but not outrank

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.
- **Status:** **accepted by the owner** (2026-11-11). The code is `716ee0df` · `eba987fc` · `1f9532ce` ·
  `f45d4bc1` · `3f5fce17`; each of the four rules has its falsifier and its sweep.
- **Date:** 2026-11-11
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0321, ADR-0079 (a boundary locates, it does not decide), ADR-0083 (a split block reaches the reader as written pieces), `docs/composition.md`, `frontend/src/lib/layout/fromPlan.ts`, `scripts/slice/surface/slice.{js,css}`

## Context

Four defects were found in one evening of reading the composed paper in a browser,
and each was a boundary outranking the evidence of what it bounded. They share one
shape: a device that exists to *locate* something — the page head, the opener, the
run label, a credit — was allowed to *decide* what the reader is told, or to be
asserted where the source said nothing. The numbers below are from the drawn page,
not from the plan.

## Decision

### 1. A page states its head once

**Wrong, before.** `long-read` A4 page 1, live slice surface: the title "On having
zero motion" printed **three times** — `SPAN.running` at 13.5px (y=109), `H2.head` at
46px (y=181), and `P.opener` at y=449, under the deck and the byline. The plan handed
the surface an `as-title` opener whose title was the page's own head, and `openerView`
printed it.

**Rule.** An opener whose name is the words the page already states is refused. The
**plan** makes that call, because the plan is the only party that knows the page's
head: `subheads.carries_opener(rows, at, owner, head)` (`plan.py` computes
`heads.head_words` one statement earlier and passes it). A renderer cannot make this
claim — `openerView` receives a row and an opener, never the head — so a check there
would re-derive the head in a second place.

**Falsifier.** Over all eight plans, no opener names the words its page states as the
head; live page 1 shows exactly the running head and the head; an opener naming
*different* material still draws ("Also from this publisher", page 11). Tests:
`test_no_page_prints_its_own_head_twice_in_any_plan`,
`test_a_page_that_states_its_head_prints_no_opener_naming_it`.

**Does not decide.** Whether a head may also appear in a marginal device (a rail, a
gallery thumbnail), or that `.running` furniture is a second statement; both are
outside the body's reading flow.

### 2. An opener names new material, not a numbered subhead

**Wrong, before.** "4 — Sacred margins", a section of the story it sat in, was marked
`section_opener` and drawn as one: **30px, sans, `letter-spacing: 2.4px`, uppercase,
in the accent**, so a subhead read as a headline and announced a second piece where
none began. The same words printed as body type elsewhere (15px, serif, normal
tracking).

**Rule.** A `section` piece's first block is `kind: "heading"` and prints no opener
(`subheads.is_subhead`). The surface sets it at a **subhead step**: 18px serif,
semibold, sentence case, no tracking, no transform, ink, one row above, flush left
(`slice.css .subhead`). A genuinely new piece keeps its opener.

**Falsifier.** Plan rows state `heading` and carry no `section_opener`; the drawn
element computes no uppercase and no tracking, at a size between body (15px) and the
smallest head (24px); a real opener is still distinguishable on the same page. Tests:
`test_composition_subheads`, `test_composition_gate_integrity` (the mixed-page test
was changed, not relaxed: it had asserted the overturned model).

**Does not decide.** Whether the subhead step should be a stance token rather than a
number in `slice.css`; whether a subhead may carry its numeral, or `h2` versus `h3`;
how many levels a subhead has.

### 3. A boundary may locate; it may not outrank what it locates

**Wrong, before.** `long-read` A4 page 11: picture (438.6px), then the run label
"Also from this publisher" at 30px uppercase, then the picture's own credit — 20px of
type separated from its plate — and only then the run's text.

**Rule.** An opener that prints *before* its run lands on the run's first row a reader
reads *as* the run, skipping a credit bound to the picture above it
(`subheads.opener_block`). A run that opens with its own credit keeps it. The run
label is a **label**, not display type: 18px serif semibold, sentence case, no
tracking, quiet ink, a hairline rule above — the extended ADR-0079 rule, applied to
the opener and to the run label.

**Falsifier.** Over all eight plans, no `prints: "before"` opener sits on a credit
under a picture, and the check fails if it counts no openers; live page 11 reads
image → credit → opener → text; the opener computes no uppercase and no tracking.
Test: `test_no_opener_lands_on_a_pictures_credit_in_any_plan`.

**Does not decide.** Whether a picture printed inside a run may precede its opener;
whether a credit may move with its picture across a page break (see below).

### 4. An uncertain association is recorded, not asserted

**Wrong, before.** A credit was decided by shape — a short line under a picture, a
wire name, a `" | "` — and stated as fact. The source payload carries `kind`, `text`
and `url` only: **no caption field exists**, so every credit the paper detects is an
inference. A page break could also land between a picture and its credit, and the
plan drew the credit as body text and said nothing.

**Rule.** A credit the source did not state carries
`unverified: {kind, "credit.shape-only", params: {block, under, chars}}`; a credit
whose picture prints on an earlier page carries
`unverified: {kind, "credit.separated", params: {block, picture, page, picture_page}}`.
Both are **records, not moves**: nothing is reordered. A code whose only producer is a
fixture says so in its register row (`vocabulary_growth.py`, family N) — `exercised`
means a test makes the code appear, never that the paper emits it.

**Falsifier.** A fixture with a stated caption: no record, credit still bound; a
fixture with a shape-only credit: the record present **and** the opener still moves off
it; a separated credit: both pages named; the eight-plan sweep prints both counts — today
**2** shape-only (both `long-read` A4) and **0** separated. Tests:
`test_composition_subheads`, `test_composition_vocabulary`.

**Does not decide.** Whether a caption becomes a block kind or a parser field. That is
a **seam** change (`docs/extension-seams.md`) and needs its own ADR; no field was added
here.

## Consequences

### Positive

- One author per statement: the plan states the head, the piece, the run, and the
  uncertainty; renderers draw what they are handed.
- Every refusal is visible in the plan as a structured record with parameters, and
  every record names the test that makes it fire.
- The three failures a reader notices first — a headline twice, a subhead that looks
  like a headline, a caption under a label instead of under its picture — are now
  falsifiers over all eight plans.

### Negative

- `credit.separated` has **no producer on disk**: `long-read`'s phone plan prints no
  credit row at all, so the rule fires only from a fixture until the paginator keeps a
  credit with its picture. A green register row does not mean the paper emits it.
- The subhead step is a literal in `slice.css` rather than a stance token, so it can
  drift from the type scale.
- The opener's placement now depends on the page's rows, so a page whose rows are
  incomplete states the opener on a credit it cannot see.

### Neutral

- `plan.py` did not grow: the head moved one statement earlier and the extra arguments
  ride calls it already made (596/596).

## Alternatives considered

- **Refuse the duplicate head in `openerView`.** Rejected: the surface has no access
  to the page's head, so it would re-derive it — a second author for one statement.
- **Drop the section mark's row.** Rejected: it is a source block the ledger accounts
  for; dropping it is silent omission. It prints, as a subhead.
- **Keep the 30px label for run boundaries.** Rejected: a label that outranks what it
  labels is ADR-0079's failure, and the reader paid 30px of display type for a
  publisher's name.
- **Add a `caption` field to the parser.** Rejected for now: it is a seam change and
  needs its own ADR; recording the uncertainty is the reversible step.

## What this defers

1. **A caption as a block kind or parser field** — `docs/extension-seams.md`, own ADR.
2. **Keep a credit with its picture across a page break** — the paginator's
   keep-with-next; it is the real producer of `credit.separated`.
3. **A stance token for the subhead step** (`--dt-subhead-px`) so it is chosen with
   the paper's scale, not written in one surface's stylesheet.
4. **`frontend/src/lib/reader/PlacedSheet.svelte` is 903 lines against 888** — not this
   decision, and one line short of its budget after whoever holds it is done.

## References

- `backend/app/composition/intent/subheads.py`, `plan.py`, `vocabulary_growth.py`
- `backend/tests/test_composition_subheads.py`, `test_composition_gate_integrity.py`
- `scripts/slice/surface/slice.js`, `slice.css`
- TASK-DK0321 commits: `716ee0df`, `eba987fc`, `f45d4bc1`, `a8882bda`, `3f5fce17`
