# release_room

A section pack: Release Room prints a release-led music page — intact cover, title and metadata, complete tracklist in source order, credits and a content-derived palette — through the existing section front door. Check and preview it from the repository root with `make compose-ext ARGS='check release_room'` and `make compose-ext ARGS='preview release_room'`, then bundle or render with `--bundle <dir>` or `--render <dir>`. `--day` is refused as `day_unsupported` because a section preview uses its fixture only.

## What the data offers

- **V2 cleaner references:** both Frank Ocean's *Blonde* and Kanye West's *Graduation* are offered in `preview.json` with their release facts (title, artist/meta, deck, complete tracklists and label credits). Their pictures are **owned synthetic cover fixtures** with truthful `credit`/`caption`/`alt`, an `images.example.com` test-fixture URL and pinned `PictureFacts` clusters/content hashes (the hashes identify the synthetic fixture descriptors). No copyrighted album artwork, cover URL, evidence asset or image byte is copied into this pack; replace the fixture URL and `PictureFacts` with a real owned/user-source picture and measured facts through the normal picture path before publishing. The default preview selects `release_blonde`; change only `input.constraints.assignments` and `input.constraints.featured_source` to `release_graduation` (and optionally `input.intent.emphasis`) to compose the other release by data alone.
- **V3 expression preferences:** `section.json` maps the emphasis keys `quiet`, `stylized` and `ripped` to the existing measured forms (`essay_lead`, `plate_hero`, `band_hero`). This is a form-preference mapping only; the V3 cut-paper/print material treatment is not expressible in the current data contract and is recorded below as missing typed extensions.
- **Palette:** `section_palette.py` derives paper, ink, accent and soft from the selected picture's measured clusters and content hash, stepping roles until they clear `palette_targets` (`ink 7.0`, `soft 4.5`, `accent 4.5`, `paper_tint 0.06`). Edit those values in `section.json` to tune the palette; every adjustment and contrast ratio is recorded in the plan's reasons, and missing palette facts, an unmeasured digest, an achromatic frame or unmet contrast fall back to the house Look with a structured `palette.fallback`.

## Data-only edit recipe

Copy this folder to a new unique id, edit only JSON rows, and run `check` / `preview`:

1. `pack.json`: change `id`, `provides` and `requires` together; the folder name must equal `id`.
2. `section.json`: tune `layout` (shares, gaps, `seed_jitter_px`, `track_columns`, `track_gap_px`), `palette_targets`, `type_roles`, `emphasis_forms`, `obligations` and `capability_scores`.
3. `preview.json`: swap the release offers, assignments, featured source, seed, `mode` or `intent.emphasis`; rows are the existing title-only string rows (durations are not carried yet).

## Honest limits and missing typed extensions

This pack is data only: no engine fork, template runtime, DSL, registry, music table, evidence script, shipped art, copyrighted album art, fake cutout or mask. It also cannot reproduce the liked cut-paper look through current section data. Runtime reasons show zero transform/filter/blend/clip primitives and zero row tails; the exact failing pair is that `SectionContract` has no picture-treatment field and `section_text.placed_picture` emits intact sourced pictures only, so torn clip/rotation/backing/fragments/duotone cannot be requested data-only. The smallest missing typed owners, in priority order, are:

- **Picture treatment row (preferred first typed extension):** no data values or procedure emit torn/deckled `Clip(shape=polygon|circle)`, rotation, backing sheets/shadow, fragments or duotone, even though those plan primitives exist. Smallest extension: one closed picture-treatment row consumed by `placed_picture` emitting existing `Clip(shape)`/`Transform`/`Filter(duotone)` only, with a non-music single-subject second consumer and a coordinated schema 15→16 bump with the #257/#260 owners.
- **Palette swatch/rail row (next parked candidate):** the palette is derived and recorded, but `PaletteResult` exposes roles only; no measured chips/hex labels/rail/strip are emitted. Smallest extension: expose the derived swatches and one closed placement/style row with a second pack and the same schema coordination.
- **Ordered rows with stated durations/tails:** `SectionFacts.rows` is still `tuple[str, ...]` and the section rows block emits no tails; the #249 `OrderedRow` / `TextLine.tail` owner exists for issue rows. Smallest extension: align section rows with that typed owner and reserve tail width, with a non-music programme/issue second consumer and schema coordination.
- **Surface/field/shelf/shelf-thumbs procedures (parked):** no paper grain/fiber, torn field, screentone/overprint, seeded module geometry, adaptive title/rows or secondary-release shelf block/data exist in the section contract; the clean colophon footer is used instead. These wait for a second real consumer.
- **Cutout:** `allow_cutout` is `false`; no subject matte is invented. Drawing the synthetic fixture needs either an owned fixture cached through the normal picture path or replacement with a real user/source picture; image bytes and album art stay outside the repository.
