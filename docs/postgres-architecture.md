---
governs: backend/migrations/versions/ backend/app/repositories/
verified: 2026-12-22
---

# PostgreSQL architecture: what must be true at commit

**Proposed target, PostgreSQL 17 — partially landed.** Begun as a design for new work, not the live schema. Current storage and invariants: [data model](data-model.md) and [schema](schema.md). Background: [design review](archive/postgres-design-2026-12.md) and [implementation brief](archive/postgres-implementation-brief-2026-12.md).

## Landed

Proved through their consumers: per-paper membership with shared-health preservation, version revisions with locked store and stale-attempt fence, follow episodes, publication request identity with single-INSERT editions, stage-1 qualification evidence with as-of reads, paper-scoped curated history, frozen-id Atlas identity with honest clipping attribution and explicit gaps, the reads clearing-generation fence, verified highlight capture with origin snapshots, exact kept-source versions, reader-scoped job dedupe, and version-gated picture facts.

## Still proposed — not built

Coverage revisions and evaluated/supply windows with plugin-attested completeness; qualification decisions for pool items neither printed nor cut; version-body custody splits and any retention pruner; library boards/creator discoveries; projections with watermarks; lifetime/fan-out qualification runs; and any cross-account reuse. Anything not in the landed list is a proposal, not operational fact.

## Design rules

One database with typed relations and module-owned writes; reader-owned identities shared within an account, never a global material catalog; bounded history at decisions rather than mutable current state alone or a universal event log; narrow current reads beside immutable history; typed keys for joins and versioned JSONB for a coherent document; database metadata plus independently retained payloads (a cache URL is not custody). A reader can follow the same critic in two papers: acquire once, evaluate twice, print in one, clip without printing in the other. The database rejects a valid rule from the wrong paper. The transaction wraps the promise, not each repository call.
