---
governs: backend/app/curated/contracts/paper_sections.py backend/app/curated/contracts/procedural_section.py backend/app/curated/flow/section_routing.py backend/app/curated/facts/material_offers.py backend/app/plugins/materials.py backend/app/repositories/paper_sections.py backend/app/services/paper_sections.py backend/app/api/v1/paper_sections.py
verified: 2027-01-02
---

# Paper sections and routing

A paper's sections are configured over the shared procedural-section owner ([procedural sections](procedural-sections.md)): a paper-owned section and a style desk the reader shaped share one record (`PaperSectionSpec`), and routing consumes the same `SectionOffer`/`SectionInput`/`SectionGraph` contracts as the procedural composer. There is no second section model.

## Sections and subsections

- A section has a stable `id`, `name`, optional one-level `parent`, sibling `position`, `hidden`, `room` (`less`/`usual`/`more`), `intent.emphasis`, `allowed_capabilities`/`required_capabilities`, `priority` (higher wins, 0–99), optional `cap` and `fallback`.
- Style desks (`origin: style`) come from the paper's style; a PUT stores only the fields that differ from the style defaults, so later style changes still apply. Paper-owned sections (`origin: custom`) are rows in `paper_sections` with `custom = true`; omitting one deletes it. Omission of a style desk resets it to the style's defaults.
- A PUT updates the section fields it owns in place and preserves the desks surface's `cloth` and carried `reader_*`/`topic-*` rows. A custom id in the reserved `reader_*`/`topic-*` namespace or equal to a carried row is refused (`invalid_section_config` 422) before any write; a style desk whose only stored difference is `cloth` keeps its row.
- Subsections are one level under a top-level section; nesting deeper, self-parenting, duplicate sibling positions, two homes for one source, or a home plus Also/Never on the same section are refused (`invalid_section_config` 422). A subsection never becomes the fallback. Saving a style subsection also writes its base top-level parent row so the parent FK holds.
- A paper section states capability eligibility only (`allowed_capabilities`, `required_capabilities`); routing in `arranged` mode or extra shared constraints are refused rather than silently dropped.

## Source routing

- **Home** is the source's existing `paper_sources.section_key` — one fact, one owner. **Also** and **Never** live in `paper_source_routes` (`relation in ('also','never')`). Both are per section/subsection.
- A route names a source alias already on the paper; an unknown alias is refused (`invalid_section_config`), and a foreign paper/source is a 404.

## Material offers

A source plugin declares its item types' capability tags in `materials.json` ([plugins](plugins.md)); a plugin whose manifest declares `[facts]` capabilities instead contributes its declared-facts items through `offer_from_declared` with no `materials.json` required. The paper preview reads the paper's live pool through the existing read repo, builds typed facts once per item, and turns each item into a `SectionOffer` with the declared kind word when present, otherwise the plugin's open item type base word, as `kind`, the declared capability tags (declared-facts offers use canonical order `ordered_rows, start_times, prose, picture, form, shape, procedure`), `source_key` (paper alias), `item_id` and `published_at`; `meta` and `credits` carry stated prose values when present, otherwise the outlet/source-name and creator/studio fallback. An item whose plugin declares no material capabilities and no `[facts]` declaration is skipped with `routing.material_undeclared {plugin, kind}`; a malformed declaration or invalid declared payload records `routing.material_invalid {plugin, cause}`; unreadable facts record `routing.material_unreadable`. No engine or UI module names a material kind.

## Deterministic smart sorting (rung 1)

`app.curated.flow.section_routing.route_materials` assigns each material once, deterministically, with structured `{kind: "desk", code, params}` reasons whose params are scalars only:

1. **Material capabilities and hidden state** — the offer's declared capabilities against the section's allowed/required capabilities (`routing.capability_accepted`/`capability_not_allowed`/`capability_missing`), and a hidden section, or a subsection under a hidden parent, receives nothing (`routing.section_hidden`/`parent_hidden`).
2. **Source Home/Also/Never** — Never excludes a section (`routing.source_never`). An explicit Home or Also on a capability-eligible, open section wins before that style desk's typed claim predicates, the same stated desk the edition's editor respects (`routing.source_home`/`source_also`); Home ranks before Also. Plain eligibility still applies the style desk's typed claims (`routing.claim_matched`/`claim_unmatched`): a home on a capability-ineligible section records `routing.home_ineligible` and falls through honestly, while a home on a hidden section (or one under a hidden parent) records `routing.section_hidden`/`parent_hidden` plus `routing.home_ineligible` and routes to the open `fallback` section (More) with `routing.home_hidden_fallback` — the residual fallback the edition uses — unless the source also has an explicit Also on an open, eligible section.
3. **Priority and caps** — higher `priority` then earlier position wins; a section cap counts its subsections too, and a full cap records `routing.cap_full {section, cap}` before the next candidate. Recency decides which material fills the available slots first.
4. **Recency** — within a section, newer aware `published_at` comes first, unstated dates last, then stable id (`routing.recency_ordered`).

Material no section claims lands in the explicit **Unfiled** bucket with `routing.unfiled` and every rejection reason. An optional `SectionGraph` groups offers atomically and orders them (`before`, `atomic`, `together`, `cohesive_group`, `same_capability`), emitting `routing.relation_moved`/`relation_satisfied`/`relation_ordered`/`capability_shared` or `relation_unsatisfied`; `protected` stays a layout obligation. There is no model, cloud LLM or opaque score.

## API

- `GET /v1/papers/{paper_id}/sections` — style desks and paper-owned sections with effective fields, routes (with `source_id`) and graph.
- `PUT /v1/papers/{paper_id}/sections` — replaces the whole configuration in one transaction and returns the saved configuration plus a receipt (`changes`, `dropped_routes`, `unfiled_sources`).
- `POST /v1/papers/{paper_id}/routing/preview` — dry-run of an optional proposed `config` over the paper's real material; returns the forecast and receipt and writes nothing. With no body it previews the saved configuration.
- `POST /v1/papers/{paper_id}/sections/{section_id}/publish` — appends one standalone manual-trigger section edition row (existing `editions` table, next paper number, `local_date` in the paper timezone, real edition/page ids) for a saved paper section whose id names an installed section pack. Stored material is captured owner-scoped from item versions/facts/picture facts without live source reads or network; missing material answers 409 `section_material_unavailable` and a missing/invalid pack 409 `section_unavailable`; foreign paper/section 404; optional `Idempotency-Key` replays the published edition (409 `idempotency_key_mismatch` for a different section). The row appears in library/archive/reader and replay like any edition; no new table, column, migration, engine, manifest or schema bump and no editorial edition mutation.
Deleting a custom section moves its sources to **Unfiled** (`unfiled_sources`, home cleared), drops its routes, and never deletes sources or items; material that no remaining section claims appears in `receipt.unfiled` and `forecast.unfiled` on the preview. A home move from one live section to another stays in `dropped_routes` and does not appear in `unfiled_sources`, which names sources with no active proposed home (route removed, home section deleted, or home hidden). Discard is simply not saving; Undo is saving the previous `GET` configuration again. Published editorial and section editions are immutable and untouched by any section or route change.

## Existing desks endpoint

Paper Settings reads and replaces the whole configuration through `GET`/`PUT /v1/papers/{paper_id}/sections` in one atomic save, shows the save receipt and Undo (saving the previous configuration again), and previews routing through `POST /v1/papers/{paper_id}/routing/preview`; a new sub-section is a paper-owned `custom` section, and section colour stays on the device. Section order is direct manipulation on the section shelf rows: each persisted section row has a drag handle (44px touch target on coarse pointers) with pointer capture, lifted ghost, drop placeholder, edge auto-scroll, Escape cancel with focus restoration, screen-reader live-region announcements and reduced-motion respect. Dropping swaps the sibling `position` values in the same atomic PUT with Undo; the section settings Move up/Move down buttons remain the keyboard/assistive fallback (and the grip supports Enter to pick up, Up/Down to move, Enter to drop, Escape to cancel). Moving reorders existing siblings only; it never creates a section.

`GET`/`PUT /v1/papers/{paper_id}/desks` keeps its style-desk placement contract for other readers (such as Atlas evidence). Its replace path updates only `custom = false` rows and preserves paper-owned sections and their routing rows; a choice whose id names an existing custom section row is refused (`invalid_desk_choice` 422) before any write instead of being echoed unpersisted.
