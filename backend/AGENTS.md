# backend/AGENTS.md

Root `AGENTS.md` applies. These rules cover backend work only.

## Layering

- import-linter is the arbiter. Do not add an `ignore_imports` entry to pass
  the check. Move the code or change the design.
- Keep routes thin. Put logic in services and persistence in repositories.
- A change to a layer contract or a reserved seam is a `spec` doc trigger.
  Stop and follow the root file.

## Settings

For each backend setting, define and validate its default, then test both
the default and a non-default value. Apply the root configurability rule
first.

## Typing, tests, and proportionality

- Test behavior at the consuming surface (the endpoint or the service), not
  only the helper. A helper's unit test cannot detect a missing integration.
- Prove scoping and immutability with tests, not by reading the code.
- Keep performance, privacy, and extensibility proportional: measure a
  query or hot path before optimising it, keep queries scoped (root
  invariants), log no secrets or item content, and extend through the
  plugin SDK seam rather than around it.
- DB tests (`slow`-marked) need a Postgres at Alembic head. Tests read
  `TEST_DATABASE_URL` from the environment or `.env` (see
  `docs/development-databases.md`), never `DATABASE_URL` or a localhost
  fallback; run `uv run pytest <file>` with it set. Only `slow`-marked tests
  skip when it is unset; unmarked tests that reach the database fail honestly.
  Pure tests that never open a connection pass `database_url=DEAD_URL` to
  `tests.support.app_settings` so the fast suite runs with `--test-db skip`.
  Fixtures provision/migrate worker and scratch databases themselves
  (`tests/db_server.py`); a pre-existing database at the wrong revision
  fails fast with the remedy in the message (`require_database_at_head`) —
  follow it verbatim instead of debugging phantom failures.
