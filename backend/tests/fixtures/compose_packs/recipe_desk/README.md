# Recipe Desk pack

A data-first desk pack generated from `scripts/compose_ext_recipe/desk`.

- id: recipe_desk
- version: 0.1.0
- kind: desk
- owner: Edition/Compiler
- base style: magazine (schema 16)
- rows: desks.json, words.json
- provides: desk:recipe_desk
- ids: the pack and desk ids must not appear in the base style vocabulary; check refuses a colliding id (id_house_vocabulary)
- preview: preview.json (curated fixture pool, Weekend, A4 + phone)
- scope: rename-only baseline of the installed essays desk rows (`format: briefing`, claim `facts.kind == article`, `length_min_minutes: 10`, `page_cap: 1`, `position: 19`); only the id, name and `desk.how.<id>` label differ. Edit the rows to make a distinct desk.

## Use it

    make compose-ext ARGS="check <pack-folder>"
    make compose-ext ARGS="preview <pack-folder>"
    make compose-ext ARGS="list"

## Make it distinct

Edit the pack's rows; no engine or core edit is needed. Every key below is documented in
docs/composition-packs.md ("Make it distinct from the new-desk baseline").

- Routing and metrics in `desks.json`: change `claim` (typed fact path/op/value), `format`,
  `length_min_minutes`, `page_cap`, `priority` and `position`. A house `format` is `briefing`,
  `feature`, `agenda`, `watch_grid`, `watch_channels`, `wire` or `digest`; a pack can add its
  own `formats` row for a name the base style does not state.
- New structure: an added `formats` row names its `row_block`, `module_block`,
  `module_block_narrow` and optional `group_block`; ship those block rows in `blocks.json`,
  list `blocks.json` in `pack.json` `rows`, and use `style` roles the style already states.
  backend/tests/fixtures/compose_packs/index_desk is a checked worked example.
- Colour and typography: add `looks.json` with a new `look_id` row (same fields as an installed
  Look: `group`, `name`, `sentence`, `stock`, `ink`, `accent`, `accent_paper`, `second`,
  `paper`, `lead`, `weight`), list `looks.json` in `pack.json` `rows`, and set the desk row
  `look` to that `look_id`. For paper-wide colour, type and space overrides, make a style pack
  with `new style <id>` and its partial `tokens.json`.
- Words: keep the settings line `labels.desk.how.<id>` in `words.json`, and add the words a
  format's `detail_key`, `group_label` or `group_label_none` names.
- Verify: `make compose-ext ARGS="check <pack-folder>"` then
  `make compose-ext ARGS="preview <pack-folder>"`.

Edit the rows, not the engine. See docs/composition-packs.md.
