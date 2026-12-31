---
governs: backend/app/services/compose_publication.py backend/app/services/curated_inputs.py backend/app/services/compose_job.py backend/app/services/edition_publish.py
verified: 2026-12-31
---

# The composition engine

One engine composes every paper: `backend/app/curated/` builds one frozen `PagePlan` per frame, drawn directly by the reader. The legacy composer and `backend/app/composition/` are deleted.

## The one law

> The material offers; the layout asks; one negotiation chooses by measured fit. When nothing fits, the layout changes, never the material by force. Every choice states `{kind, code, params}` and names its parameter.

- **Choices are data:** Designer values live in `backend/app/curated/styles/magazine/*.json` (16 style parts including `beat`, `presentation`, and typed `wall` rows via `contracts/wall_spec.py::WallSpec`). Reasons are structured `{kind, code, params}`, never prose.
- **Extensible with data alone:** New desks, sources, or style capabilities are data rows or adapter `Capabilities` flags — never a source name in engine code ([extension seams](extension-seams.md)).
- **No unreasoned choice:** Every ranking, choice, or refusal carries its structured reason.
- **Measured feet are the ink:** `Page.slack_px` comes from the final drawn boxes (`contracts/page_geometry.py`), excluding the folio; the critic reads the same geometry.

## Pipeline

| Stage | Owner | Consumes → produces |
|---|---|---|
| Facts | `curated/facts/` (`build_facts`, adapters) | Stored item version + source capabilities → `ItemFacts` |
| Editorial plan | `curated/editor/` | Facts + style rows + history → `Edition` plan (desks, stories, signals) |
| Plan set and walk | `curated/flow/candidate_walk.py`, `settle/arrange.py` | Plan + material + style candidates → chosen layout by measured fit |
| Pour | `flow/pour/pour.py::pour`, `flow/book.py` | Selected forms → page primitives in columns |
| Desks and forms | `curated/flow/desk_format.py`, `desk_compositions.py` | Desk-ordered items → desk pages and forms |
| Front, body, end, More | `curated/flow/` | Cover/front matter, body marks, folios, More/close |
| Ledger, reasons, critic | `curated/critic/`, `flow/cut_trace.py` | Plan + style → findings with reasons (a finding is not a repair) |
| PagePlan and reader wire | `curated/contracts/page_plan.py::PagePlan` | Stored per-frame plan → projected reader wire |

- **Schema version:** `16` (`curated/contracts/common.py`). Raising a shape bumps `schema_version` and updates the contract docs.
- **Composition identity:** `contracts/composition_identity.py` digests closed style, presentation (including `TimelineRow.undated` policy), words, picture facts, and engine into `CompositionIdentity v1`.
- **Ordered rows & block IDs:** `ItemFacts.rows` (`OrderedRow`) keeps source order and optional duration. Flow emits `body:{source_index}` so printed blocks match saved highlight `block_index` after chrome removal.

## What the reader receives

- **Projected wire, never judge fields:** Stored `PagePlan` holds judge fields (`provenance`, `ledger`, `findings`, `score`, `badness`, `scale_step`, printed bodies). `services/reader_plan.py` strips them into `ReaderPagePlan` (`frontend/src/lib/curated/page-plan.ts`).
- **Precompressed delivery:** `GET /v1/editions/{id}/plan?frame=<id>[&page=n]` and `/plan/wire` serve the manifest-bound stored gzip slice with strong ETag / `304`. Identity responses inflate under a byte bound and splice the envelope without re-parsing the full plan when the canonical tail matches.
- **Failure responses:** Foreign edition or uncomposed frame → `404`. Owned edition failing manifest, renderer, or artifact checks → typed `503` (`edition_manifest_invalid`, `edition_renderer_unavailable`, `edition_artifact_unavailable`), never a silent recompose.
- **Frame split is data:** Each sheet sets `frames[].min_width_px` (`a4`: `700`, `phone`: `0`), frozen in `frozen_layout.frames`.

## Publication

Owners: `services/compose_publication.py` (orchestration), `curated_inputs.py` (input capture), `compose_job.py` (worker job), `edition_publish.py` (write).

1. **Snapshot outside the lock:** One short `REPEATABLE READ READ ONLY` read captures owned paper, sources, pool, history, desks, slot, and proposed number. Plans, wire slices, and the artifact manifest are computed outside the DB.
2. **Fenced commit:** Final transaction locks paper and job rows `FOR UPDATE`, verifies request key, edition number, and decision fingerprint, inserts the edition bundle (`editions`, `edition_items`, `edition_cuts`, `edition_page_plans`, `edition_pictures`, `edition_plan_wire`, `publication_requests`, manifest), and enqueues ingest atomically.
3. **Discard stale work:** Changed input, number, intervening issue, or lost lease writes no partial edition and retries at most **3 times** (`MAX_PUBLISH_ATTEMPTS`).
4. **Write-once replay recipe:** Freezes nullable `editions.replay_recipe` (`ReplayRecipe v1` + optional sorted `rendition_bindings`). `ENGINE_REVISION` records the build revision (unset → `engine_revision_unrecorded`).
   - `GET /v1/editions/{id}/replay?level=render` verifies stored plan/wire/manifest/assets and recipe self-digest (used by the reader stamp).
   - `GET /v1/editions/{id}/replay?level=recipe` recomposes purely from frozen recipe + stored item versions (no writes, live reads, or network) and compares bytes.

## Time and the press clock

- One UTC instant per tick from `app.services.clock`.
- `app.core.scheduler_policy` sets lead (`15 min` default) and grace floor (`5 min`): on-time when `now - slot <= max(lead, floor)`, catch-up after.
- One ingest+compose pair serves each slot; `next_compose_at` is strictly after `max(slot, now)`; manual compose never moves it.
- Scheduled/catch-up editions store the slot's paper-local day in `local_date`; manual editions store the compose day. `composed_at` is always the print instant. Details: [data model](data-model.md) §5 · [auth and API](auth-and-api.md).

## Trace a decision

- Editorial/picture boundaries: [composition decisions](composition-engine-decisions.md)
- Run, shoot, and probe a paper: [operating](composition-engine-operating.md)
- Picture records, vision models, and crop law: [picture facts](picture-facts.md)
- Style and art authoring: [style authoring](style-authoring.md) · [art direction](art-direction.md) · [drawing vocabulary](drawing-vocabulary.md)
- Procedural section packs: [procedural sections](procedural-sections.md) · [composition packs](composition-packs.md)
