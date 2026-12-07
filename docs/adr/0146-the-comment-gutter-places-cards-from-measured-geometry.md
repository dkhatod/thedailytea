# ADR-0146: The comment gutter places cards from measured geometry

- **Status:** Accepted (owner, 2026-12-07)
- **Date:** 2026-12-07
- **Deciders:** Dhruv Khatod (owner)
- **Related:** `docs/reader-rebuild-design.md` (Stories and annotations),
  `frontend/src/lib/reader/useMarginNotes.svelte.ts`,
  `frontend/src/lib/reader/ReaderComments.svelte`, TASK-DK0083, TASK-DK0565

## Context

The reader puts a comment card beside the passage it quotes. `useMarginNotes` measures each
passage, `layoutMargin` pushes colliding cards down, and the card is drawn at the offset the
measurement returned. Until now, *when* that measurement ran was decided by a hand-written list of
causes: `replaceWhen: () => [item.title, editingId, hasComments]`.

The list was a second source of truth for what moves the text, and it fell behind. Saving a comment
does not change any of its three entries — the composer and the saved mark both make
`hasComments` true — so nothing re-measured. The new card had no offset, `ReaderComments` fell back
to `tops[id] ?? 0`, and the card was drawn at the top of the reading column while its passage sat
2,000px further down. Reopening the article re-measured everything, which is why the defect looked
intermittent and why it survived review: the same page read correctly a moment later.

This is the third report of one class. TASK-DK0083 fixed a composer that ignored its computed
offset; the next fix added the composer to the cause list; now the saved card, which the list never
named. A list of causes cannot be completed — every fix adds one and the next one is still missing.

## Decision

Placement is driven by the geometry it measures, never by an enumerated list of causes.

1. The placement effect reads the same note list it places, so a mark that appears, leaves or is
   renamed re-places.
2. A `ResizeObserver` watches the reading wrap and every card. Text reflow (a headline, an image, a
   webfont, a larger text size) and a card that grows (an edit, a longer note) re-place without
   anyone naming them.
3. A card that has not been measured is not drawn. It is measured while invisible, so its height
   still counts. A card at the top of the column is never a valid intermediate state, because a
   reader reads it as a comment that left its passage.
4. A control inside a card that has no offset yet cannot take focus, so the composer's field is
   focused one render after it is measured, not in the same tick.

## Consequences

- `replaceWhen` is gone; adding a cause is no longer a step anyone can forget.
- The first frame a card is visible is a frame it is already in place.
- The empty-offset fallback `?? 0` is gone from the card markup: "not measured" and "at the top" are
  now different states.
- A `ResizeObserver` per reader session observes one wrap and one element per comment card. That is
  proportionate to a reading surface, and it disconnects with the reader.
- Placement still measures: it is not derived from the DOM on the server, so the render tests can
  only assert the "not drawn until measured" rule, and the geometry is proved in a browser.

## Alternatives

- **Add the saved mark to `replaceWhen`.** Rejected: it fixes this report and leaves the mechanism
  that produced it. The next cause would be found by a reader again.
- **Key the effect on `marks.length`.** Rejected: an edited note, a longer quote, an image above the
  card, and a larger text size all move a card without changing the number of marks.
- **Hide unmeasured cards with `opacity: 0`.** Rejected: it keeps a ghost in the accessibility tree
  and stays hit-testable, and it dodges the ordering problem instead of fixing it.
- **Re-measure on every animation frame.** Rejected: it burns the reader's frame budget for changes
  that happen a handful of times per article.
