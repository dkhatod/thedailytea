---
governs: Makefile scripts/concepts.py scripts/check_doc_citations.py scripts/check_doc_freshness.py
verified: 2026-12-23
---

# Documentation

One row per task; start at the owner and follow only the next question.

## Start by task

| Task | Start here | Next question |
|---|---|---|
| Self-host and operate | [README self-host](../README.md#self-host-with-docker) | [Spotify](connect-spotify.md) |
| Run locally | [Development setup](development-setup.md) | [Databases](development-databases.md) · [Backup and reset](development-databases.md#backup-restore-and-reset) |
| Product and Settings | [Product](product.md) | [Request flows](user-flows.md) |
| Onboard a first paper | [Onboarding](onboarding.md) | [Request flows](user-flows.md) |
| Trace a service or boundary | [Architecture](ARCHITECTURE.md) | [Request flows](user-flows.md) |
| Change auth, roles or API | [Auth and API](auth-and-api.md) | [API errors](api-errors.md) |
| Handle API errors | [API errors](api-errors.md) | [Auth and API](auth-and-api.md) |
| Change data or migrate | [Data model](data-model.md) | [Migrations](migrations.md) · [Schema](schema.md) |
| Add a source plugin | [Plugins](plugins.md) | [Seams](extension-seams.md) · [Spotify](connect-spotify.md) |
| Change composition | [Composition engine](composition-engine.md) | [Decisions](composition-engine-decisions.md) · [Operating](composition-engine-operating.md) |
| Style, art, printed pages | [Style authoring](style-authoring.md) | [Art direction](art-direction.md) · [Drawing vocabulary](drawing-vocabulary.md) · [Picture facts](picture-facts.md) |
| Reader or notebook | [Reader](reader.md) | [Notebook](notebook.md) |
| Find a directory's context | [Agent context](agent-context/README.md) | [Architecture](ARCHITECTURE.md) |
| Name a product/code concept | [Terminology](terminology.md) | [Data model](data-model.md) |
| Verify a change | [Tooling](tooling.md) | [Test visibility](testing-visibility.md) · [Test value](test-value.md) |
| Database design rationale | [PostgreSQL architecture](postgres-architecture.md) | [Data model](data-model.md) · [Schema](schema.md) |
| Audit third-party assets | [Third-party assets](third-party-assets.md) | — |
| Find an existing concept | [Concepts](concepts.md) — `make concepts` | — |
| History/mockups | [Archive](archive/README.md) | [Mockups](mockups/curated-edition/README.md) |
| Contribute/check | [CONTRIBUTING](../CONTRIBUTING.md) | [Tooling](tooling.md) |
| Report a vulnerability | [SECURITY](../SECURITY.md) | — |

Generated (never edit): [concepts](concepts.md) (`scripts/concepts.py --write`), [schema §3](schema.md) (`make schema-doc`); `scripts/rederive.py` refreshes generated pins.
