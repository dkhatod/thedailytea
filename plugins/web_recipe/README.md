# Web recipe

Fetches one listing page through a declarative scrape recipe as `article@1` items.

- `url`, `items` (readOnly, required): listing page and item selector; identity, two lists on one page are two sources.
- `mode`, `fields`, `limit` (settings): fetch mode, field selectors and item cap.

Check it offline: `make ext ARGS="check plugins/web_recipe"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_web_recipe.py`.
