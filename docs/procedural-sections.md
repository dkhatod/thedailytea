---
governs: backend/app/curated/contracts/procedural_section.py backend/app/curated/contracts/presentation.py backend/app/curated/contracts/composition_identity.py backend/app/curated/flow/section_engine.py backend/app/curated/flow/section_audition.py backend/app/curated/flow/section_blocks.py backend/app/curated/flow/section_sheet.py backend/app/curated/flow/section_receipt.py backend/app/curated/flow/section_timeline.py backend/app/curated/flow/section_palette.py backend/app/curated/flow/section_text.py backend/app/curated/flow/section_resolve.py backend/app/curated/flow/section_obligations.py backend/app/curated/flow/section_colophon.py backend/app/curated/packs/record_room/ backend/app/curated/packs/night_out/ backend/app/curated/packs/release_room/ backend/app/curated/packs/festival_programme/ backend/app/curated/contracts/paper_sections.py backend/app/curated/flow/section_routing.py backend/app/curated/facts/material_offers.py scripts/owned_section_fixtures.py
verified: 2026-12-31
---

# Procedural sections

A procedural section is one page composed from offered material through the composition pack front door (`backend/app/curated/packs/<id>/`, `kind: "section"` in `pack.json`). It emits a standard `PagePlan` drawn by the real reader — no second engine, template runtime, or LLM runtime.

## Material kinds and capabilities

- **Open kinds, mapped capabilities:** `SectionOffer.kind` is an open plugin slug. `SectionContract.capability_blocks` maps declared capability tags to one of four block procedures: `ordered_rows`, `prose`, `picture`, or `start_times`.
- **Generic facts envelope:** Adapters emit `SectionOffer` + `SectionFacts` (`title`, `meta`, `deck`, `byline`, `reading_minutes`, `body`, `rows`, `rows_complete`, `credits`, `caption`, `credit`, `alt`, `zone`, `events`, plus existing `Picture`). Festival rows are a 1:1 projection of typed `SectionEvent` rows.
- **No provider names in code:** New tags map in `section.json`; genuinely new block procedures require reviewed engine code with a second consumer.
- **Graceful refusal reasons:**

| Situation | Reason code |
|---|---|
| Selected capability | `section.capability_selected` |
| Unmapped capability | `section.capability_unsupported` |
| Outside `allowed_capabilities` | `section.capability_not_allowed` |
| Missing required capability | `section.capability_missing` |
| Empty material | `section.empty_section` |

## Pack rows and front door

A section pack declares `provides: ["section:<id>"]` and `requires: ["style:<base>@<schema>"]`.

```sh
make compose-ext ARGS="check <id>"                    # validate manifest, contract, style rows, preview
make compose-ext ARGS="preview <id>"                  # compose fixture in frames; print slack/foot/forms/reasons
make compose-ext ARGS="preview <id> --bundle <dir>"   # write station bundle (no browser needed)
make compose-ext ARGS="preview <id> --render <dir>"   # draw pages in real SvelteKit reader (needs playwright)
```

- **Installed packs:** `record_room` (ordered-rows, `plate_hero`), `night_out` (prose, `essay_lead`), `release_room`, and `festival_programme` (quiet-sheet packs).
- **No generator:** `make compose-ext ARGS="new section <id>"` refuses (`bad_kind`). Copy `record_room` or `night_out`, edit its data files (`pack.json`, `section.json`, `preview.json`, `words.json`, `README.md`), then run `check` and `preview`.
- **Presentation sheets (`flow/section_sheet.py`):** Slice A quiet cut-paper sheets compose one page per frame from `presentation.json` slots and `tokens.json` roles (floors: 10.5 furniture / 11 read). Unsupported Slice B/C recipes refuse `presentation_recipe_unsupported`; missing slots refuse `sheet.frame_missing`; overflow/overlap refuses `layout.sheet_fit`.
- **Timeline undated policy:** `TimelineRow.undated {mode: refuse|tail, word_key}` defaults to `refuse`; `tail` emits `layout.event_undated` with the pack word and no invented date.
- **Fixture-only previews:** `--day` is refused as `day_unsupported`.

## Resolution and blocks

- **`derived` mode:** Orders eligible offers by capability order, priority, and stable ID; features the highest `capability_scores` score.
- **`arranged` mode:** Uses explicit assignments and featured source; contradictions (unknown/duplicate assignments, protected optional sources, incomplete reading order, unsatisfied requirements) refuse with structured reasons.
- **Atomic blocks:** No unrelated source is inserted inside `ordered_rows`, `prose`, `picture`, or caption/credit pairs.
- **Typed obligations:** `atomic`, `before`, `together`, `subordinate`, and `protected` are checked against emitted bounds (`<source_id>:<part>` or `<block_form>:<part>`). Obligations on absent material are skipped.

## Layout, palette and reasons

- **Form audition:** Authorized forms (`plate_hero`, `band_hero`, `essay_lead`) are auditioned at the same coverage tier with `seed_jitter_px` neutralized; the winning attempt is rebuilt with its seed draw.
- **Fallback chain when overflowing:**
  1. Yield to a later permitted form (`layout.form_preference_yielded` with `knob`, `preferred`, `chosen`, `kept_extra`, `cause`, `over_px`).
  2. Drop optional blocks in reverse declared order (`layout.optional_dropped {source, cause, remaining}`). Protected/featured/required sources refuse `constraint.optional_protected`.
  3. Trim whole prose paragraphs at paragraph boundaries (`layout.body_truncated`, keeping ≥1 paragraph).
  4. Refuse with `layout.no_form_fit`.
- **Block rules:** `ordered_rows` preserves source order; `prose` keeps whole paragraphs at role size; `picture` keeps plate + caption + credit together; `start_times` plots explicit instants (sorted, ties stacked, no inferred durations).
- **Derived palette:** Measured from the palette source's `PicturePalette` clusters bound to `content_hash`, stepped toward house inks to clear `PaletteTargets`. Falls back to Look palette with `palette.fallback`.
- **Renditions & cut-outs:** Chooses the smallest holding `PictureRendition` (else `rendition.below_density`); clips only when authorized and held (else `clip.mask_too_small` / `layout.cutout_not_authorized`). Never upscales past native pixels.
- **Colophon:** Prints section name, mode, chosen form, featured source, seed, palette digest/adjustments (or fallback), and credits. Reader words live in `words.json`; reasons stay `{kind, code, params}` with scalars only.

## Preview, apply and rollback

- `make compose-ext check/preview` is read-only (writes only the requested output directory; no DB rows or editions).
- Apply by installing the pack folder; roll back by removing the pack or reverting `section.json` / style rows.

## Limits

- Does not add a DB table, publish route, new primitive, renderer, cutout generator, layout DSL, template runtime, or LLM adviser.
- `flow/section_receipt.py::preview_receipt` composes twice and returns `ReplayReceipt v1` (`scope_unstored_preview`, no DB/network).
- Synthetic fixture pictures come from `scripts/owned_section_fixtures.py` (packs ship pins and measured facts, never image bytes).
- Missing font glyphs record `limit.typeset.glyph_missing` (e.g., `night_out` U+2117).
- Paper-level routing, Home/Also/Never routes, and subsections live in [paper sections](paper-sections.md).
