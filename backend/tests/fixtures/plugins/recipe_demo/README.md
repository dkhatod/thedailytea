# Recipe Demo

Minimal source plugin scaffolded from `scripts/ext_recipe/source`; one RSS/Atom feed at `config.url`.

- `url` (readOnly, required): source identity; one source per feed URL.
- `include_images` (setting, default `true`): keep images parsed from the feed.

Check it offline: `make ext ARGS="check <path-to-recipe_demo>"`.
The contract owner is `backend/thedailytea_sdk/manifest.py`; docs are `docs/plugins.md` and `docs/extension-seams.md`.
