# ADR-0063: Preserve source body indices when removing a plate

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0186, TASK-DK0187, ADR-0013, `docs/page-contract.md` §§3, 6

## Context

When a lead plate prevents the first story from opening beneath the masthead,
the composer retries without the plate. The retry removed the matching image
from the measured body. Placements then recorded ranges into this shorter body,
but the reader uses those ranges as inclusive indices into the original item
version. A synthetic full-story case recorded no cut while omitting its final
heading. Removing a body block also shifts the meaning of every subsequent
index. Existing frozen editions cannot be repaired by changing their source
versions or placements.

## Decision

When retrying a story without a lead plate, clear the plate image reference but
preserve the original body blocks and their order. Measure and print an image
that occurs in the body at its original position, subject to the existing
picture and story-placement rules. Placement ranges continue to identify the
original source body. This changes the composition of future editions only;
it does not rewrite or reinterpret existing placements or item versions.

## Consequences

### Positive

- Placement ranges continue to identify the blocks the reader actually uses.
- A body image can still appear in its source position without a lead plate.

### Negative

- The image still consumes measured body space. A story can take more pages or
  be unplaceable under the existing rules; disabling a plate is not permission
  to silently remove source content.

### Neutral

- This does not decide a new image-quality policy or add an editorial layout.
- Previously frozen editions retain their stored ranges, including any ranges
  produced before this correction; repair requires a separate decision.

## Alternatives considered

- **Delete the image and remap all emitted ranges:** Reject for now. It adds a
  second index space and must explicitly represent the omitted source block.
- **Continue deleting the image without remapping:** Reject. The reader draws
  incorrect ranges and may silently omit later source blocks.
- **Avoid the plate-removal path only in previews:** Useful as a temporary
  experimental limitation, but it leaves the same defect in future editions.

## References

- `backend/app/composition/walk_state.py`, `without_plate`
- `frontend/src/lib/layout/page.ts`, `partBlocks` and `runBlocks`
- `backend/tests/test_composition_plate_indices.py`
