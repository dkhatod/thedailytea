# RSS / Atom feed

Fetches one RSS or Atom feed as `article@1` items.

- `url` (readOnly, required): the feed URL; identity, one source per feed.
- `full_text`, `fetch_full_story`, `include_images` (settings): extraction and image policy.

Check it offline: `make ext ARGS="check plugins/rss"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_rss.py`.
