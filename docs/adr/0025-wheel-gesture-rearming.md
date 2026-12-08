# ADR-0025: Re-arm page turns on a distinct wheel push

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-22
- **Deciders:** reader maintainer (pending review)
- **Related:** TASK-DK0061, ADR-0015, `docs/reader-rebuild-design.md` (Camera and movement)

## Context

Trackpad wheel events do not expose a portable end-of-finger-motion signal. Treating every event after a turn as momentum until 220 ms of complete silence can merge two deliberate scrolls: the reader ignores the second push. Treating any axis or direction change as a new run can instead turn two pages from one flick.

## Decision

We will consume a spent wheel run until quiet, or until its event magnitude has first fallen substantially and then risen clearly above both its trough and a minimum impulse. The new impulse starts a new run; each run may turn only one page. The quiet timeout remains the fallback. This changes fitted wheel navigation only, not guarded zoomed-edge navigation, touch drag, or pinch.

## Consequences

### Positive
- A deliberate second trackpad scroll can turn the next page before the previous momentum reaches total silence.
- Small tail fluctuations and direction changes alone cannot turn another page.

### Negative
- Wheel events do not identify intent. Some small second pushes may still require quiet; an unusual momentum rebound may look like a new push. Device testing remains necessary.

### Neutral
- No new dependency or persistent preference is added. Regression tests exercise fading tails, a renewed push, and both page-turn directions.

## Alternatives considered

- **Silence only:** protects against skipping, but feels locked while momentum is still reported.
- **Direction/axis change:** responds quickly but a diagonal or reversing tail can skip a page.
- **Fixed cooldown:** can swallow deliberate quick scrolls or expire during long momentum.

## References

- `docs/reader-rebuild-design.md` — Camera and movement
- `frontend/src/lib/reader/gestures.ts` and `frontend/src/lib/reader/input.ts`
