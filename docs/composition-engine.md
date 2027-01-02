---
governs: backend/app/services/compose_publication.py backend/app/services/curated_inputs.py backend/app/services/compose_job.py backend/app/services/edition_publish.py
verified: 2026-12-31
---

# The composition engine

One engine composes every paper: `backend/app/curated/` builds one frozen `PagePlan` per frame, drawn directly by the reader. The legacy composer and `backend/app/composition/` are deleted; there is no second engine and no stored edition the reader cannot render.

## The one law

> The material offers; the layout asks; one negotiation chooses by measured fit. When nothing fits, the layout changes, never the material by force. Every choice states `{kind, code, params}` and names its parameter.

- **Choices are data:** Designer values live in `backend/app/curated/styles/magazine/*.json` (16 style parts including `beat` and the schema16 closed `presentation` rows with data-declared `slots`, style `paper.json` frame rows and the token sheet `grid`, and each desk's typed `wall` row via `contracts/wall_spec.py::WallSpec`, whose `row_floor_share` sets the contact sheet's row floor, not a Python constant); procedures are code. A structured reason `{kind, code, params}` is never prose. Section ids, the rundown group registry and the block-width/spacing geometry have one data owner each: section rows carry a `role`, `rules.json` may override the shared `rundown_groups` contract row, and `tokens.json`'s `space.block_px`/`space.scale_px` replace literal ids and pixel copies.
- **Extensible with data alone:** New desks, sources, or style capabilities are data rows or adapter `Capabilities` flags — never a source name in engine code ([extension seams](extension-seams.md)).
- **No unreasoned choice:** Every ranking, choice, or refusal statement carries its reason.
- **Measured feet are the ink:** `Page.slack_px` is settled at the end of composition from the flow foot and the deepest non-folio drawn box (`contracts/page_geometry.py`); column fill excludes the folio and clips to the content box; a board's `bottom_px` and `board.air` include `block_gap_px`. The critic reads the same geometry, never a writer's earlier record.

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

- **Schema version:** `schema_version` is `16` (`curated/contracts/common.py`); the curated style fragments declare `"16"` and `STYLE_PARTS` includes `beat` and `presentation` (`curated/style_packs.py`). Raising a shape bumps `schema_version` and updates the contract docs.
- **Composition identity & replay receipts:** `contracts/composition_identity.py` digests closed style, presentation (including the presentation row's O-U `TimelineRow.undated` policy inside `presentation_digest`), words, picture facts, and engine into `CompositionIdentity v1`; `flow/section_receipt.py` returns the shared `ReplayReceipt v1` with stored artifacts skipped as `scope_unstored_preview`.
- **Ordered rows & block IDs:** `ItemFacts.rows` (`contracts/ordered_rows.py::OrderedRow`) keeps a stated title and optional duration in source order; the `rows` block part wraps a long title in the room its stated duration leaves and draws the duration as the last line's right-aligned tail, never a zero for an absent duration. A facts body block carries its stored payload-body index as a facts-only handoff (excluded from plans and wire); flow emits `body:{source_index}` so printed blocks match saved highlight `block_index` after the facts builder drops page chrome.

## Layout invariants and the canonical harness

- **One invariant register:** `backend/app/curated/critic/invariants.py::check_invariants` judges the settled plan outside the composer, reading only the contracts and critic geometry/reading helpers (never the flow). It calls existing critic owners where they already state a fact (item once, frame, overlap, furniture, slack, balance, room, refs) and states the missing classes once: item/picture/text identity, continuation and band boundaries, title token completeness and display widows, measured text extent and clearance, fill/balance blind thresholds, gallery floors/titles/kickers, contents/colophon/furniture/order truth, and frame parity. Findings are structured rows with a canonical code, page, frame, measured value, threshold and params; no finding commits item prose.
- **Entrypoint:** `scripts/layout_invariants.py` is the canonical deterministic entrypoint. `--fixtures` (default) runs the synthetic clean corpus (must pass every invariant) and one known-defect witness per retest class (must still fire its expected code); both a4 and phone are measured and a missing declared frame is `frames.parity`. `--offline` composes the committed fixture editions through the engine with no database or network and judges the fresh plans; `--bundle <day>.json` judges a stored station bundle's plans and reports any declared frame absent as `frames.parity`. Every mode writes one machine JSON report (commit, mode, per-frame verdict/findings, summary by code) and a human summary; exit 0 is pass, 1 is a blocker or calibration drift, 2 is unmeasured input, and no missing declared frame can pass.
- **Thresholds:** Style-owned rows are `page.slack_max_share`, `style.fit.slack_max_px`, `pour.max_trailing_slack_px`, `WallSpec.floor_px`, `strip_px`, `channel_word`; blind protocol fixed shares (interior 25%, trailing 35% non-final, column hole 40%, balance 2.5x, display widow 20 px) are named once in `critic/invariant_model.py` until the owner adds rows for the remaining four.
- **Current slice:** It only observes current owners; a follow-up foundation PR migrates StoryRun, EditionTruth, the placement ledger and the repeat taxonomy under these checks. Until the continuation-marker owner lands, `--offline` reports the current composer's missing markers as known blockers; the calibration gate (`--fixtures`) is what CI's static job runs through verify-static-changed when the diff touches curated/style/harness files, and what the pre-review capsule runs directly.

## What the reader receives

- **Projected wire, never judge fields:** Stored `PagePlan` is the judge's record and holds judge fields (`provenance`, `ledger`, `findings`, `score`, `badness`, `scale_step`, printed bodies) plus the optional additive `frame_box` and `style_id` (absent on frozen plans stored before those fields; their projection and wire bytes stay unchanged). `services/reader_plan.py` projects and drops those fields, splits per frame/page and serves it precompressed. Judge types are `contracts/page_plan.py::PagePlan`, `Page` and `Primitive`; wire types are `ReaderPagePlan`, `ReaderPage` and `ReaderPrimitive` in `frontend/src/lib/curated/page-plan.ts` (`backend/app/schemas/page_plans.py::ReaderPagePlan`), so a reader extension never types against fields the wire drops.
- **Precompressed delivery:** `GET /v1/editions/{id}/plan?frame=<id>[&page=n]` and `/plan/wire` serve the manifest-bound stored wire slice; `frontend` streams the stored gzip bytes with ETag/304. Both gzip and identity read that slice: gzip sends it as stored, identity inflates it under a byte bound and derives its strong ETag from those exact bytes, and the `/plan` envelope is spliced around the canonical page-plan bytes. It reads `schema_version` from the canonical page-plan tail when that tail matches and otherwise falls back to a full JSON parse and object check, so the verified `/plan` path does not re-parse the whole plan.
- **Failure responses:** A tampered stored plan row is reported by `/verify`; reader routes stay bound to the manifest-bound wire slice. A manifest without wire parts falls back to projecting the verified stored plan. Foreign edition or uncomposed frame → `404`. Owned edition failing manifest, renderer contract, shipped assets, or requested plan/wire bytes → typed `503` (`edition_manifest_invalid`, `edition_renderer_unavailable`, `edition_artifact_unavailable`), never a silent recompose.
- **Primitives & frame split:** Primitives draw through the reader's `Art`, `Filters` and `Primitive` components. Frame split is style data: each sheet's grid rows set `frames[].min_width_px` (`a4`: `700`, `phone`: `0`), frozen into `frozen_layout.frames` and validated by the reader, never a literal width check.

## Publication

Owners: `backend/app/services/compose_publication.py` (publish path), `curated_inputs.py` (input capture), `compose_job.py` (worker job), `edition_publish.py` (edition write).

1. **Snapshot outside the lock:** One short `REPEATABLE READ READ ONLY` read captures owned paper, sources, exact pool and version history, desks, slot, and proposed number. Plans, reader-wire slices, and the artifact manifest are computed outside the transaction.
2. **Fenced commit:** Final transaction locks owned paper and job rows `FOR UPDATE`, checks request key, edition number, and decision fingerprint, inserts the edition bundle (`editions`, `edition_items`, `edition_cuts`, `edition_page_plans`, `edition_pictures`, `edition_plan_wire`, `publication_requests`, manifest), and enqueues ingest atomically.
3. **Discard stale work:** A changed input, number, intervening issue, or lost worker lease writes no partial edition; the job retries at most **3 times** (`MAX_PUBLISH_ATTEMPTS`). No schema change in this path; the baseline and catalog follow [data model](data-model.md) and [schema](schema.md).
4. **Write-once replay recipe:** Publication freezes one nullable `editions.replay_recipe` (`ReplayRecipe v1` wrapping the shared `CompositionIdentity v1` from `contracts/composition_identity.py`) in the same insert, using `services/curated_recipe.py::editorial_basis` or `services/section_recipe.py` with only the existing JCS digest owner; `frozen_style` is unchanged and `ENGINE_REVISION` injects the build revision (unset leaves recipe-level replay typed `engine_revision_unrecorded`). A picture-bearing recipe freezes an optional sorted `rendition_bindings` map (`address_sha256` to stored or missing digest-only outcome) outside `CompositionIdentity`; the stored body omits the key when no picture is bound, so older recipes keep the same body digest. Publication and replay share `edition_pictures.attach_rendition`; replay verifies stored rows against the bindings, rebuilds each plan picture from the recipe alone, and fails closed with existing `rendition_missing`/`rendition_digest_differs` reasons.
   - `GET /v1/editions/{id}/replay?level=render|recipe` serves the closed `ReplayReceipt v1`; recipe level is pure recomposition from the frozen recipe plus the stored item versions it names through the existing engine owners and compares plan/wire/manifest bytes, never writing, reading live sources, or fetching the network. The reader binds only render level server-side into the edition stamp (back page, print, chrome disclosure), shows stored-page verification separately from recipe recorded/not recorded, and never claims recipe match. The Replay Lab route displays that stored render receipt by default and requests recipe recomposition only on an explicit native GET form submission, comparing both receipts without changing the receipt contract.
   - Recipe identity freezes a sorted `materials.picture_facts` row for every picture in the item facts (lead, body and entry), including its content digest and facts digest; recipe replay fills a missing payload fact only from `DERIVED_PICTURE_DIR/picture-facts` when the stored record matches the frozen content digest, ignores facts measured after publication, and fails closed as `unavailable` with `picture_facts_differs` before composing when a frozen fact is missing or changed. `DERIVED_PICTURE_DIR` is anchored to the application data root (`TDT_DATA_DIR` or `XDG_DATA_HOME/dailytea/derived-pictures`), never the process cwd.
5. **Stored section publication:** `POST /v1/papers/{paper_id}/sections/{section_id}/publish` appends a standalone manual-trigger section edition row in the paper number stream: the section must be a saved paper section whose id names an installed section pack, and its stored material is captured owner-scoped from item versions/facts/picture facts with no live source read or network fetch. It uses the next paper number, `local_date` in the paper timezone, the real edition UUID in section page plans (no `section-{id}` placeholder), the closed `{"section": SectionComposerRecord}` composer plan, section-frame plans/wire/manifest/pictures, frozen section recipe v1, and existing closed replay reasons. Missing material is typed 409 `section_material_unavailable`; a missing/invalid pack is typed 409 `section_unavailable`. Editorial editions remain untouched; no new table, column, migration, engine, manifest, or schema bump is added.

## Time and the press clock

- The scheduler and worker take one UTC instant from `app.services.clock` per tick.
- `app.core.scheduler_policy` owns the configurable lead (15 minutes default) and grace floor (5 minutes; on-time when `now - slot <= max(lead, floor)`, one second past is catch-up).
- One ingest+compose pair serves each slot; missed slots catch up once; `next_compose_at` is strictly after `max(slot, now)`; a manual compose never moves it.
- The paper schedule's timezone snapshot is authoritative: a scheduled or catch-up edition stores the intended slot's paper-local day as `local_date`, a manual edition stores the paper-local compose day, and `composed_at` remains the actual print instant. Retry by publication key never rewrites those facts; a malformed stored zone is typed unavailable rather than UTC. Wire and observation fields are owned by [data model](data-model.md) §5 and [auth and API](auth-and-api.md).

## Trace a decision

- Editorial/picture boundaries: [composition decisions](composition-engine-decisions.md)
- Run, shoot, and probe a paper: [operating](composition-engine-operating.md)
- Picture records, refusals, and crop law: [picture facts](picture-facts.md)
- Style and art authoring: [style authoring](style-authoring.md) · [art direction](art-direction.md) · [drawing vocabulary](drawing-vocabulary.md)
- Procedural section packs: [procedural sections](procedural-sections.md) · [composition packs](composition-packs.md)
- Current numbers live in `styles/magazine/*.json` and the code.
