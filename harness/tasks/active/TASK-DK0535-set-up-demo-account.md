---
id: TASK-DK0535
title: "Set up demo account with sources"
owner: "Dhruv Khatod"
branch: ""
base: "0353721abd359e6a0e677152bc6bb75c4573efed"
status: NOT_STARTED
subproject: onboarding
depends_on: []
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal
Create a local demo account with starter Substacks and other feeds. Point the local app at the local database.

## Non-goals
Do not change the cloud database or add Spotify or Google News.

## Definition
- **Assumptions and readings:** Use the existing local PostgreSQL and onboarding services; the user wants a separate fake account.
- **Questions asked:** The user chose the local app and requested the local database as default.
- **Beyond the ask:** Preserve the cloud connection for rollback and verify login and source ownership.
- **Raw material:** Local database configuration, onboarding catalog, signup and source services.
- **Method and tools:** Use existing setup and application services, not new production code.
- **Independent proof:** Check authentication and scoped source records against the local database.
- **Rewritten ask:** Create a usable local demo paper with starter Substacks and other feeds, excluding Spotify and Google News, and switch local defaults safely.

## Budget
Use existing mechanisms; no new dependencies.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The local app signs into the demo account and reads its sources.
- **Plausible failure:** URLs point to different databases or sources belong to another account.
- **Falsifier:** Verify both database URLs and sign in, then query sources scoped to the demo user.

## Plan
1. Switch both local database URLs, keeping a private rollback copy.
2. Create the account and sources with existing services.
3. Verify login, sources, and configuration.

## Progress
- The user chose local setup and asked to switch the default database.

## Claims
Pending verification.

## Artifacts
Local configuration and local database.

## Blockers
None known.

## Terminal Status
In progress.

## Evidence
- Local URLs both point to localhost:5432/dailytea; original environment is in .env.before-local-demo.
- Login through the application service passed. Nine sources are linked: six starter Substacks and three RSS feeds.
- Both section windows are set to 30d. The real curated composer has not been independently proven to honor these windows.
- First and follow-up compose jobs succeeded, but only Doomberg was refreshed and one item ingested. A full multi-source edition remains unproved.
- Gate not run: operational setup is incomplete and the ingestion blocker remains.
