# Follow-up: remove AniList `timezone` after FormRoute lands

This lane deliberately keeps the key. `config.schema.json` marks it deprecated in
the description only; the plugin still formats today's prose on the reader's
clock and publishes the schedule box at local midnight.

Do this in a separate lane, after FormRoute consumes typed `airs_at`:

1. Amend ADR-0045 (gated, human merge) to state that AniList emits UTC instants
   and no zone, and that the paper converts at compose from `users.timezone`
   (stored location later).
2. Remove `timezone` from `DEFAULTS`, `_config`, the `Config` record and
   `config.schema.json`. Keep old stored configs readable: `_config` already
   ignores unknown keys, so no DB migration is needed.
3. Replace `_when`/`ZoneInfo` prose with UTC-labelled text, or drop the time from
   prose once the form prints it. Change `schedule_item`'s `published_at` to UTC
   midnight. Update `test_times_print_on_the_readers_clock` and the schema test.
4. Update `harness-local/freeze/dk0368_seed.py`, which still passes the key when
   creating AniList sources.

Not proved here: that FormRoute's compose-time zone conversion exists yet.
