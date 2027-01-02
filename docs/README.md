---
governs: Makefile scripts/concepts.py scripts/check_doc_citations.py scripts/check_doc_freshness.py scripts/derive_manifest.py scripts/wave_materialize.py
verified: 2027-01-02
---

# Documentation

One row per task; start at the owner and follow only the next question.

## Start by task

| Task | Start here | Next question |
|---|---|---|
| Self-host and operate | [README self-host](../README.md#self-host-with-docker) | [Spotify](connect-spotify.md) |
| Run locally | [Development setup](development-setup.md) | [Databases](development-databases.md) · [Backup and reset](development-databases.md#backup-restore-and-reset) |
| Product and Settings | [Product](product.md) | [Paper sections](paper-sections.md) |
| Trace a service or boundary | [Architecture](ARCHITECTURE.md) | [Security and isolation](security-and-isolation.md) |
| Change auth, roles or API | [Auth and API](auth-and-api.md) | [API errors](api-errors.md) · [Security and isolation](security-and-isolation.md) |
| Jobs, queue, crash-safe publish | [Jobs and publishing](jobs-and-publishing.md) | [Data model](data-model.md) · [Architecture](ARCHITECTURE.md) |
| Vision models, cut-outs, matting | [Vision pipeline](vision-pipeline.md) | [Picture facts](picture-facts.md) · [ONNX models & budgets](../backend/app/core/models/README.md) |
| Inspect telemetry & test lake | [Observability](observability.md) | [Test visibility](testing-visibility.md) |
| Handle API errors | [API errors](api-errors.md) | [Auth and API](auth-and-api.md) |
| Change data or migrate | [Data model](data-model.md) | [Migrations](migrations.md) · [Schema](schema.md) |
| Add a source plugin | [Plugins](plugins.md) | [Seams](extension-seams.md) · [Spotify](connect-spotify.md) |
| Follow artists and releases | [Music follows](music-follows.md) | [Plugins](plugins.md) · [Data model](data-model.md) |
| Manage extensions | [Extensions](extensions.md) | [Plugins](plugins.md) · [Seams](extension-seams.md) |
| Change composition | [Composition engine](composition-engine.md) | [Operating](composition-engine-operating.md) · [Procedural sections](procedural-sections.md) |
| Style, art, printed pages | [Style authoring](style-authoring.md) | [Composition packs](composition-packs.md) · [Art direction](art-direction.md) · [Drawing vocabulary](drawing-vocabulary.md) |
| Reader, onboarding or notebook | [Reader](reader.md) | [Notebook](notebook.md) · [Reader boundary](extension-seams.md#reader-extension-boundary) |
| Explain why a story printed | [Decision ledger](decision-ledger.md) | [Reader](reader.md) |
| Name a product/code concept | [Terminology](terminology.md) | [Data model](data-model.md) |
| Verify a change | [Tooling](tooling.md) | [Test visibility](testing-visibility.md) · [Test value](test-value.md) |
| Agent harness, seams, defect replay | [Harness](../harness/README.md) | [Tooling](tooling.md) · [AGENTS](../AGENTS.md) |
| Database design rationale | [PostgreSQL architecture](postgres-architecture.md) | [Data model](data-model.md) · [Schema](schema.md) |
| History/mockups | [Archive](archive/README.md) | [Mockups](mockups/curated-edition/mixed.html) |
| Contribute/check | [CONTRIBUTING](../CONTRIBUTING.md) | [Tooling](tooling.md) |
| Report a vulnerability | [SECURITY](../SECURITY.md) | — |

Command front door (one route each, no whole-page read first):

- `make ext` — source plugins: list, scaffold from the checked recipe, offline check ([plugins](plugins.md), [extension seams](extension-seams.md)).
- `make compose-ext` — desk, style and section packs: list, new, check, preview ([composition packs](composition-packs.md)).
- `make explain ARGS=--map` — every Make target, what it proves and its cost ([tooling](tooling.md)).
- `make search TERM="<pattern>"` — find where a string appears; exit 2 means the search did not run ([tooling](tooling.md)).
- `make concepts` — check the concept ledger (`scripts/concepts.json`, [concepts](concepts.md)) against HEAD; `scripts/concepts.py` exits 1 when stale, `ARGS=--write` regenerates it, `ARGS=--families` prints the UNHOMED shared-last-word signal.

Skip list: `docs/archive/` is history and `docs/mockups/` is visual reference, never a current contract; `docs/concepts.md` is generated. `docs/mockups/curated-edition/tokens.generated.css` is written by `scripts/export_tokens.py` from `backend/app/curated/styles/magazine/tokens.json` and pinned by `backend/tests/test_curated_tokens.py`; never hand-edit it.

Generated (never edit): [concepts](concepts.md) (`scripts/concepts.py --write`), [schema §3](schema.md) (`make schema-doc`); style exports `frontend/src/lib/settingsV5/generated/styleRows.ts` and `frontend/src/lib/generated/kindPolicy.ts` (`scripts/export_style_rows.py --write`) and `frontend/src/lib/curated/curated-fonts.css` plus `frontend/static/fonts/curated/shipped-assets-pins.json` (`scripts/export_faces.py --write`, `make faces-check`); `scripts/derive_manifest.py --ownership` owns every generated path's class, writer and conflict rule; `scripts/rederive.py` refreshes generated pins and `scripts/wave_materialize.py` materializes one source-only wave with a source-equivalence receipt ([tooling](tooling.md#derived-ownership-and-source-only-waves)).
