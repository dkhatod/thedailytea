---
governs: Makefile scripts/concepts.py scripts/check_doc_citations.py scripts/check_doc_freshness.py
verified: 2026-12-18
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
| Change a composition stage | [Composition engine](composition-engine.md) | [Decisions](composition-engine-decisions.md) · [Operating guide](composition-engine-operating.md) |
| Add a source plugin | [Plugin SDK and trust boundary](plugins.md) | [Reserved seams](extension-seams.md) |
| Add a review gate | [Tests, CI and deployment](testing-and-deployment.md) | [Harness README](../harness/README.md) |
| Explain a printed page | [Engine decisions](composition-engine-decisions.md) | [Trace the pipeline](#the-engine-as-built) |
| Change a page design | [Art direction](art-direction.md) | [Style authoring](style-authoring.md) |
| Verify a change | [Contributor rules](../AGENTS.md) | [Tests, CI and deployment](testing-and-deployment.md) |
| Decide whether to merge this change | [Should I merge this change?](testing-visibility.md) §2b — `make verdict` | [Review rubric](review-rubric.md) · [Contributor rules](../AGENTS.md) |
| Query test history before rerunning suites | [Test visibility](testing-visibility.md) | [Tests, CI, deployment](testing-and-deployment.md) |
| Judge a test's worth | [Test value](test-value.md) | [Test visibility](testing-visibility.md) §11 |
| Judge what *kind* of test it is | [Test taxonomy](test-taxonomy.md) — `make test-taxonomy` | [Test value](test-value.md) owns worth; this owns purpose |
| Find the governing ADR | [Decision guide](decision-guide.md) | [Status and amendments](#architecture-decision-records) |
| Edit a file another lane may be editing | [Lanes](lanes.md) | [Contributor rules](../AGENTS.md) — advisory, never a lock |
| Score a prediction | [Claims](claims.md) | `make claims ARGS=--score` — Brier per lane |
| Read a rate's denominator | [ADR 0195](adr/0195-an-instrument-prints-its-denominator.md) | `make denominator` — `measured/eligible`, store age; `PARTIAL` without a floor |

## Read in this order

**Reader intent → governing contract → current consumer**. Tests establish today. History: [what a paper can prove](data-model.md#what-a-paper-can-prove), [when a choice changes](product-architecture.md#when-a-choice-changes).

## Current direction

Printed editions: [curated design](curated-edition-design.md), [page kit](curated-edition-page-kit.md), [Edition 1](curated-edition-implementation-plan.md) (§0), [amendments 10/12](adr/0088-amendment-12-what-the-paper-printed.md).

## The drawing vocabulary

[Drawing vocabulary](drawing-vocabulary.md) connects marks to style rows; [mockups](mockups/curated-edition/README.md) guide printed pages, not controls.

## The engine as built

- [Composition engine](composition-engine.md): stages, contracts, style data and `PagePlan`.
- [Decisions](composition-engine-decisions.md) · [Operating guide](composition-engine-operating.md) · [Gaps](composition-engine-gaps.md) (recheck on the current revision).

## Reference

| Concern | Focused reading |
|---|---|
| Reader | [Reading modes](reader-rebuild-design.md), [paper-scoped sources](adr/0140-sources-belong-to-a-paper.md), [onboarding](onboarding.md) |
| Personal material | [Notebook discovery](notebook-source-discovery-design.md), [marks](data-model.md), [Notebook study](reading-notebook-design.md) |
| Integrations | [Spotify setup](connect-spotify.md), [job failures and logging](job-failure-observability-design.md) |
| Composition | [The curated engine](composition-engine.md), [picture facts](picture-facts.md), [comparison evidence](baseline-provenance.md) |
| Prior work | [Home](homepage-design.md), [Settings v5](paper-settings-v5-design.md), [build notes](archive/edition-build-2026-11-30-to-12-02.md), [historical](decisions-log.md), [earlier](decisions.md) |
| Issues | [Known issues](KNOWN-ISSUES.md) |
| Find an existing concept | [Concept index](concepts.md) — the ledger of what exists, `make search TERM=<term>` finds a spelling; [ADR 0190](adr/0190-concepts-have-homes.md) |
| Trust an empty search result | `make search-selftest`; [harness tooling](harness/HOWTO-tooling.md) |

## Expired documents

**Expired** and [archived](archive/) material is history; **partly expired** pages name retired sections. Old plans are not current behavior.

## Architecture decision records

Use the [decision guide](decision-guide.md), then the [record](adr/) and amendments; a proposal is not approval. [Short decisions](decisions.md) and ADRs number independently. Start from the [template](adr/TEMPLATE.md); see [doc triggers](../harness/harness.toml).

## Conventions

- One owner per topic; link, never copy; preserve incoming anchors.
- Cite code as `file::symbol` (`repositories/read_state.py::forget`), not line ranges: `scripts/check_doc_citations.py` fails on a dead citation.
- Declare `governs:` and `verified:` above the first heading; `scripts/check_doc_freshness.py` ages them. `> **Partly expired (DATE).**` is an expiry claim; a retired page says `Expired on DATE`. No secrets.
