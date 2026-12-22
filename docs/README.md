---
governs: Makefile scripts/concepts.py scripts/check_doc_citations.py scripts/check_doc_freshness.py
verified: 2026-12-22
---

# Documentation

## Start by task

One row per task; the second link is the contract or evidence.

| Task | Start here | Next question |
|---|---|---|
| Run the app | [Development setup](development-setup.md) | [How do I contribute?](../CONTRIBUTING.md) |
| Understand the product | [Reader goals](product-direction.md) | [Person, paper or edition?](product-architecture.md) |
| Change Collection, Atlas, Settings | [Collection and discovery](product-architecture.md#collection-and-discovery) | [Design tensions](product-architecture.md#paper-settings-decisions-under-pressure) · [User flows](user-flows.md) |
| Trace a service | [Technical architecture](ARCHITECTURE.md) | [Authentication and API](auth-and-api.md) |
| Review the PostgreSQL redesign | [Architecture and proof](postgres-architecture.md) | [Reader scenarios](postgres-design.md) · proposal, not current schema |
| Implement a database-backed feature | [Agent brief: one slice](postgres-implementation-brief.md) | [Guarantees](data-model.md) · [Seam review](extension-seams.md) |
| Change stored data | [Data model and invariants](data-model.md) | [SQL and ER diagram](schema.md) |
| Change a composition stage | [Composition engine](composition-engine.md) | [Cards](agent-context/README.md#composition-cards) · [Decisions](composition-engine-decisions.md) |
| Add a source plugin | [Plugin SDK and trust boundary](plugins.md) | [Reserved seams](extension-seams.md) |
| Explain a printed page | [Engine decisions](composition-engine-decisions.md) | [Trace the pipeline](#the-engine-as-built) |
| Change a page design | [Art direction](art-direction.md) | [Style authoring](style-authoring.md) |
| Verify a change | [Contributor rules](../AGENTS.md) | [Tests, CI and deployment](testing-and-deployment.md) |
| Run the pre-PR/pre-push gate | [Tests, CI and deployment](testing-and-deployment.md) | `make land-check [BASE=<sha>]` (owner-tests: `make verify-changed BASE=<sha>`) |

## Read in this order

**Reader intent → governing contract → current consumer**. Tests establish today. History: [what a paper can prove](data-model.md#what-a-paper-can-prove), [when a choice changes](product-architecture.md#when-a-choice-changes).

## Current direction

Printed editions: [curated design](curated-edition-design.md), [page kit](curated-edition-page-kit.md), [Edition 1 milestone](curated-edition-design.md#16-the-edition-1-milestone-owner-1-december-2026).

## The drawing vocabulary

[Drawing vocabulary](drawing-vocabulary.md) connects marks to style rows; [mockups](mockups/curated-edition/README.md) guide printed pages, not controls.

## The engine as built

- [Composition engine](composition-engine.md): stages, contracts, style data and `PagePlan`.
- [Decisions](composition-engine-decisions.md) · [Operating guide](composition-engine-operating.md) · [Gaps](composition-engine-gaps.md).

## Reference

| Concern | Focused reading |
|---|---|
| Reader | [Reading modes](reader-rebuild-design.md), [onboarding](onboarding.md) |
| Personal material | [Notebook discovery](notebook-source-discovery-design.md), [marks](data-model.md), [Notebook study](reading-notebook-design.md) |
| Integrations | [Spotify setup](connect-spotify.md), [job failures and logging](job-failure-observability-design.md), [third-party assets](third-party-assets.md) |
| Composition | [The curated engine](composition-engine.md), [picture facts](picture-facts.md) |
| Prior work | [Home](homepage-design.md), [build notes](archive/edition-build-2026-11-30-to-12-02.md) |
| Find a concept | [Concept index](concepts.md) — ledger, `make search TERM=<term>` |

## Expired documents

**Expired** material and [archived](archive/) pages are history; **partly expired** pages name retired sections. Old plans are not current behavior.

## Conventions

- One owner per topic; link, never copy; preserve incoming anchors.
- Cite code as `file::symbol` (`repositories/read_state.py::forget`), not line ranges: `scripts/check_doc_citations.py` fails on a dead citation.
- Declare `governs:` and `verified:` above the first heading; `scripts/check_doc_freshness.py` ages them. `> **Partly expired (DATE).**` is an expiry claim; a retired page says `Expired on DATE`. No secrets.
