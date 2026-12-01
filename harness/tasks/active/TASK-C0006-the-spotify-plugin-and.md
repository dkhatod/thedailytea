---
id: TASK-C0006
title: "The Spotify plugin and the host's token step (issue 84, PR 2 of 3)"
owner: "CBSimmons5"
branch: "spotify-plugin"
base: "6776cfa9a2658fc3c345737ba902a4a91073155e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-C0005"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The second of the three pull requests in ADR-0111. A `spotify` plugin reads a
connected Spotify account (new releases from followed artists, new episodes of
saved podcasts, as `article@1` items), and the worker signs it in: the host
loads the source's connection through the source's owner, refreshes the token
and hands the plugin an `access_token` for that one fetch. A Spotify source
can be added through the existing `POST /v1/sources/plugin`. Built and tested
against a fake Spotify. There is no button on the page yet (PR 3).

## Non-goals

- The Connect, Connected, Reconnect and Disconnect states on the page, and the
  SvelteKit callback route (PR 3).
- Registering the Spotify app, and anything that needs its real credentials.
- A source made from a pasted Spotify link (the fallback in ADR-0111).

## Definition
- **Assumptions and readings:** The source reads followed artists and saved shows, over 14-day windows, one source per
  connected account.
- **Questions asked:** none before building. After real use the owner confirmed that new music and new podcasts
  both stay.
- **Beyond the ask:** a source can only point at **its owner's** connection:
  adding one for someone else's connection is a 404, and a row written that way
  anyway still fails `auth_required` at fetch time without calling Spotify
  (both tested). The token is in the plugin's in-memory config for one fetch,
  never in the stored config, an item or a log (tested). A connection that
  needs signing in again fails the source `auth_required` without calling the
  plugin, and the account service being down is `unreachable` and keeps the
  connection. One artist or show that cannot be read leaves the rest.
- **Raw material:** ADR-0111 (decisions 5 to 7), ADR-0045 and the `anilist`
  plugin (the shape of a configured plugin), `run_ingest` and the worker's
  threading of `secrets_key`, Spotify's Web API as documented (marked "to
  confirm" in the ADR), PR 1's connections service.
- **Method and tools:** the manifest gains `[auth] provider`; the host's token
  step lives in `services/plugin_auth.py` and runs before the run row (getting a token commits
  or rolls back its own transaction); the instance's apps are built in one place
  (`services.connections.provider_apps`) for the API and the worker; the plugin
  imports only the SDK. Fake Spotify Web API for the plugin; the fake account
  service from PR 1 behind the real guard for the end-to-end tests.
- **Independent proof:** 39 plugin tests, 6 manifest tests, 19 end-to-end tests
  on Postgres (expired token refreshed, revoked, outage, disconnected then
  reconnected, another user's connection, no token in storage); the full suite
  and `make verify-fast`.
- **Rewritten ask:** build the Spotify plugin and the worker's sign-in for it,
  prove them against a fake, and take `spotify.com` off the "no plugin" list.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Manifest `[auth]`, SDK field, the shared `provider_apps` builder.
2. The host's token step, threaded through the worker and refresh.
3. The plugin, its config schema, source identity and ownership check, catalog.
4. Tests, docs, gates.

## Progress
- 2026-11-11: built and tested against the fakes. Found while testing: a failed
  part (every show erroring) must not discard the other part's items, so only
  the account's own list failing ends the run.

## Recall
### 2026-12-01T18:19:46+00:00 plugins: none
### 2026-12-01T18:19:47+00:00 api: none
### 2026-12-01T18:19:47+00:00 schema: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `plugins/spotify/` (manifest, config schema, plugin).
- `backend/app/services/plugin_auth.py` (the token step, called from
  `services/ingest.py`), `worker.py` and
  `services/refresh.py` (threading), `services/connections.py`
  (`provider_apps`, `require_own_connection`), `plugins/manifest.py`
  and `sdk.py` (`auth_provider`).
- Tests: `test_plugin_spotify.py`, `test_spotify_ingest_db.py`,
  `connect_support.py`, `test_plugins_manifest.py`.
- PR: not opened yet.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: plugins/spotify/plugin.toml
- kind: criterion_met
  criterion: A source cannot borrow another user's connection
  evidence: backend/tests/test_spotify_ingest_db.py::test_a_source_cannot_borrow_another_users_connection

## Blockers
- none for this PR. Trying it against real Spotify needs the instance's
  Spotify app (docs/connect-spotify.md).

## Terminal Status
- **Current state:** built and tested against fakes; not yet reviewed.
- **Next action:** gates, then PR 3 (the page).
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
