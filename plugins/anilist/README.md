# AniList

Fetches one public AniList user's watching and reading lists as `article@1` items.

- `username` (readOnly, required): the public AniList username; identity, one source per user.
- `new_episodes`, `upcoming_days`, `trending_anime`, `trending_manga`, `trending_limit`, `timezone` (settings): which parts of the list to print.

Check it offline: `make ext ARGS="check plugins/anilist"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_anilist.py`.
