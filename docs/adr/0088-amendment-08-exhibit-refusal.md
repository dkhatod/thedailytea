# ADR-0088 amendment 08: state an exhibit that cannot fit

- **Status:** accepted by the owner; implementation details require review
- **Date:** 2026-11-19
- **Deciders:** the owner
- **Related:** ADR-0088, TASK-DK0426

## Context

An oversized lead headline can continue onto later pages. The owner chose to
keep its keyed picture plate together on a fresh page when the plate fits. A
very long key can make the plate and key taller than a fresh page. The owner
chose an explicit structured refusal rather than missing words, an unreadable
picture or an undocumented split.

The current draft raises `FlowError`. The composition service catches it, but
maps every `FlowError` to the same `flow` error value. The resulting job reason
cannot distinguish this refusal from other flow failures. The review bundle
records a prose refusal. Neither is the requested specific structured cause.

## Decision

We will refuse a composition when its keyed exhibit plate cannot fit a fresh
page. We will propagate a stable structured cause to the job consumer. The
reader will get a useful explanation without exposing article content or other
private data. The refusal will not mutate an edition or store a partial paper.

The owner chose to keep the existing `curated-failed` reason and `stage`
parameter. The specific refusal uses the stable `error` value
`exhibit_plate_too_tall`. It does not place article text, image addresses or exception
prose in the reason. Existing flow failures retain the `flow` value. The reader
maps the new value to a plain-language explanation. The engine uses a dedicated
flow-error subtype. The review bundle keeps its existing prose refusal and adds
a separate structured cause with the same stable code.

Before release, the implementation plan must define how this value reaches
the service, job and review station and how the reader renders it. It must test
the specific refusal from a real composed input through the service/job
consumer, including the absence of a partially stored edition. The vocabulary
and dispatch design remain open for review.

## Consequences

### Positive

- The paper does not silently clip the key or collapse pictures to slivers.
- The reader can distinguish this limit from an unspecified flow failure.

### Negative

- The paper cannot be composed for this extreme input under this policy.
- A new structured failure crosses the engine, service, job and reader boundary.

### Neutral

- The separate source-chrome facts version is the subject of amendment 07.
- Ordinary plates that fit remain together and do not take this refusal path.

## Alternatives considered

- **Split the key or plate:** the owner chose an explicit refusal instead.
- **Shrink the plate to fit any key:** rejected because it can produce unusable
  one-pixel pictures.
- **Keep a generic flow error:** rejected because it does not state the cause.

## References

- `backend/app/curated/flow/exhibit.py`
- `backend/app/services/curated_compose.py`
- `frontend/src/lib/paper/composeErrors.ts`
- `docs/adr/0088-the-curated-engine.md`
