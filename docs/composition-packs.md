---
governs: scripts/compose_ext.py scripts/compose_ext_core.py scripts/compose_ext_names.py backend/app/curated/contracts/pack.py backend/app/curated/packs/ backend/app/curated/styles/__init__.py
verified: 2026-12-24
---

# Composition packs

A composition pack is a data-first way to add a desk or style variation without editing the
engine or hand-mirroring rows into TypeScript or CSS. One folder under
`backend/app/curated/packs/<id>/` carries `pack.json`, the style rows it adds, a self-doc and a
preview fixture. The house style loader merges and validates the rows with the same `Style`
contract the paper composes with; there is no second parser and no central pack registry.

## Use it

`make compose-ext ARGS="list"` discovers installed packs, the generated example and this page:
id, kind, version, schema, owner, provides, docs and preview. `make compose-ext` is the one front
door for a person and an agent, backed by `scripts/compose_ext.py` (exit 0 clean · 1 findings or
refusal · 2 not measured):

| Command | Answer |
|---|---|
| `make compose-ext ARGS="list"` | Every pack/example/docs with owner, version, schema, provides and paths. |
| `make compose-ext ARGS="new desk <id> --dir <packs-dir>"` | Render the checked recipe at `scripts/compose_ext_recipe/desk` atomically into `<packs-dir>/<id>`. Refuses a bad id, existing folder or wrong kind; never overwrites. |
| `make compose-ext ARGS="check [<pack-or-id>]"` | Validate manifest, style rows (including block type roles and listing claims on dated and `prints_all` listing formats), capabilities, font metrics tables, assets/fonts/licences, self-doc, preview fixture, recipe/example drift, docs drift, core-name edits and hand mirrors offline. Fix-bearing findings. |
| `make compose-ext ARGS="preview [<pack-or-id>] [--day <day>]"` | Compose real A4 and phone pages through the existing editor and composer from the tracked fixture pool (or `--day` from the private corpus), then print measured pages, desk pages, slack/foot/air/hole, critic badness and reasons. |
| `make compose-ext ARGS="preview <pack> --bundle <dir>"` | Write the station bundle and per-frame plans the real SvelteKit reader draws under `<dir>`, then judge the pack's own pages: present on both frames and fitted (nonnegative slack/foot/air/hole). |
| `make compose-ext ARGS="preview <pack> [--day <day>] --render <dir>"` | Bundle, then draw the pack's own A4 and phone pages through the real SvelteKit reader at native pixels into `<dir>/<frame>/page-NN.png`; writes `render.json` and `preview.json`, counts broken pictures and missing frames, and runs the geometry judge. Needs `frontend/node_modules` Playwright and npm; use `--allow-missing-pictures` only to inspect a page whose picture cache is cold. |

## Pack contract

`pack.json` is `app.curated.contracts.pack.PackManifest`: `id`, `version`, `schema_version`,
`kind` (`desk` today; `style` rows are additive too), `owner`, `description`, `base_style`,
`rows` (style fragment files such as `desks.json` and `words.json`), `provides`
(`desk:<id>`), `requires` (`style:magazine@<schema>`), `assets` (path + pinned sha256 +
licence), `fonts`, `licences`, `docs`, `preview` and `checks`. The manifest `id` and every
provided `desk:<id>` must be names the base style rows do not state: a colliding id is
refused as `id_house_vocabulary` with the base role/key and a fix to choose a unique id.
Accepted ids are unique to the pack, so the core/frontend name scan is exact. A pack row is
additive: a map extends, a list extends, and restating a base row or a duplicate id is
refused with a fix. Every list row that states one of the loader's identity keys (`id` for
`desks`, `look_id` for `looks`, `family_id`, `route_id`, `option_id`, `treatment`,
`opener_id`, `picture_kind`) is checked against the base rows and the pack rows, so a
restated or repeated id is refused as `row_restates_base` instead of silently shadowing the
base row. List parts whose rows state no identity key (for example `forms.topic_looks`,
`rules.section_rules`, `column_items`, `judge_axes`) still extend without duplicate
detection; Style refuses duplicate paper-frame thresholds itself. The manifest owns the pack's id and version; the loader writes them onto
the composed `Style`
together with a deterministic pack digest (`pack_digest` over manifest and row bytes).

Two real packs are installed, each data-only and each its own style over the magazine rows:

- `backend/app/curated/packs/essays` — an Essays desk that prints articles of ten minutes or
  more on a one-page briefing desk (one desk row, one word row).
- `backend/app/curated/packs/longform` — a Longform desk that prints articles of twenty minutes
  or more on a feature desk (one desk row, one word row, `desk:longform`). It is the second
  consumer of the pack contract and front door: `load_style("longform")`,
  `preview longform`, `--bundle` and `--render` add feature pages for articles the house paper
  keeps in its rundown, on the fixture pool and on real corpus days, with no engine, service or
  frontend edit naming the desk.

The generated example lives at `backend/tests/fixtures/compose_packs/recipe_desk` and is
rendered from `scripts/compose_ext_recipe/desk`; editing either alone reds `example_drift`.

## Frozen editions and drift

Published editions store their plans, wire, frozen layout and manifest. A pack style carries
`Style.pack` (id, version, schema_version, digest); `frozen_style` records it for new
editions only. Adding or upgrading a pack (including adding the second installed desk or
bumping its version and floor) changes new compositions, never an old edition's stored plan,
wire or frozen snapshot; the house style directory stays unchanged, and no pack row needs a
hand edit in source, TypeScript or CSS. `backend/tests/test_curated_style_packs.py` pins the
old frozen edition and plan bytes before and after the second pack is added and upgraded. The
recipe, example, this page and the schema version are drift-checked; generated frontend exports
and pins stay with their owners.

## Finding codes

- `id_dir_mismatch` — manifest id and folder name disagree.
- `schema_version_mismatch` — manifest or row schema does not match the style contract.
- `docs_drift` — this page or a pack self-doc lost a required marker.
- `example_drift` — the recipe and committed example disagree.
- `id_house_vocabulary` — a pack id or provided desk id appears in the base style vocabulary; the finding names the base role/key and asks for a unique id.
- `forbidden_core_name` — engine or service code quotes a pack or provided desk id; accepted ids are unique to the pack, so any quoted mention is a dependency on it.
- `hand_mirror` — frontend code quotes a pack or provided desk id or the pack ships code files.
- `font_metrics_missing` — a style face cut names a `metrics_id` with no usable width table under `backend/app/curated/typeset/metrics/`; check and preview read the same `load_cut` table, so a pack cannot pass check and then crash compose. G2 pack-shipped font metrics still resolve through that one table owner.
- `pack_frame_absent` — `--bundle` or `--render` found a frame with no page for the pack's desks.
- `pack_page_unfit` — a pack page's measured slack, foot, air or hole is negative or missing.
- `render_broken_picture` — a rendered pack page has a broken picture or a missing frame.
- `render_page_missing` — a selected pack page is absent from the real-reader report.
- `render_error` — the real reader refused or failed to draw a frame.

Other findings name the row or asset they refuse (`missing_manifest`, `row_restates_base`,
`style_invalid`, `capability_unknown`, `missing_doc`-class checks, `preview_invalid`,
`asset_digest_mismatch`, `missing_licence`); every one prints the file, the problem and a fix.
`style_invalid` also refuses a block whose text names a type role the style does not state and a
dated (`listing_days`) or `prints_all` listing desk whose explicit `facts.kind` claim matches
`upcoming` material: upcoming items print in the end panel's Coming up, never as desk listing
rows in either listing path, so a listing desk must claim a lawful kind (for example
`facts.kind == 'event'` or `'article'`). A listing desk whose other claim (such as
`facts.title present`) also matches upcoming material stays clean: the coming-up kinds stay
out of its desk rows and keep their end-panel place (Coming up or More). `preview` runs the
same style checks before
composing, reports a missing base style as `base_style_missing` like check, and wraps any editor
or composer refusal as `preview_refused` with the refusal detail and a `Fix:` sentence (no
traceback). Check does not compose the paper, so a pack whose style rows pass check but whose
composition cannot print is refused at preview as `preview_refused` naming the fix.

## Limits

Layout-form code packs, untrusted/operator code execution, a universal extension framework, a
god-config and page-bitmap storage are deferred; a style/desk pack is data only and runs no
code. A pack that needs a new layout procedure waits for a second real need. `preview --render`
draws through the real SvelteKit reader with npm, Chromium/Playwright and the offline picture
cache; it is a manual preview path, not a gate, and the geometry judge is the composer's own
measured space plus the real reader's picture tally, not an outside human visual verdict. The
core-name scan is exact: pack and provided desk ids that appear in the base style vocabulary
are refused, so a quoted mention of an accepted pack id in engine, service or frontend code
is always a finding; a generic base-style word such as `briefs` is not available as a pack
id. `PackManifest.kind` accepts `style` and
`desk`, but the checked recipe, capability check and preview front door only support `desk`
today; a style-only recipe and capability contract wait for a second real need. See
[style authoring](style-authoring.md) for the house rows and
[composition engine](composition-engine.md) for the one composition law.
