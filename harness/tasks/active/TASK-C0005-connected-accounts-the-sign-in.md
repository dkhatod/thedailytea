---
id: TASK-C0005
title: "Connected accounts: the sign-in, encrypted tokens and refresh (issue 84, PR 1 of 3)"
owner: "CBSimmons5"
branch: "connected-accounts"
base: "1f2422cea12542f7cf10d8bbe89d5833d6c4071c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-C0004"]        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

The first of the three pull requests in ADR-0118. A signed-in user can connect an
outside account (Spotify) through the OAuth Authorization Code flow, with
`state` and PKCE; the connection and its tokens are stored per user and
encrypted; a valid access token can be obtained for a connection, refreshed
under a row lock so concurrent fetches refresh once; and a user can disconnect.
All of it is built and tested against a **fake Spotify**. There is no Spotify
plugin and no button on the page yet (PRs 2 and 3).

## Non-goals

- The `spotify` plugin and handing the token to it in `run_ingest` (PR 2).
- The Connect, Connected, Reconnect and Disconnect states on the page, and the
  SvelteKit callback route (PR 3).
- Registering the Spotify app, and anything that needs its real credentials.
- Removing `spotify.com` from the "no plugin" list (PR 2, when a plugin exists).

## Definition
- **Assumptions and readings:** One Spotify app serves the instance. Scopes are read-only. The existing `SECRETS_KEY`
  encrypts the tokens.
- **Questions asked:** none needed before building. ADR-0118 settled the approach and the owner asked to build it.
- **Beyond the ask:** state is stored only as a hash, single-use, expiring and
  **bound to the user who began it**, so a callback cannot be completed by
  someone else (tested with a second user). The return address is reduced to a
  path on this site (no open redirect). Tokens never reach a log, a URL or a
  response (tested). A revoked token marks the connection `needs_reconnect` and
  stops calling Spotify; an outage does not. Disconnect keeps the row, so the
  same account reconnecting restores the same id, which later sources will
  point at.
- **Raw material:** ADR-0118 (the decisions), ADR-0014 and `source_secrets.py`
  (encryption), the existing repository, migration and test conventions
  (`BaseRepository`, migration 0013, `tests/feeds.py`, `FakeWeb`), RFC 6749 and
  7636 (the flow and PKCE), and Spotify's token endpoint behaviour as checked
  on 2026-11-10 (`invalid_client` without credentials).
- **Method and tools:** a pure core module (`app/core/connections`), a
  user-scoped repository, a service that takes the HTTP client as a parameter,
  routes that build the instance's `ProviderApp` from settings. A fake Spotify
  (`tests/spotify_fake.py`) on `httpx.MockTransport` behind the real fetch-layer
  guard, which also verifies the client credentials and the PKCE verifier the way
  Spotify does. Real Postgres for the database tests.
- **Independent proof:** 61 new tests (27 pure, 34 on Postgres) including the
  concurrent-refresh test (five fetches, one refresh); the full suite,
  `make verify-fast`, the OpenAPI drift check and the schema-doc check; the
  data-model and API docs updated with the code.
- **Rewritten ask:** build the connected-accounts foundation for Spotify so the
  plugin and the page can be built on it, and prove it against a fake.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Settings (`PUBLIC_BASE_URL`, the Spotify app), the pure core, the migration.
2. Repository, service, routes, the app's provider HTTP client.
3. Fake Spotify and tests; docs; gates.

## Progress
- 2026-11-10: built and tested against the fake. A bad authorization code is
  mapped to "refused sign-in", and only a refresh the provider rejects marks a
  connection `needs_reconnect`.

## Recall
### 2026-11-10T17:07:55+00:00 api: none
### 2026-11-10T17:07:55+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Migration `000000000022` (`connections`, `connection_states`).
- `backend/app/core/connections/`, `repositories/connections.py`,
  `services/connections.py`, `api/v1/connections.py`.
- `backend/tests/spotify_fake.py`, `test_connections_rules.py`,
  `test_connections_db.py`.
- Docs: `data-model.md`, `schema.md` (regenerated), `auth-and-api.md`,
  `connect-spotify.md`, ADR-0118.
- PR: not opened yet.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/tests/test_connections_db.py
- kind: criterion_met
  criterion: A callback cannot be completed by a user other than the one who began the sign-in
  evidence: backend/tests/test_connections_db.py::test_another_users_sign_in_cannot_be_completed_by_someone_else
- kind: criterion_met
  criterion: Concurrent fetches refresh an expired token once
  evidence: backend/tests/test_connections_db.py::test_two_fetches_at_once_refresh_the_token_once

## Blockers
- none for this PR. PR 2 needs nothing external; trying it against real Spotify
  needs the instance's Spotify app (docs/connect-spotify.md).

## Terminal Status
- **Current state:** built and tested against a fake Spotify; not yet reviewed.
- **Next action:** gates, then review. Then the plugin (PR 2) and the page (PR 3).
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
