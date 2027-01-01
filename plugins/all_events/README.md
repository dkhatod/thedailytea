# AllEvents city

Fetches one city's upcoming events from allevents.in as `event@1` items.

- `city` (readOnly, required): the allevents.in city slug; identity, one source per city.
- `window`, `limit`, `timezone` (settings): what one fetch keeps and the city's clock.

Check it offline: `make ext ARGS="check plugins/all_events"`. Contract and tests: `docs/plugins.md`, `backend/tests/test_plugin_all_events.py`.
