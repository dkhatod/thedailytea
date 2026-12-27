# Release Room

A quiet cut-paper sheet for one release: owned synthetic fixture rows with stated durations,
derived palette strip and the house presentation recipes. Data-only edits to `preview.json`,
`presentation.json`, `tokens.json` or `words.json` change the page with no engine edit.

`make compose-ext ARGS="check release_room"` validates the pack offline.
`make compose-ext ARGS="preview release_room --bundle <dir>"` writes the station bundle and PagePlan.
`scripts/owned_section_fixtures.py --warm-cache` seeds the reserved `.invalid` fixture picture
in the normal picture cache; `--render` needs the frontend Playwright install.

The poster is an owned synthetic fixture, not third-party artwork. The pack ships pins and facts,
never image bytes. Slice A implements the quiet sheet; loud field/rail/overprint/fragments rows
refuse with `presentation_recipe_unsupported`.
