# Spotify

Fetches one connected Spotify account's new releases and saved podcast episodes as `article@1` items.

- `connection_id` (readOnly, required): the connected account; identity, one source per account.
- `new_releases`, `release_days`, `max_artists`, `new_episodes`, `episode_days` (settings): which releases and episodes print.

Check it offline: `make ext ARGS="check plugins/spotify"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_spotify.py`.
