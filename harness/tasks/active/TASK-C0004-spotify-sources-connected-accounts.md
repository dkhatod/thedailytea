---
id: TASK-C0004
title: "Spotify sources: connected accounts and a Spotify plugin (issue 84), design and docs"
owner: "CBSimmons5"
branch: "spotify-connect"
base: "25eec55e3a0c194a079d25c2412917aa892ceffb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Issue 84 ("add Spotify sources") is designed and documented well enough that the
three pull requests that build it can start without re-deciding anything: a
proposed ADR for connected accounts and the Spotify plugin, and a setup guide
for the operator that explains the Spotify app, its settings, and why local
development uses `127.0.0.1`. **This task writes no code.**

## Non-goals

- Any code, migration, setting or test for Connect Spotify. Those are the three
  follow-up tasks named in the ADR's Rollout.
- Registering the Spotify app. That needs a person with a Spotify account, and
  its secret must not go through chat.
- The YouTube plugin (ADR-0046, Andy Chang, `feat/youtube-sources`).

## Definition
- **Assumptions and readings:** "Spotify sources" means new releases and podcast episodes from what a reader follows. I rejected
  a source per pasted link and keyless Apple or Deezer data, and kept both as fallbacks. Spotify rules
  marked "to confirm" are assumed, not tested.
- **Questions asked:** the owner rejected "each user registers a Spotify app", asked for a Connect Spotify
  button, and approved that design.
- **Beyond the ask:** state which facts are verified and which must be
  re-checked before anyone builds on them. Spotify's redirect rules, its
  development-mode account cap and its platform terms are from documentation as
  understood, not from a test, and are marked "to confirm" wherever they occur.
  Name the fallbacks (a source per pasted link, keyless Apple or Deezer data)
  so a Spotify limit does not end the ticket.
- **Raw material:** issue 84; `docs/looks-and-arrangement-design.md` (the
  Spotify line); ADR-0009, 0013, 0014, 0044, 0045 and 0046 (read from
  `feat/youtube-sources`); the plugin ingest code (`_plugin_config`); live
  requests on 2026-11-10: Spotify's token endpoint without credentials
  (HTTP 400 `invalid_client`), Spotify oEmbed, Apple iTunes lookup, Deezer,
  MusicBrainz and Last.fm.
- **Method and tools:** the repo's ADR template; claims separated into checked
  live and to confirm; remote branches scanned for ADR numbers so 0111 does not
  collide; `make verify-docs` (seam check, scrub, harness tests).
- **Independent proof:** the ADR is for Dhruv's review (the change adds a table
  and a plugin-auth seam, which the repo gates on an ADR and human review);
  `make verify-docs` passes; every link in the new docs resolves.
- **Rewritten ask:** write the design and the setup guide for Connect Spotify,
  accurately marked, and stop there.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Research the API options live and the team's existing plugin ADRs.
2. Write the ADR (proposed) and the operator guide.
3. Index them, link them from the design doc that first named Spotify.
4. Review with Dhruv, then open three tasks (connected accounts, the plugin,
   the page).

## Progress
- 2026-11-10: researched; wrote ADR-0111 and `docs/connect-spotify.md`. Found
  that ADR numbers 0046 to 0070 are taken on other branches and that Andy is
  building a YouTube plugin, so the ADR says how the two relate.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0111-connected-accounts-and-the-spotify-plugin.md` (proposed)
- `docs/connect-spotify.md`
- `docs/README.md` (index row) and `docs/looks-and-arrangement-design.md` (link)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-docs
  result: pass
- kind: file_exists
  path: docs/adr/0111-connected-accounts-and-the-spotify-plugin.md
- kind: file_exists
  path: docs/connect-spotify.md

## Blockers
- Building it needs a Spotify app (client ID and secret) registered by a person
  with a Spotify account, and Dhruv's review of the ADR.

## Terminal Status
- **Current state:** design and docs written, committed locally on `spotify-connect`.
- **Next action:** review by Dhruv; then the three build tasks.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-docs
```
