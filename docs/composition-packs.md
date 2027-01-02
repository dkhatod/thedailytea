---
governs: scripts/compose_ext.py scripts/compose_ext_core.py scripts/compose_ext_preview.py scripts/compose_ext_section.py scripts/compose_ext_scaffold.py scripts/compose_ext_names.py backend/app/curated/contracts/pack.py backend/app/curated/contracts/procedural_section.py backend/app/curated/contracts/tokens.py backend/app/curated/contracts/token_overrides.py backend/app/curated/contracts/tokens_error.py backend/app/curated/style_packs.py backend/app/curated/packs/ backend/app/curated/styles/__init__.py
verified: 2027-01-02
---

# Composition packs

A composition pack is a data-first way to add a desk, a style variation or a section without
editing the engine or hand-mirroring rows into TypeScript or CSS. One folder under
`backend/app/curated/packs/<id>/` carries `pack.json`, the style rows or token overrides it
adds, a self-doc and a preview fixture. The house style loader merges and validates the rows and
token overrides with the same `Style` and `TokenSheet` contracts the paper composes with; there
is no second parser and no central pack registry.

## Use it

`make compose-ext ARGS="list"` discovers installed packs, the generated examples and this page:
id, kind, version, schema, owner, provides, docs and preview. `make compose-ext` is the one front
door for a person and an agent, backed by `scripts/compose_ext.py` (exit 0 clean · 1 findings or
refusal · 2 not measured):

| Command | Answer |
|---|---|
| `make compose-ext ARGS="list"` | Every pack/example/docs with owner, version, schema, provides and paths. |
| `make compose-ext ARGS="new desk <id> --dir <packs-dir>"` | Render the checked desk recipe at `scripts/compose_ext_recipe/desk` atomically into `<packs-dir>/<id>` as a rename-only baseline of the installed `essays` desk rows (see Make it distinct below). Refuses a bad id, existing folder or wrong kind; never overwrites. |
| `make compose-ext ARGS="new style <id> --dir <packs-dir>"` | Render the checked style recipe at `scripts/compose_ext_recipe/style` atomically into `<packs-dir>/<id>`, with a partial `tokens.json` override of existing colour, type or space leaves. |
| `make compose-ext ARGS="check [<pack-or-id>]"` | Validate manifest, style rows (including block type roles and listing claims on dated and `prints_all` listing formats), token overrides, capabilities, font metrics tables, assets/fonts/licences, self-doc, preview fixture, recipe/example drift, docs drift, core-name edits and hand mirrors offline. Fix-bearing findings. |
| `make compose-ext ARGS="preview [<pack-or-id>] [--day <day>]"` | Compose real A4 and phone pages through the existing editor and composer from the tracked fixture pool (or `--day` from the private corpus), then print measured pages, desk pages, slack/foot/air/hole, critic badness and reasons. A style pack also reports the house-vs-pack changed token leaves and per-frame measured deltas. Section packs preview their fixture; `--day` is refused as `day_unsupported`. |
| `make compose-ext ARGS="preview <pack> --bundle <dir>"` | Write the station bundle and per-frame plans the real SvelteKit reader draws under `<dir>`, then judge the pack's pages: present on both frames and fitted (nonnegative slack/foot/air/hole). A desk pack selects its own desk pages; a style pack selects every page. |
| `make compose-ext ARGS="preview <pack> [--day <day>] --render <dir>"` | Bundle, then draw the selected A4 and phone pages through the real SvelteKit reader at native pixels into `<dir>/<frame>/page-NN.png`; writes `render.json` and `preview.json`, counts broken pictures and missing frames, and runs the geometry judge. Needs `frontend/node_modules` Playwright and npm; use `--allow-missing-pictures` only to inspect a page whose picture cache is cold. |

Preview timings name the work they measure: `edit` covers fixture preparation before
composition, `compose` covers the composer call, and `total` covers the preview. For a section
pack, `--bundle` and `--render` derive both the station bundle and the preview report from one
measured composition, preserving `--frames` selection in the bundle and all fixture frames in
the preview.

There is no section scaffold generator. `make compose-ext ARGS="new section <id>"` is refused
with `bad_kind` and guides a cold author to copy an installed section pack
(`backend/app/curated/packs/record_room` is release-led `plate_hero`;
`backend/app/curated/packs/night_out` is essay-led `essay_lead`) into
`backend/app/curated/packs/<id>/` and edit only its data files (`pack.json`, `section.json`,
`preview.json`, `words.json`, `README.md`), with no core or engine edits. The refusal names the
exact next commands, `make compose-ext ARGS="check <id>"` and
`make compose-ext ARGS="preview <id>"`. Section previews compose the `preview.json` fixture
only; `--day` is refused as `day_unsupported`. `--render <dir>` needs npm and
`frontend/node_modules/playwright` (run `npm ci` in `frontend`), while `--bundle <dir>` writes
the station bundle and plans without drawing. The section contract and these limits are owned by
[procedural sections](procedural-sections.md).

### Make it distinct from the new-desk baseline

`make compose-ext ARGS="new desk <id> --dir <packs-dir>"` is a **rename-only baseline of the
installed `essays` desk rows**, not a distinct desk starter: the scaffolded row keeps the essays
metrics and rows (`format: briefing`, claim `facts.kind == article`, `length_min_minutes: 10`,
`page_cap: 1`, `position: 19`, `priority: 10`) and only the pack id, desk id, name, label key and
self-doc change. It checks clean and previews the renamed desk on the fixture pool; a new desk
becomes distinct through data-only row edits, with no engine or core edit:

- **Routing and metrics (`desks.json`)**: change `claim` (typed fact `path`, `op`, `value`),
  `format`, `length_min_minutes`, `page_cap`, `priority` and `position`. A house `format` is
  `briefing`, `feature`, `agenda`, `watch_grid`, `watch_channels`, `wire` or `digest`; a pack can
  add its own `formats` row for a name the base style does not state. Every list row id stays
  unique and absent from the base rows (`row_restates_base`).
- **New structure (`blocks.json` and a pack `formats` row)**: an added format names its
  `row_block`, `module_block`, `module_block_narrow` and optional `group_block`; ship those block
  rows in `blocks.json`, list `blocks.json` in `pack.json` `rows`, and use only `style` roles the
  style states (`style_invalid` catches both before preview). A format's `detail_key`,
  `group_label` and `group_label_none` words belong in `words.json`. The checked fixture
  `backend/tests/fixtures/compose_packs/index_desk` is a worked pack with its own `index` format,
  row and module blocks, and `scripts/tests/test_pack_row_blocks.py` previews it.
- **Colour and typography (`looks.json` or a style pack)**: add `looks.json` with a new `look_id`
  row (the installed Look fields are `group`, `name`, `sentence`, `stock`, `ink`, `accent`,
  `accent_paper`, `second`, `paper`, `lead` and `weight`; see
  `backend/app/curated/styles/magazine/looks.json`), list `looks.json` in `pack.json` `rows`, and
  set the desk row `look` to that `look_id`. A desk pack cannot carry `tokens.json`; for
  paper-wide colour, type and space overrides create a style pack with
  `make compose-ext ARGS="new style <id>"` and its partial `tokens.json` (see
  [style authoring](style-authoring.md)).
- **Words**: keep the settings line `labels.desk.how.<id>` in `words.json` and state the words a
  format's `detail_key`, `group_label` or `group_label_none` names.
- **Verify**: `make compose-ext ARGS="check <pack-folder>"` reports findings before compose, then
  `make compose-ext ARGS="preview <pack-folder>"` composes the fixture and measures the selected
  `desk:<id>` pages; `--bundle <dir>` writes the station plans without drawing.

## Pack contract

`pack.json` is `app.curated.contracts.pack.PackManifest`: `id`, `version`, `schema_version`,
`kind` (`desk`, `style` or `section`), `owner`, `description`, `base_style`, `rows` (style
fragment files such as `desks.json`, `words.json`, for a style pack `tokens.json`, and for a
section pack `section.json`), `provides`, `requires` (`style:magazine@<schema>`), `assets`
(path + pinned sha256 + licence, plus an optional `cutout` claim: `source_digest`, same-frame `frame_px`, `kind` and `alignment`), `fonts`, `licences`, `docs`, `preview` and `checks`. The
manifest `id` and every provided `desk:<id>` must be names the base style rows do not state: a
colliding id is refused as `id_house_vocabulary` with the base role/key and a fix to choose a
unique id. Accepted ids are unique to the pack and absent from core/frontend source, so the name
scan is exact. A pack row is additive: a map extends, a list extends, and restating a base row or
a duplicate id is refused with a fix. Every list row that states one of the loader's identity keys
(`id` for `desks`, `look_id` for `looks`, `family_id`, `route_id`, `option_id`, `treatment`,
`opener_id`, `picture_kind`) is checked against the base rows and the pack rows, so a restated or
repeated id is refused as `row_restates_base` instead of silently shadowing the base row. List
parts whose rows state no identity key (for example `forms.topic_looks`, `rules.section_rules`,
`column_items`, `judge_axes`) still extend without duplicate detection; Style refuses duplicate
paper-frame thresholds itself. The manifest owns the pack's id and version; the loader writes them
onto the composed `Style` together with a deterministic pack digest (`pack_digest` over manifest
and all declared row bytes, including `tokens.json`).

A `kind: style` pack provides exactly `style:<id>` and lists `tokens.json` in its rows. That
file may override existing leaves in the `colour`, `type` and `space` namespaces, add new `type`
role rows (a new role states its cut and A4/phone cells), and add new `grid` rows for new frame
ids; it never restates a base frame's grid. `paper.json` adds a frame row (`frames` with a new
`frame_id`, e.g. `tabloid`) and `presentation.json` adds named recipes, sheets and sheet slots.
It cannot add a face role: face `role_names` and mappings are base-style data here, and a pack
`faces.json` row restates the base `faces` keys and is refused `row_restates_base`.
The merged sheet is validated by `app.curated.contracts.tokens.TokenSheet`: a leaf the base sheet
does not state is `token_override_unknown`, a namespace outside colour/type/space or an existing
frame's grid is `token_override_refused`, a wrong shape, changed list length or non-`#rrggbb`
colour is `token_override_shape`, and a value the token sheet model refuses is
`token_override_invalid`; a style pack without `tokens.json` is `style_tokens_missing`. A
`kind: desk` pack provides `desk:<added-id>` and cannot carry `tokens.json`. A `kind: section`
pack may carry `tokens.json` (additive type roles, new frame grid rows and overrides) and
`presentation.json` (additive named quiet-sheet recipes, sheet slots and per-frame slot boxes;
restating a base recipe/slot name is refused). Sheet frames must be the style's own frame rows;
an unknown slot, frame or missing frame grid refuses with its file, key, allowed values and fix.
All kinds require `style:<base>@<schema>`.

A `kind: section` pack provides `section:<id>` and ships `section.json` (`SectionContract`),
additive style rows such as `words.json`, a self-doc and a `SectionPreview` fixture; its
`preview` composes a standard `PagePlan` through the existing typesetter and the real reader.
The section contract and limits are owned by `docs/procedural-sections.md`; see
[procedural sections](procedural-sections.md). The
section composer is `backend/app/curated/flow/section_engine.py`, resolving offers in
`section_resolve.py`, blocks in `section_blocks.py`, the schema16 quiet sheet in
`section_sheet.py`, timeline in `section_timeline.py`, palette in `section_palette.py`,
and obligations in `section_obligations.py`. Owned synthetic preview fixtures are generated by
`scripts/owned_section_fixtures.py --warm-cache` into the normal picture cache; packs ship pins
and measured facts, never image bytes.

Seven real packs are installed, each data-only and each its own style over the magazine rows:

- `backend/app/curated/packs/essays` — an Essays desk that prints articles of ten minutes or
  more on a one-page briefing desk (one desk row, one word row).
- `backend/app/curated/packs/longform` — a Longform desk that prints articles of twenty minutes
  or more on a feature desk (one desk row, one word row, `desk:longform`). It is the second
  consumer of the pack contract and front door: `load_style("longform")`, `preview longform`,
  `--bundle` and `--render` add feature pages for articles the house paper keeps in its rundown,
  on the fixture pool and on real corpus days, with no engine, service or frontend edit naming
  the desk.
- `backend/app/curated/packs/evening_paper` — a style pack providing `style:evening_paper`.
  Its `tokens.json` overrides the house palette (`colour.paper`, `colour.ink`, the paper Look's
  six colours), the body type cell on A4 and phone, the spacing scale, adds the `evening-deck`
  type role and the `grid.tabloid` frame row; `paper.json` adds the `tabloid` frame row and
  `preview.json` measures A4, phone and tabloid. `load_style`, `check evening_paper`,
  `preview evening_paper` and `--render` change the paper from data alone, while the house style
  and the two desk packs stay byte-identical.
- `backend/app/curated/packs/release_room` and `backend/app/curated/packs/festival_programme` —
  schema16 Slice A quiet cut-paper sheet packs sharing the same presentation procedure and
  differing by data alone (`presentation.json`, additive `tokens.json` roles, `words.json`,
  `preview.json` fixture pins); `festival_programme` projects typed `SectionEvent` rows with no
  music/festival engine branch;
- `backend/app/curated/packs/record_room` and `backend/app/curated/packs/night_out` — section
  packs sharing the same procedures and differing only in their contract, offers, mode and seed:
  `record_room` is release-led (`plate_hero`) and `night_out` is essay-led (`essay_lead`).

The generated examples live at `backend/tests/fixtures/compose_packs/recipe_desk` and
`backend/tests/fixtures/compose_packs/recipe_style`, rendered from
`scripts/compose_ext_recipe/desk` and `scripts/compose_ext_recipe/style`; editing either side
alone reds `example_drift`. The desk example and any new desk scaffold are the rename-only
`essays` baseline described above; the style example is the partial `tokens.json` recipe.

### Format blocks and template slots

A format row in `desks.json` names its blocks: `row_block` for rows and text bands,
`module_block` and `module_block_narrow` for the opening module band, and `group_block` for a
group head. The style loader refuses a format that names a block absent from `blocks.json`, and
refuses a block text node whose `style` is not a stated type role; the message names the key,
allowed values and fix, and `check` and `preview` share that `style_invalid` refusal.

House formats keep their own page-template families: those in
`flow/deskflow.py::TEMPLATE_ORDER` (briefing, digest, feature, agenda, watch_grid) and the house
formats outside it such as `wire` and `watch_channels`, whose zones name house blocks. A pack's
added format (a `formats` key the base style does not state, derived from the base rows rather
than template-table membership) composes with the default `second_still`/`briefing_lead`
template family, whose row and module slots bind to the format's declared `row_block`,
`module_block` and `module_block_narrow`; house `wire`/`watch_channels` stay unbound on the old
`briefing_lead` fallback. Changing the type roles in those blocks therefore changes the composed
page; changing a house `brief-row` style does not affect a format that names another row block.
When a template's module band is chosen, the module block prints; if declared material cannot fit
its opening band on a fresh page box (over the nine-tenths opening share, as an oversized
`module_block` or `module_block_narrow` does), `preview` refuses `preview_refused` naming the
desk, field and block with a fix instead of forcing an overflow or dropping the desk. Absent
picture material falls back to a text template and is not a refusal.

**Footgun:** a block row is not live just because `blocks.json` states it. The format's
`row_block`/`module_block`/`module_block_narrow` must name it, and a block text `style` must
name a type role the style states; `check` stops both mistakes before `preview` composes.

## Frozen editions and drift

Published editions store their plans, wire, frozen layout and manifest. A pack style carries
`Style.pack` (id, version, schema_version, digest); `frozen_style` records it for new
editions only. A new plan carries its frame box and style id (`frame_box`, `style_id`); a frozen
plan stored before those optional fields validates and projects unchanged, and the reader keeps
its style frame box from the generated legacy frame boxes (`scripts/gen_reader_wire.py`), never a
hardcoded table. Adding or upgrading a pack (including adding a second desk pack, a style pack, or
bumping a version, floor or token override) changes new compositions, never an old edition's
stored plan, wire or frozen snapshot; the house style directory stays unchanged, and no pack row
needs a hand edit in source, TypeScript or CSS. `backend/tests/test_curated_style_packs.py`
pins the old frozen edition and plan bytes before and after desk and style packs are added and
upgraded. The recipes, examples, this page and the schema version are drift-checked; generated
frontend exports and pins stay with their owners.

Fixture previews share one process-local content-keyed composition memo
(`backend/app/curated/probes/pack_cache.py`): identical style, editorial plan, ordered facts,
frames and close return a deep copy of one result, while changed inputs, refusals and observable
stateful calls compose fresh (`backend/tests/test_pack_compose_cache.py`).

## Finding codes

- `id_dir_mismatch` — manifest id and folder name disagree.
- `schema_version_mismatch` — manifest or row schema does not match the style contract.
- `docs_drift` — this page or a pack self-doc lost a required marker.
- `example_drift` — a recipe and its committed example disagree.
- `id_house_vocabulary` — a pack id or provided desk id appears in the base style vocabulary; the finding names the base role/key and asks for a unique id.
- `style_tokens_missing` — a `kind: style` pack does not list `tokens.json` in its rows.
- `token_override_unknown` — `tokens.json` names a leaf the base token sheet does not state.
- `token_override_refused` — `tokens.json` overrides outside `colour`, `type` and `space`, restates an existing frame grid, or states no leaf.
- `token_override_shape` — a token override changes a value's JSON shape or list length, states a colour that is not `#rrggbb`, or states a malformed new frame grid row.
- `token_override_invalid` — the merged token sheet refuses an overridden value.
- `forbidden_core_name` — engine or service code quotes a pack or provided desk id; accepted ids are unique to the pack, so any quoted mention is a dependency on it.
- `hand_mirror` — frontend code quotes a pack or provided desk id or the pack ships code files.
- `font_metrics_missing` — a style face cut names a `metrics_id` with no usable width table under `backend/app/curated/typeset/metrics/`; check and preview read the same `load_cut` table, so a pack cannot pass check and then crash compose. G2 pack-shipped font metrics still resolve through that one table owner.
- `pack_frame_absent` — `--bundle` or `--render` found a frame with no page for the pack.
- `pack_page_unfit` — a pack page's measured slack, foot, air or hole is negative or missing.
- `render_broken_picture` — a rendered pack page has a broken picture or a missing frame.
- `render_page_missing` — a selected pack page is absent from the real-reader report.
- `render_error` — the real reader refused or failed to draw a frame.
- `cutout_asset_unreadable` — a pack asset with a `cutout` claim is not a readable RGBA-alpha image or grayscale mask.
- `cutout_alignment_mismatch` — a pack asset's own pixels do not match its declared same-frame `frame_px`.
- `preview_refused` — preview composition refused with a fix-bearing reason (for example a declared format block taller than a fresh page box); `check` validates the contract, `preview` measures the fit.
- `section_contract_invalid` — a section pack's `section.json` is malformed, disagrees with the manifest schema, or names a type role or capability row the contract does not state.
- `section_preview_invalid` — a section pack's preview fixture is malformed, names an unknown frame, lists a required source as optional, or resolves to a refusal.
- `day_unsupported` — `--day` was asked of a section pack; its preview composes the fixture only.

Other findings name the row or asset they refuse (`missing_manifest`, `row_restates_base`,
`style_invalid`, `capability_unknown`, `missing_doc`-class checks, `preview_invalid`,
`asset_digest_mismatch`, `missing_licence`); every one prints the file, the problem and a fix.
`style_invalid` also covers a format block name absent from `blocks.json` and a block text
`style` absent from the style's type roles. `style_invalid` also refuses a dated (`listing_days`)
or `prints_all` listing desk whose explicit `facts.kind` claim matches `upcoming` material:
upcoming items print in the end panel's Coming up, never as desk listing rows in either listing
path, so a listing desk must claim a lawful kind (for example `facts.kind == 'event'` or
`'article'`). A listing desk whose other claim (such as `facts.title present`) also matches upcoming
material stays clean: the coming-up kinds stay out of its desk rows and keep their end-panel place
(Coming up or More). `preview` runs the same style checks before composing, reports a missing base
style as `base_style_missing` like check, and wraps any editor or composer refusal as
`preview_refused` with the refusal detail and a `Fix:` sentence (no traceback). Check does not
compose the paper, so a pack whose style rows pass check but whose composition cannot print is
refused at preview as `preview_refused` naming the fix.

A supplied cut-out asset must pin its licence, its sha256 and its same-frame pixels, so a pack check
catches a missing licence, changed bytes, unreadable alpha or a frame that does not match before a
page can offer it.

## Limits

Layout-form code packs, untrusted/operator code execution, a universal extension framework, a
god-config and page-bitmap storage are deferred; a style/desk pack is data only and runs no
code. A section pack is data only too: its `section.json` contract and `preview.json` fixture
drive shared procedures, with no executable template bundle or layout DSL; the composer emits
a standard `PagePlan` and does not add a database table, publish route or new primitive. A pack
that needs a new layout procedure waits for a second real need. A style pack's `tokens.json` may
override existing leaves in `colour`, `type` and `space`, add new `type` role rows, and add a
new `grid` row for a new frame id paired with a frame row in `paper.json`; it cannot restate base
style rows, edit an existing frame's grid, or own `rule`, `export`, `poster`, `motion` or
`form` values. Pack-local font bytes, licences and faces stay owner-gated; frame, slot and type-role
rows are data, while face `role_names`/mappings are base-style data only in this slice (a pack
`faces.json` row is refused `row_restates_base`; pack-additive face roles are an explicit
owner/design gap). `preview --render` draws through the real SvelteKit reader with npm,
Chromium/Playwright and the offline picture cache; it is a manual preview path, not a gate, and
the geometry judge is the composer's own measured space plus the real reader's picture tally,
not an outside human visual verdict. The core-name scan is exact: pack ids that appear in the
base style vocabulary are refused, so a quoted mention of an accepted pack id in engine, service
or frontend code is always a finding; a generic base-style word such as `briefs` is not
available as a pack id. See [style authoring](style-authoring.md) for the house rows and
[composition engine](composition-engine.md) for the one composition law.
