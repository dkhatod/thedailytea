---
governs: backend/app/services/compose_publication.py backend/app/services/curated_inputs.py backend/app/services/compose_job.py backend/app/services/edition_publish.py
verified: 2026-12-29
---

# The composition engine

One engine composes a paper: `backend/app/curated/` builds one page plan per frame, drawn by the reader. The legacy engine and `backend/app/composition/` are deleted; there is no second engine and no stored edition the reader cannot render.

## The one law

> The material offers; the layout asks; one negotiation chooses by measured fit. When nothing fits, the layout changes, never the material by force. Every choice states `{kind, code, params}` and names its parameter.

- **Choices are data.** Designer values live in `backend/app/curated/styles/magazine/*.json` (16 style parts including `beat` and the schema16 closed `presentation` rows), including each desk's typed `wall` row (`contracts/wall_spec.py::WallSpec`, whose `row_floor_share` sets the contact sheet's row floor, not a Python constant); procedures are code. A structured reason `{kind, code, params}` is never prose.
- **Extensible with data alone.** A new desk, source or style capability is a row in style data or an adapter `Capabilities` flag, not a source name in an engine file ([extension seams](extension-seams.md)).
- **No unreasoned choice.** Every ranking, choice or refusal statement carries its reason.
- **Measured feet are the ink.** `Page.slack_px` is settled at the end of composition from the flow foot and the deepest non-folio drawn box (`contracts/page_geometry.py`); column fill excludes the folio and clips to the content box; a board's `bottom_px` and `board.air` include `block_gap_px`. The critic reads the same geometry, never a writer's earlier record.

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

`schema_version` is `16` (`curated/contracts/common.py`), and the curated style fragments declare `"16"`; `STYLE_PARTS` includes `beat` and `presentation` (`curated/style_packs.py`). Composition identity and replay receipts are pure contracts (`contracts/composition_identity.py`): a section preview's `CompositionIdentity v1` digests the closed style, presentation, words, picture facts and engine, and `flow/section_receipt.py` returns the shared `ReplayReceipt v1` with stored artifacts skipped as `scope_unstored_preview`; the presentation row's O-U `TimelineRow.undated` policy is inside `presentation_digest`. A shape change raises the schema version and updates the contract docs. An item's ordered material is `ItemFacts.rows` (`contracts/ordered_rows.py::OrderedRow`): a stated title and optional duration in source order; the `rows` block part wraps a long title in the room its stated duration leaves and draws the duration as the last line's right-aligned tail, never a zero for an absent duration. A facts body block carries its stored payload-body index as a facts-only handoff (excluded from plans and wire); flow prints `body:{source_index}`, so a printed body group and a saved highlight's `block_index` name the same block after the facts builder drops page chrome.

## What the reader receives

The stored `PagePlan` is the judge's record. The reader draws the projected wire, not the stored row: `services/reader_plan.py` projects it and drops judge fields (provenance, ledger, findings, score, badness, scale_step, printed bodies), splits output per frame/page and serves it precompressed. The judge types are `contracts/page_plan.py::PagePlan`, `Page` and `Primitive`; the wire has its own `ReaderPagePlan`, `ReaderPage` and `ReaderPrimitive` types in `frontend/src/lib/curated/page-plan.ts` (`backend/app/schemas/page_plans.py::ReaderPagePlan`), so a reader extension never types against fields the wire drops. `GET /v1/editions/{id}/plan?frame=<id>[&page=n]` and `/plan/wire` serve the wire; `frontend` streams the stored gzip bytes with ETag/304. Both gzip and identity representations read the manifest-bound stored wire slice: gzip sends it as stored, identity inflates it under a byte bound and derives its strong ETag from those exact bytes, and the `/plan` envelope is spliced around the canonical page-plan bytes; it reads `schema_version` from the canonical page-plan tail when that tail matches and otherwise falls back to a full JSON parse and object check (canonical page-plan bytes are the caller contract), so the verified `/plan` path does not re-parse the whole plan. A tampered stored plan row is reported by `/verify`; reader routes stay bound to the manifest-bound wire slice. A manifest without wire parts falls back to projecting the verified stored plan. Another reader's edition or an uncomposed frame is 404; an owned edition whose manifest, renderer contract, shipped assets or requested plan/wire bytes fail verification is a typed 503 (`edition_manifest_invalid`, `edition_renderer_unavailable`, `edition_artifact_unavailable`), never a silent recompose. Primitives draw through the reader's `Art`, `Filters` and `Primitive` components. Frame split is style data: each sheet's grid rows set `frames[].min_width_px` (a4 700, phone 0), frozen into `frozen_layout.frames` and validated by the reader, never a literal width check.

## Publication

`backend/app/services/compose_publication.py` owns the publish path; `curated_inputs.py` captures inputs, `compose_job.py` runs the job and `edition_publish.py` writes the edition.

- **Capture and compute outside the lock.** One short `REPEATABLE READ READ ONLY` read captures the owned paper, sources, exact pool and version history, desks, slot and proposed number; plans, reader-wire slices and the artifact manifest are computed outside the transaction.
- **One fenced transaction.** The final transaction locks the owned paper and job rows `FOR UPDATE`, checks the request key, edition number and decision fingerprint, inserts the edition bundle (`editions`, `edition_items`, `edition_cuts`, `edition_page_plans`, `edition_pictures`, `edition_plan_wire`, `publication_requests`, manifest) and enqueues ingest atomically.
- **Stale work is discarded.** A changed input, number, intervening issue or lost worker lease writes no partial edition; the job retries at most 3 times (`MAX_PUBLISH_ATTEMPTS`). No schema change in this path; the baseline and catalog follow [data model](data-model.md) and [schema](schema.md).
- **Write-once replay recipe.** Publication freezes one nullable `editions.replay_recipe` (`ReplayRecipe v1` wrapping the shared `CompositionIdentity v1` from `contracts/composition_identity.py`) in the same insert, using `services/curated_recipe.py::editorial_basis` or `services/section_recipe.py` with only the existing JCS digest owner; `frozen_style` is unchanged and `ENGINE_REVISION` injects the build revision (unset leaves recipe-level replay typed `engine_revision_unrecorded`). A picture-bearing recipe also freezes an optional sorted `rendition_bindings` map (`address_sha256` to stored or missing digest-only outcome) outside `CompositionIdentity`; the stored body omits the key when no picture is bound, so older recipes keep the same body digest. Publication and replay share `edition_pictures.attach_rendition`; replay verifies stored rows against the bindings, rebuilds each plan picture from the recipe alone and fails closed with existing `rendition_missing`/`rendition_digest_differs` reasons. `GET /v1/editions/{id}/replay?level=render|recipe` serves the closed `ReplayReceipt v1`; recipe level is pure recomposition from the frozen recipe plus the stored item versions it names through the existing engine owners and compares plan/wire/manifest bytes, never writing, reading live sources or fetching the network. The reader binds only the render level server-side into the edition stamp (back page, print and chrome disclosure); it shows stored-page verification separately from recipe recorded/not recorded and never claims recipe match. The Replay Lab route displays that stored render receipt by default and requests recipe recomposition only on an explicit native GET form submission, comparing both receipts without changing the receipt contract.
- **Stored section publication.** `POST /v1/papers/{paper_id}/sections/{section_id}/publish` appends a standalone manual-trigger section edition row in the paper number stream: the section must be a saved paper section whose id names an installed section pack, and its stored material is captured owner-scoped from item versions/facts/picture facts with no live source read or network fetch. It uses the next paper number, `local_date` in the paper timezone, the real edition UUID in section page plans (no `section-{id}` placeholder), the closed `{"section": SectionComposerRecord}` composer plan, section-frame plans/wire/manifest/pictures, frozen section recipe v1, and existing closed replay reasons; missing material is typed 409 `section_material_unavailable` and missing/invalid pack typed 409 `section_unavailable`. Editorial editions remain untouched; no new table, column, migration, engine, manifest or schema bump is added.

## Time and the press clock

The scheduler and worker take one UTC instant from `app.services.clock` per tick; `app.core.scheduler_policy` owns the configurable lead (15 minutes by default) and grace floor (5 minutes; on-time is `now - slot <= max(lead, floor)`, one second past is catch-up). One ingest+compose pair serves a slot, missed slots catch up once, `next_compose_at` is strictly after `max(slot, now)`, and a manual compose never moves it. The paper schedule's timezone snapshot is authoritative: a scheduled or catch-up edition stores the intended slot's paper-local day as `local_date`, a manual edition stores the paper-local compose day, and `composed_at` remains the actual print instant. Retry by publication key never rewrites those facts; a malformed stored zone is typed unavailable rather than UTC. Wire and observation fields are owned by [data model](data-model.md) §5 and [auth and API](auth-and-api.md).

## Trace a decision

- Editorial/picture boundaries: [composition decisions](composition-engine-decisions.md).
- Run, shoot and probe a paper: [operating](composition-engine-operating.md).
- Picture records, refusals and crop law: [picture facts](picture-facts.md).
- Style and art authoring: [style authoring](style-authoring.md), [art direction](art-direction.md), [drawing vocabulary](drawing-vocabulary.md).
- Procedural section packs: [procedural sections](procedural-sections.md), [composition packs](composition-packs.md).
- Current numbers live in `styles/magazine/*.json` and the code.
