# ADR-0085: A publisher's promotion is not the paper's content
- **Status:** accepted by the owner (2026-11-11)
- **Date:** 2026-11-11
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0079 (a boundary locates, it does not decide), ADR-0084 (a page states its head once), ADR-0083, TASK-DK0327, `docs/extension-seams.md`

## Context

The closing run of an item printed under a chip that said **"Also from this
publisher"**: a publisher's own promotion, and — worse — the item's own closing
paragraphs printed under it too, as if the platform had written them. It read as an
advertisement in the middle of the paper, and it invited the reader to leave.

## Decision

The owner's ruling, in their own words:

> *"can we remove also from this publisher — it doesn't add anything and kinda reads
> like an ad and asks u to leave the newspaper to read that."*

In the paper's terms: **a chip that names a publisher over material the reader is
already reading is not furniture, it is a misattribution.** The label goes, and a
closing run's promotion stops printing.

Two independent facts authorise the omission, and neither is enough alone
(`trailer.promo_runs`, extended — the one detector, not a second):

1. **Shape.** The block is the publisher's promotion (`trailer.promo_evidence`). A
   sentence with a link inside it is a sentence; a picture's credit is a caption.
2. **Position.** The block sits in a **closing run of the same publisher**
   (`segments.KIND_CLOSING`, `boundary.closing`). The exclusion records
   `excluded.promo-run {position: "closing", run, blocks, why}` — a removal without a
   record is a silent omission.

ADR-0079's rule is why the label cannot do this work: a boundary **locates** a run; it
never authorises deleting what is inside it. The second fact — the shape — is what
authorises the omission, and the record names both.

The label itself is removed (`segments.LABELS`), not hidden: a closing run that keeps
the item's own words prints under the item (`heads`, `own_title`), and a run that keeps
only the item's photograph prints no chip. **A picture's credit inside the run's span is
not the promotion**: its shape is a caption, so the shape fact is false and it stays.
`credit.separated` (ADR-0084 rule 4) records the page-break case.

## Consequences

### Positive

- `long-read` A4 prints **0** publisher chips, from 3; its phone from 2; `image-heavy`
  from 1 on each shape. Page counts are unchanged on all four snapshots (15/16, 12/12,
  1/1, 5/6) — nothing was pushed to another page.
- The omission is recorded with its two facts, so a reader of a record can see why a
  block did not print.

### Negative

- `excluded.promo-run {position: "closing"}` has **no producer on disk today**:
  `promo_evidence` is false for the closing runs of the four snapshots (their link lines
  are already `excluded.closing-furniture`, a different, older rule). The code path is
  exercised by a fixture, and the register-style caveat applies: a green check does not
  mean the paper emits it.
- No plan on disk draws a picture credit today (0 in all eight, before and after this
  change), so "the credit survives" is a rule-level claim — `promo_evidence` is false
  for a caption's shape — not an observed one on this corpus.

### Neutral

- `_goldens.py` holds A4 plan digests that this change invalidates. The golden re-pin
  belongs to the last to land; this ADR reports the diff and does not re-pin.

## Falsifiers

1. A closing run whose text is the publisher's promotion is excluded, with
   `excluded.promo-run {position: "closing"}` on the run's span.
2. A closing run whose text is the writer's own closing line **prints**, with no record
   — the rule cannot delete whatever is last.
3. A picture's credit inside the run prints: `promo_evidence` is false for a caption,
   and the detector never inspects a block that follows a picture as a promotion.
4. No publisher chip prints anywhere: the sweep over all eight plans counts 0.

## What this does not decide

- **A promotion inside a section still prints** where the writer put it. That is the
  position rule's existing limit (`promo_runs`' own docstring), and it is unchanged.
- **Any UI that would let the owner keep the run.** If a control to restore it is ever
  wanted, it is a setting with a stated default and its own decision.
- **Whether a publisher's forward-looking note is ever content.** A genuine closing
  line is the writer's; a publisher saying what it will publish next is a judgement for
  a later ADR — this one is not a licence to delete it.
- **The chip's replacement.** Nothing prints in its place; a page that is only a
  closing run prints its own head.

## References

- `backend/app/composition/intent/trailer.py` (`promo_runs`, `_promo_row`),
  `segments.py` (`LABELS`, `closing_exclusions`)
- TASK-DK0327; commits for the label removal and the closing position rule
