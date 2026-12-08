# ADR-0133: Body figures have picture scope

- **Status:** proposed
- **Date:** 2026-12-03
- **Deciders:** The Daily Tea maintainers
- **Related:** TASK-DK0540, ADR-0127, ADR-0129

## Context

A page prints a resized version of a picture in an article body. The picture route can prove renditions of a lead or gallery picture, but its explicit picture paths omitted body figures. The unchanged, item-scoped payload can contain the original address while the page asks for a different width; the route then returns 404 for the reader's own image. This is the same producer/consumer mismatch recorded for lead images in ADR-0127, at a second picture position.

## Decision

When proving an item's picture rendition, include the `url` and explicitly stored `best_form.url` of body blocks whose `kind` is `image`. Derive and compare permitted renditions using the existing host rules. Do not treat paragraph fields or arbitrary prose as body-picture authority. Keep the separate cut-out scope unchanged. Existing user and item scoping still applies.

## Consequences

### Positive

- A page can draw a resized body figure that its own stored item explicitly states.
- The same proof applies to any source that emits the typed body-image contract.

### Negative

- The scope reads the item's body blocks on the rendition-proof path. This is bounded by the already-loaded item payloads and does not add a separate database query.

### Neutral

- This changes neither stored editions nor the page's image address. It does not change the existing direct-address fast path or claim that path validates image fields.

## Alternatives considered

- **Clamp or replace the picture in the reader:** Rejected. The source and the page have a real image; a placeholder would conceal a server-side refusal.
- **Accept any URL found in prose as a new rendition source:** Rejected. A typed image block is the explicit authority for a body figure.
- **Widen cut-out scope too:** Deferred. Serving a derived cut-out has a separate ownership contract and is not needed for a normal body figure.

## References

- `backend/app/services/picture_scope.py`
- `backend/tests/test_picture_scope_published_forms.py`
- `backend/tests/test_pictures_api.py`
