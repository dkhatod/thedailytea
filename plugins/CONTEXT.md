# Subsystem: plugins directory — first-party source plugins

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `plugins/rss/plugin.toml` · `plugins/web_recipe/` · `backend/app/plugins/sdk.py`

## Key contract/invariants
- One folder per source plugin: a manifest, a Python module and a config schema; the shared boundary is `backend/app/plugins/sdk.py` and the manifest rules are `docs/plugins.md`'s.
- A plugin folder never imports another plugin or app internals; the import-linter boundary is `pyproject.toml` `[tool.importlinter]`. Network goes through the SDK fetch context (`docs/extension-seams.md`).

## Call/data flow
- The worker loads built-in plugins from this directory and an operator directory when PLUGINS_DIR is set; the ingest host calls each plugin's async fetch entry point and stores typed item envelopes.

## Tests and commands
- `uv run pytest backend/tests/test_plugin_rss.py backend/tests/test_plugin_substack.py backend/tests/test_plugin_youtube.py backend/tests/test_plugin_web_recipe.py -q`
- `uv run lint-imports`

## Known risks or uncertainty
- A manifest change updates its plugin's tests and `docs/plugins.md`; a shared parser change belongs in `backend/app/plugins/feedparse.py`, not a plugin copy.
