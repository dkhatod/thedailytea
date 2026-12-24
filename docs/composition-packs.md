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
| `make compose-ext ARGS="check [<pack-or-id>]"` | Validate manifest, style rows, capabilities, assets/fonts/licences, self-doc, preview fixture, recipe/example drift, docs drift, core-name edits and hand mirrors offline. Fix-bearing findings. |
| `make compose-ext ARGS="preview [<pack-or-id>] [--day <day>]"` | Compose real A4 and phone pages through the existing editor and composer from the tracked fixture pool (or `--day` from the private corpus), then print measured pages, desk pages, slack/foot/air/hole, critic badness and reasons. |

## Pack contract

`pack.json` is `app.curated.contracts.pack.PackManifest`: `id`, `version`, `schema_version`,
`kind` (`desk` today; `style` rows are additive too), `owner`, `description`, `base_style`,
`rows` (style fragment files such as `desks.json` and `words.json`), `provides`
(`desk:<id>`), `requires` (`style:magazine@<schema>`), `assets` (path + pinned sha256 +
licence), `fonts`, `licences`, `docs`, `preview` and `checks`. A pack row is additive: a map
extends, a list extends, and restating a base row or a duplicate id is refused with a fix. The
manifest owns the pack's id and version; the loader writes them onto the composed `Style`
together with a deterministic pack digest (`pack_digest` over manifest and row bytes).

The installed second pack is `backend/app/curated/packs/essays`: an Essays desk that prints
articles of ten minutes or more on a one-page briefing desk. It adds one desk row and one word
row; `load_style("essays")` and `uv run python scripts/compose_ext.py preview essays` show the
new desk pages with no engine edit. The generated example lives at
`backend/tests/fixtures/compose_packs/recipe_desk` and is rendered from
`scripts/compose_ext_recipe/desk`; editing either alone reds `example_drift`.

## Frozen editions and drift

Published editions store their plans, wire, frozen layout and manifest. A pack style carries
`Style.pack` (id, version, schema_version, digest); `frozen_style` records it for new
editions only. Adding or upgrading a pack changes new compositions, never an old edition's
stored plan, wire or frozen snapshot; the house style directory stays unchanged, and no pack
row needs a hand edit in source, TypeScript or CSS. The recipe, example, this page and the
schema version are drift-checked; generated frontend exports and pins stay with their owners.

## Finding codes

- `id_dir_mismatch` — manifest id and folder name disagree.
- `schema_version_mismatch` — manifest or row schema does not match the style contract.
- `docs_drift` — this page or a pack self-doc lost a required marker.
- `example_drift` — the recipe and committed example disagree.
- `forbidden_core_name` — engine or service code names a new pack or desk id that the base style rows do not already state; generic base vocabulary such as `briefs` is allowed.
- `hand_mirror` — frontend code hand-mirrors a new pack row id or the pack ships code files.

Other findings name the row or asset they refuse (`missing_manifest`, `row_restates_base`,
`style_invalid`, `capability_unknown`, `missing_doc`-class checks, `preview_invalid`,
`asset_digest_mismatch`, `missing_licence`); every one prints the file, the problem and a fix.

## Limits

Layout-form code packs, untrusted/operator code execution, a universal extension framework, a
god-config and page-bitmap storage are deferred; a style/desk pack is data only and runs no
code. A pack that needs a new layout procedure waits for a second real need. The core-name scan
subtracts the base style's existing string vocabulary, so a pack id that reuses a generic
base-style word (such as `briefs`) checks clean; a quoted mention of a new id in engine,
service or frontend code still finds, while a base-vocabulary word cannot be separated from
house vocabulary by its quoted token alone. `PackManifest.kind` accepts `style` and
`desk`, but the checked recipe, capability check and preview front door only support `desk`
today; a style-only recipe and capability contract wait for a second real need. See
[style authoring](style-authoring.md) for the house rows and
[composition engine](composition-engine.md) for the one composition law.
