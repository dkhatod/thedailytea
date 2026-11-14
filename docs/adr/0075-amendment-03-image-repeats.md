# ADR-0075 amendment 03: suppress repeated pictures without calling them dividers

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner for policy. Implementation and verification are pending;
  this ADR does not claim that the current code or its tests conform.
- **Amends:** [ADR-0075](0075-a-repeat-prints-unless-it-proves-itself-a-divider.md) and its
  [first](0075-amendment-01-a-divider-is-deleted-wherever-it-appears.md) and
  [second](0075-amendment-02-a-name-decides-and-a-shape-needs-a-repeat.md) proposed amendments.
  Those proposals remain as historical records, not the current proposed repeat policy.
- **Related:** [ADR-0072 amendment 01](0072-amendment-01-vocabulary.md),
  [ADR-0074](0074-the-picture-pays-and-the-cue-names-its-block.md).

## Context

Earlier proposals tried to decide whether a repeated image was a divider. A repeated photograph or
screenshot may be content; its shape and repetition do not prove the publisher intended a divider.
The owner nevertheless does not want the same image printed more than once in one article, or known
ornamental dividers printed. These are separate decisions and need separate reasons.

## Decision

1. Suppress a known divider wherever it appears, including its first occurrence. Record the evidence
   and a divider reason. Shape or repetition alone does not establish that an image is a divider.
2. Within one article, print the first eligible occurrence of an image at most once. Suppress later
   occurrences known to be the same image as repeats, not dividers. Record the suppressed occurrence,
   its identity, and the earlier printed occurrence. An earlier excluded occurrence is not a print.
3. Do not use this rule to suppress an image across articles. A later edition-level decision may
   address cross-article repetition, but this proposal does not decide it.
4. Resolve image identity conservatively. Do not equate distinct paths or query-addressed assets
   merely because a normalization could make them match. Apply provider-specific transformations
   only when they are known to preserve asset identity. If sameness is uncertain, preserve the
   occurrence; do not silently suppress it.
5. Keep an audit of every source occurrence, including suppressed dividers and repeats. A separate
   printable-picture count may exclude dividers, but must not erase their source occurrences from
   reconciliation. Each occurrence is printed or explicitly accounted for.

This policy does not decide how to select a lead image, promote it, crop it, or place it. It does
not classify an advertisement as a divider. Other exclusion rules retain their own reasons.

## Tradeoff

An unnamed divider without reliable divider evidence may print once as an ordinary image. That can
leave unwanted decoration in a page; repetition alone cannot identify it as a divider. Review the
rendered edition and the source evidence before widening the detector. This is a known tradeoff,
not a claim that every unnamed image is content.

## Evidence required for implementation

- A named divider is suppressed even on its first occurrence and remains in source accounting.
- A photograph and a wide screenshot each repeated in one article print once; their later
  occurrences are recorded as repeats, not dividers. A first occurrence excluded for another reason
  does not count as an earlier print.
- The same image in two articles is not suppressed by this rule. Distinct assets remain distinct,
  including case-sensitive paths, identity-bearing query parameters, and encoded path delimiters.
- A known equivalent provider wrapper is recognized only with evidence. An uncertain identity is
  retained and visible in the report.
- The complete source ledger reconciles printed and explicitly suppressed occurrences, and the
  rendered edition is checked at both widths. Tests must fail under the prior repeat policy.

These are implementation acceptance conditions, not claims that the current code or captures pass them.
