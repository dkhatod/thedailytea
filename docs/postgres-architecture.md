---
governs: backend/migrations/versions/ backend/app/repositories/
verified: 2026-12-22
---

# PostgreSQL architecture: what must be true at commit

**Design rationale; live schema is [data model](data-model.md) and [schema](schema.md).** The clean 38-table baseline landed with per-paper membership, locked revisions, single-INSERT editions, qualification evidence, composite ownership keys, the reads clearing-generation fence and exact kept-source versions. Follow episodes were dropped (B1) and printed search derives from `edition_items`. The remaining ideas below are design rationale, not current schema. Background: [design review](archive/postgres-design-2026-12.md) and [implementation brief](archive/postgres-implementation-brief-2026-12.md).

## Still proposed — not built

Coverage revisions and evaluated/supply windows with plugin-attested completeness; qualification decisions for pool items neither printed nor cut; version-body custody splits and a retention pruner; library boards/creator discoveries; projections with watermarks; lifetime/fan-out qualification runs; and any cross-account reuse. Anything not in the landed baseline is a proposal, not operational fact.

## Design rules

One database with typed relations and module-owned writes; reader-owned identities shared within an account, never a global material catalog; bounded history at decisions rather than mutable current state alone or a universal event log; narrow current reads beside immutable history; typed keys for joins and versioned JSONB for a coherent document; database metadata plus independently retained payloads (a cache URL is not custody). A reader can follow the same critic in two papers: acquire once, evaluate twice, print in one, clip without printing in the other. The database rejects a valid rule from the wrong paper. The transaction wraps the promise, not each repository call.
