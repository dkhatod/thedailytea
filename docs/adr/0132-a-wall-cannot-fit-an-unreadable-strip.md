# ADR-0132: A wall cannot fit an unreadable strip

- **Status:** proposed
- **Date:** 2026-12-03
- **Deciders:** The Daily Tea maintainers
- **Related:** TASK-DK0539, ADR-0120, ADR-0121

## Context

A wall can have only a few pixels left beneath its screens. The strip previously forced its picture height to one pixel even when the strip's own timecode could not fit. A phone composition then asked for a negative timecode width, and validation refused the whole edition. A wide strip with too many items can also lack the width each frame needs.

## Decision

The wall does not draw a strip when its calculated picture height cannot contain its timecode. It stops before a frame too narrow to contain the timecode's existing inset. The existing `wall.overflow` reason states the unseated items. The available space, the material's aspect ratios and the style's timecode type decide fit; no item text or picture is forced into an impossible box.

## Consequences

### Positive

- A video wall with an unusable remainder cannot produce a negative text-line width and refuse the paper.
- A strip that cannot fit is recorded as overflow instead of being called a visible strip.

### Negative

- The wall cannot show every overflow item on that strip. Other edition forms can represent the items, but this decision alone does not guarantee a separate continuation for every possible paper.

### Neutral

- A viable strip keeps its existing layout and the wall's existing overflow reason. The decision applies to any desk that uses the wall form.

## Alternatives considered

- **Clamp the negative width:** Rejected. It would validate an unreadable, geometrically impossible timecode.
- **Always add a page:** Rejected. A desk's page budget and the available forms must negotiate the material; this fix does not invent a page outside that contract.

## References

- `backend/app/curated/flow/wall.py`
- `backend/tests/test_curated_screen_print.py`
