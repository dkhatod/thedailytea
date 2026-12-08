# ADR-0088 amendment 07: version source-chrome facts

- **Status:** accepted by the owner; implementation details require review
- **Date:** 2026-11-19
- **Deciders:** the owner
- **Related:** ADR-0088, ADR-0089, TASK-DK0426

## Context

The facts builder records why it removed source material. The proposed
`source_chrome` body-edit kind distinguishes a source's picture furniture from
other chrome. The owner chose this specific kind instead of the existing
`chrome` kind.

The kind expands the facts contract. The four curated contracts currently share
one schema version. Their models accept version `1`. The system stores page
plans with editions. Stored plans are append-only and must remain readable.
The current uncommitted change adds the kind without changing the version. It is
not ready for review or release in that state. The stored-plan repository and
service return the stored JSON; the frontend page-plan type accepts a version
string. These facts alone do not prove that a reader can draw both versions.

The facts builder must preserve ambiguous editorial material. A body-image edit
must not be reported as the reason a lead image is absent. This amendment does
not define a lead-specific refusal fact or a reader-visible disclosure.

## Decision

We will version the contract change before release. New facts will identify
source-picture furniture with the structured `source_chrome` edit kind. We will
not infer a lead refusal from body edits.

The owner chose a cutover that emits version `2` for new facts, editorial plans,
styles and page plans. Version-aware readers accept existing version-1 artifacts
and new version-2 artifacts. A version-1 facts artifact must not contain the new
edit kind. Existing stored version-1 page plans stay unchanged. New editions bind
their composer version to the version of the plan they store. The implementation
must require version-2 inputs when composing a new edition. Version-1 editions remain readable, but new compositions do not accept version-1 or mixed-version inputs.

Before release, the implementation plan must prove that each producer and
consumer follows those rules, including how style data is loaded and how mixed
versions are handled. It must test version-1 and version-2 stored editions
through the actual reader, and test the new edit kind through the facts
consumer. A version bump alone is not evidence of compatibility.

## Consequences

### Positive

- A structured edit identifies the source-picture refusal.
- Existing stored editions remain immutable and readable under the approved plan.

### Negative

- The shared version links a facts-only change to other curated contracts and
  style data. Compatibility and cutover need explicit work and tests.
- A source edit is not by itself a reader-visible explanation for a lead fallback.

### Neutral

- The owner chose versioning over reusing the existing `chrome` kind.
- Version dispatch, mixed-version handling and the concrete reader compatibility
  tests remain open for review.

## Alternatives considered

- **Reuse `chrome`:** avoids changing the contract, but does not preserve the
  owner's chosen specific reason.
- **Add a lead-specific field now:** could explain the lead treatment, but adds
  a separate provenance change that is not yet designed or approved.
- **Write the new kind as version 1:** rejected because version 1 does not name
  the new kind.

## References

- `docs/adr/0088-the-curated-engine.md`
- `docs/adr/0089-a-curated-edition-stores-its-page-plans.md`
- `backend/app/curated/contracts/common.py`
- `backend/app/repositories/page_plans.py`
