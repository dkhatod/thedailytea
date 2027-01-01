# Google News

Fetches one Google News topic or search as `article@1` items.

- `feed` (readOnly, required): topic or search words; identity, one source per feed.
- `edition`, `limit` (settings): country edition and headline count.

Check it offline: `make ext ARGS="check plugins/google_news"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_google_news.py`.
