# Substack

Fetches one Substack publication's feed or writer profile as `article@1` items.

- `url` (readOnly, required): publication feed or writer profile; identity, one source per Substack.
- `include_paid`, `full_text`, `include_images` (settings): paid-post and extraction policy.
- `session_cookie` (secret): optional write-only login for paid posts you subscribe to.

Check it offline: `make ext ARGS="check plugins/substack"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_substack.py`.
