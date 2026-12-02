---
id: TASK-C0007
title: "Connect Spotify on the page: the tile, the callback and Reconnect (issue 84, PR 3 of 3)"
owner: "CBSimmons5"
branch: "spotify-connect-ui"
base: "7a165330d703a1b149f49d2d8e26182006f6d082"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-C0006"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The third and last pull request in ADR-0118. The Spotify tile in the Add menu
becomes real: **Connect Spotify** when nothing is connected, "Connected as
<name>" with **Add Spotify source** and **Disconnect** when it is, **Reconnect
Spotify** when it needs it, and a plain "not set up" when the instance has no
Spotify app. A SvelteKit route, `/connect/spotify/callback`, is where Spotify
sends the browser back. `spotify.com` leaves the "no plugin" lists, and a pasted
Spotify link now says to connect an account.

## Non-goals

- Registering the Spotify app, and anything that needs its real credentials.
- Spotify on the first-run setup page (it points at the Sources page).
- Showing which connection a source row belongs to.

## Definition
- **Assumptions and readings:** The card lives on the Sources page, and the setup page points there. The browser goes only
  to `accounts.spotify.com`.
- **Questions asked:** none needed. The card's states are ADR-0118 decision 8, which the owner approved.
- **Beyond the ask:** the browser is only ever sent to `accounts.spotify.com`
  (the Connect action refuses any other address the API returns). The callback
  puts no code, state or token in the address it redirects to, and a return
  with no state, an unknown state or a reused one is refused in plain words
  (all tested in a real browser). The query string never becomes page text. The
  return from Spotify has no `Origin`, so the route sends this site's own origin
  to the API's CSRF check (documented in the ADR). Disconnect keeps the source;
  reconnecting the same account restores it.
- **Raw material:** ADR-0118 (decision 8), the source manager and its add
  panel, the setup-card path, `apiFetch`, the fake API and its Playwright
  conventions, the API from PRs 1 and 2.
- **Method and tools:** pure helpers (`lib/paper/connections.ts`) for the card
  state, the notices and the landing path; form actions
  (`lib/server/connectionActions.ts`) so every button is a real form; the card
  inline in the source manager so it reuses its styles. The fake API gets the
  connection endpoints and the real `spotify` config schema. Spotify's own page
  is faked at the network edge in Playwright.
- **Independent proof:** 24 unit tests (helpers) and 20 server tests (callback
  route, actions) plus 13 Playwright cases (connect, return, add once, disconnect
  and reconnect, cancel, replayed and unknown state, no state, address text,
  not set up, a pasted link); screenshots of each state; the full suites.
- **Rewritten ask:** make the Spotify tile connect an account, add its source,
  and recover from disconnects, and prove it in a browser against a faked Spotify.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Helpers and tests; the action module and the callback route with tests.
2. The tile in the source manager; the page load and wiring.
3. The fake API and the Playwright spec; docs; gates.

## Progress
- 2026-11-11: built and tested. Found while testing: this SvelteKit refuses an
  external redirect unless it is allowed, so the Connect action allows only
  Spotify's own sign-in origin; and the add confirmation needed the same result
  shape as `addSource` to show "Following Spotify · Ada".

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/paper/connections.ts`, `lib/server/connectionActions.ts`,
  `routes/connect/spotify/callback/+server.ts`, the tile in `SourceManager.svelte`.
- Tests: `connections.test.ts`, `connectionActions.test.ts`, `callback.test.ts`,
  `routes/sources/connect-spotify.e2e.ts`; `tests/fake-api.mjs`.
- Docs: `docs/connect-spotify.md`, ADR-0118 (rollout and decisions).
- PR: not opened yet.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: frontend/src/routes/connect/spotify/callback/+server.ts
- kind: criterion_met
  criterion: A sign-in cannot be completed twice
  evidence: frontend/src/routes/sources/connect-spotify.e2e.ts (one sign-in cannot be completed twice)

## Blockers
- none for this PR. Trying it against real Spotify needs the instance's
  Spotify app (docs/connect-spotify.md).

## Terminal Status
- **Current state:** built and tested against fakes; not yet reviewed.
- **Next action:** gates, then review of the three PRs in order.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
