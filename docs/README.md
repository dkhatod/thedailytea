---
governs: Makefile scripts/concepts.py scripts/check_doc_citations.py scripts/check_doc_freshness.py
verified: 2026-12-17
---

# Documentation

## Start by task

Read one row, not the whole directory. Start with the first link and follow the second when you need the contract or evidence.

| Task | Start here | Next question |
|---|---|---|
| Run the app | [Development setup](development-setup.md) | [How do I contribute?](../CONTRIBUTING.md) |
| Understand the product | [Reader goals](product-direction.md) | [What belongs to a person, a paper or an edition?](product-architecture.md) |
| Change Collection, Atlas or Paper Settings | [Collection and discovery](product-architecture.md#collection-and-discovery) | [Design tensions](product-architecture.md#paper-settings-decisions-under-pressure) · [Experience](product-direction.md#the-reading-nook) · [User flows](user-flows.md) names the surfaces as built · v5 is historical |
| Trace a service | [Technical architecture](ARCHITECTURE.md) | [Authentication and API](auth-and-api.md) |
| Review the PostgreSQL redesign | [Architecture, rationale and key proof](postgres-architecture.md) | [Reader scenarios and workloads](postgres-design.md) · proposal, not current schema |
| Implement a database-backed feature | [Agent brief: pick one slice](postgres-implementation-brief.md) | [Current guarantees](data-model.md) · [Seam review](extension-seams.md) |
| Change stored data | [Data model and invariants](data-model.md) | [Generated SQL and ER diagram](schema.md) |
| Add a source integration | [Plugin SDK and trust boundary](plugins.md) | [Reserved seams](extension-seams.md) |
| Explain a printed page | [Engine decisions](composition-engine-decisions.md) | [Trace the pipeline](#the-engine-as-built) |
| Change a page design | [Art direction](art-direction.md) | [Style authoring](style-authoring.md) |
| Verify a change | [Contributor rules](../AGENTS.md) | [Tests, CI and deployment](testing-and-deployment.md) |
| Decide whether to merge this change | [Should I merge this change?](testing-visibility.md) §2b — `make verdict` | [Review rubric](review-rubric.md) · [Contributor rules](../AGENTS.md) |
| Query test history before rerunning suites | [Test visibility](testing-visibility.md) | [Tests, CI and deployment](testing-and-deployment.md) |
| Judge whether a test is worth keeping | [Test value](test-value.md) | [Test visibility](testing-visibility.md) §11 names each lake table the cost comes from |
| Judge what *kind* of test it is, and rule on the deletion queue | [Test taxonomy](test-taxonomy.md) — `make test-taxonomy` | [Test value](test-value.md) owns worth; this owns purpose |
| Find the governing ADR | [Decision guide](decision-guide.md) | [Check status and amendments](#architecture-decision-records) |
| Edit a file another lane may be editing | [Lanes: who is editing what](lanes.md) | [Contributor rules](../AGENTS.md) — a claim is advisory, never a lock |
| Score a prediction instead of asserting it | [Claims: register, then get scored](claims.md) | `make claims ARGS=--score` — Brier per lane, and the retro-fit guard |
| Read a rate and ask what it is a fraction of | [ADR 0195](adr/0195-an-instrument-prints-its-denominator.md) | `make denominator` — 6 instruments, each `measured/eligible` from its own store with the store's age; `PARTIAL` where no floor is declared (the default), `UNKNOWN (below 0.80)` only below a floor a row declared because its population can move, never `0 %` |

## Read in this order

For a specific change: **reader intent → governing contract → current consumer**. A design describes what should happen. An accepted decision constrains implementation. Source and tests establish what happens today. If they differ, describe the gap rather than silently promoting a proposal or downgrading a promise.

When a choice changes, [check the other paper and the older edition](product-architecture.md#when-a-choice-changes). For historical questions, start with [what a paper can prove](data-model.md#what-a-paper-can-prove). A current subscription is not a history of delivery.

## Current direction

[Product direction](product-direction.md) owns the reader experience. [Product architecture](product-architecture.md) owns concepts and scope, not SQL or shipped capabilities.

For **printed editions**, see the [curated design](curated-edition-design.md) (§13 records decisions and proposals), [page kit](curated-edition-page-kit.md) and [Edition 1 milestone](curated-edition-implementation-plan.md) (§0 only; §§1–10 record the November plan). Check the [edited-paper rules](adr/0088-amendment-10-the-edited-paper.md) against [amendment 12](adr/0088-amendment-12-what-the-paper-printed.md) before changing extent accounting.

## The drawing vocabulary

[Drawing vocabulary](drawing-vocabulary.md) connects marks to style rows and traditions. [Edition mockups](mockups/curated-edition/README.md) and [section references](mockups/curated-edition/references/README.md) guide printed pages, **not application controls**.

## The engine as built

- [Composition engine](composition-engine.md): stages, writer and reader contracts, style data and `PagePlan`.
- [Decisions](composition-engine-decisions.md): production inputs, relationships, endings and pictures.
- [Operating guide](composition-engine-operating.md): commands, corpus dates, parameter and second-consumer checks.
- [Gaps](composition-engine-gaps.md): recorded limitations and probes. Recheck against the current revision.

## Reference

| Concern | Focused reading |
|---|---|
| Reader | [Reading modes and gestures](reader-rebuild-design.md), [paper-scoped sources](adr/0140-sources-belong-to-a-paper.md), [user onboarding](onboarding.md), [user flows](user-flows.md) (except historical §§2–3) |
| Personal material | [Notebook source discovery](notebook-source-discovery-design.md), [marks and notes](data-model.md), [Notebook study](reading-notebook-design.md) (rationale only) |
| Integrations | [Spotify setup](connect-spotify.md), [job failures and logging](job-failure-observability-design.md) |
| Composition | [Picture facts](picture-facts.md), [ranker interface](composition.md) (legacy page model in §§4–6), [comparison evidence](baseline-provenance.md) |
| Prior implementations | [Home](homepage-design.md) separates current behavior from its earlier brief. [Paper Settings v5](paper-settings-v5-design.md) is a historical pointer. [Edition build notes](archive/edition-build-2026-11-30-to-12-02.md) are dated evidence. |
| Investigations | [Known issues](KNOWN-ISSUES.md), [historical experiments](decisions-log.md), [earlier decisions](decisions.md) |
| Find an existing concept before building one | [Concept index](concepts.md) — `make find TERM=<term>` | [The ADR that shapes it](adr/0190-concepts-have-homes.md); a row with one consumer stays inline |
| Trust an empty search result | `make search-selftest` — a phrase known to be in a known file, one known not to exist, and the paths a root search never walks | A bare `rg` cannot see `harness-local/` (`.gitignore:12`) and exits 1 for *absent* and 2 for *never ran* with the same empty stdout; the page prints both halves and the dirs to add `--no-ignore` for |
| Who owns a fact: origin, producer, contract, client, renderer, asserter, importers, gates | `git grep -n '<fact>'`, then `make find TERM=<fact>` for the index | `make who` was retired on 14 Dec (`evidence/audit/TARGETS.md`): it joined six indexes and nothing invoked it, nothing read it and no receipt ever recorded a run. The two spellings trick remains true — grep the snake and the camel form, and the key rename |

## Expired documents

**Expired** and [archived](archive/) material is history. **Partly expired** identifies retired sections in the opening notice. Do not use those sections as design instructions. Follow the active contract for the task. Old plans and studies do not establish current behavior.

## Architecture decision records

Use the [decision guide](decision-guide.md) to find a topic, then read the [record](adr/) and its amendments. Check what each successor actually replaces. A proposal is not approval. [Short decision](decisions.md) numbers and ADR numbers are independent. Start a required record from the [template](adr/TEMPLATE.md); see [doc triggers](../harness/harness.toml).

## Conventions

- Give a topic one owner. Link to it instead of copying rules. Preserve incoming anchors or update callers.
- Cite code as the file and the symbol, `repositories/read_state.py::forget`, not a line range: a split moves the lines and leaves the number pointing at a different function. `make verify-docs` fails on a citation the code no longer answers (`scripts/check_doc_citations.py`).
- Use searchable domain terms and exact identifiers where they differ. Keep personal plans and agent handoffs out of product docs.
- Check consumers before changing tables or generated sections: the harness and CI read documentation.
- A page a lane reads declares its evidence above the first heading: `governs:` the paths whose contract it states, `verified:` the calendar day a human last confirmed it against them. Code that moves under a governed path after that date is named on every run (`scripts/check_doc_freshness.py`, inside `make verify-static`) — a pointer to look at, not a failure; a page still unverified 14 days after its code moved is red. `uv run python scripts/check_doc_freshness.py --add docs/thing.md --governs backend/app/thing.py` writes the block; a page that already declares one is refused. Re-read the page and set a new date, or delete the page. Govern the module whose contract the page states, not every file it mentions in passing.
- A page states a retirement where the retired thing is, with its date: a page-level `> **Partly expired (DATE).**` banner is an expiry claim `check_doc_freshness` reads and reds 14 days later, while a whole retired document says `Expired on DATE` — a tombstone, and no debt.
- Never commit secrets. Use obviously fictional examples.
