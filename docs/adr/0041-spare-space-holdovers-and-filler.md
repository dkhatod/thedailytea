# ADR-0041: Spare space takes holdovers, then whole fillers; never more pages

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted; its filler and pull-quote decisions are withdrawn by ADR-0060. Holdovers remain a design note, not a plan. |
| **Date** | 2026-11-01 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0100, TASK-DK0101, TASK-DK0075; ADR-0032, ADR-0033; `docs/composer-extensibility.md` §3 (E4, E5), §5, §6; `docs/composer-design.md` §6, §10, §12; `docs/extension-seams.md` §2.8 |

## Context

Sections end ragged: `page_fill` warns when a page is short, and nothing fills
it. Stories the reader did not get to (holdovers) are lost when they age out of
the window, because `select()` cuts them as `cut_window` before the ranker sees
them. `composer-design.md` §10 designs a soft bottom with filler, but it was
never built. The write path assumes every placement came from a selected
`(section, block)` pair, so an item placed any other way has no row.

## Decision

1. **A fill pass runs after a section's walk.** It fills each gap of at least
   3 rows, in this order: holdovers (by the section's own ranker; score as a
   tiebreak only) → today's unplaced short items → whole filler units →
   pull-quotes.
2. **Holdover admission** has its own age rule, applied before the window
   filter. A holdover never displaces a fresh item, **never adds a page**, and
   ADR-0033's budget stays a cap. There is no `extend` mode.
3. **Filler restraint:** one filler unit per page; it covers at least 60% of
   the gap; never on the paper's last page; never on page 1 below the lead's
   deck; body text is never clipped.
4. **Pull-quotes** use the deterministic rule in `composer-design.md` §10. They
   do not use the reserved `Summarizer` seam.
5. **The write path** gives a placed-without-selection item its own entry and
   a structured reason: `promoted_holdover` (`{age_days}`), `filler`
   (`{source}`), `pull_quote` (`{from_item}`).
6. **Reader settings:** "Fill spare space with unread stories from earlier
   editions" (on) and "Close short pages with briefs and quotes" (on).
   *Advanced:* holdover maximum age (7 days) and most per edition (4).

## Consequences

### Positive
- Pages close; an unread story gets a second chance; the paper does not grow.
- Every placed item still says why it is there.

### Negative
- A new composition stage and three reason codes (gated: contract tests and the
  reason appendix).
- Determinism must hold across the extra pass (tested).

### Neutral
- After filler, `page_fill` becomes a target (within 1 row), not a warning at 4.

## Alternatives considered

- **Pool promotion:** the budget shed cuts from the tail, so a promoted item
  is cut again, and it takes slots from fresh items.
- **`extend` (add pages for holdovers):** breaks ADR-0033 and the finite paper.
- **Clipped briefs:** rewrites text (`composer-design.md` §12).
- **Summarizer pull-quotes:** touches a reserved seam for no gain over the
  deterministic rule.

## References

- `docs/composer-extensibility.md` §5, §6
