# YouTube

Fetches one YouTube channel, playlist or video's channel as `video@1` items.

- `url` (readOnly, required): channel or playlist address; identity, one source per channel/playlist.
- `limit`, `duration_limit` (settings): newest-video count and optional read-length probe count.
- `api_key` (secret): optional write-only Data API key for richer metadata.

Check it offline: `make ext ARGS="check plugins/youtube"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_youtube.py`.
