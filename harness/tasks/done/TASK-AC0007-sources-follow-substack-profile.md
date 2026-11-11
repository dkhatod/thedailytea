---
id: TASK-AC0007
title: "sources: follow Substack profile, share and custom-domain post links"
owner: "Andy Chang"
branch: "fix/substack-plugin"
base: "f24ad247406fb33d355a009c9c205ea1730f7fc8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every Substack link a reader copies, from the Substack app, the website or a
share sheet, adds the right publication:
- `substack.com/@name` (a writer's profile);
- `open.substack.com/pub/name/…` (the app's share link);
- `<custom domain>/p/<post>`.

A Substack page that names no publication (`substack.com/home/post/p-…`) is
refused with what to paste instead.

## Non-goals

- The paper's 24-page ceiling, and what happens to a very long story there
  (ADR-0051, composition). The owner asked about it in the same message. It is
  explained to them and left to Dhruv.
- A custom domain's home page: it could be any site, so it is still tried as
  a plain feed.
- Removing duplicate sources: following `@name` and `name.substack.com` makes
  two sources. The composer's canonical-URL check prints each post once.

## Definition

- **Assumptions and readings:**
  - "It should be able to get from other links like `https://substack.com/@name`"
    reads as: the Substack add flow should accept the links Substack's own app
    and website give readers.
  - A profile is not a publication. `@name` is not always the publication's
    address, so a guess could follow a different, real newsletter.
- **Questions asked:**
  - **How to find a profile's publication?** Owner: look up the profile on each
    fetch (recommended), not assume `@name` = `name.substack.com`.
  - **Also fix share links, custom-domain post links, and the app post-link
    error?** Owner: yes, all three.
- **Beyond the ask:**
  - Use the profile's own answer (`primaryPublication`), not a naming guess.
  - Every refusal says exactly what to paste.
  - Nothing changes for existing sources (no migration).
  - The paid-post proof and the login are still asked of the real
    publication host, not of substack.com.
- **Raw material:**
  - The live link shapes, run through `normalize_substack` and `detectSource`
    on `main`, 2026-11-11.
  - Substack's public profile endpoint, checked for 7 handles plus a missing
    one (404 `profile not found`).
  - The plugin as reworked on `main` (ADR-0070).
- **Method and tools:**
  - Unit tests on the link rules, using every shape.
  - Plugin tests with a fake that answers the profile on substack.com and the
    feed and archive on the named host. Mutation-checked: dropping the
    custom-domain branch fails a test.
  - One slow end-to-end test: add through `POST /v1/sources/substack`, then
    refresh, then the stored items.
  - A live run of the plugin against real profiles.
- **Independent proof:**
  - **Live:** `@astralcodexten` gave 20 items through its custom domain, and
    `@heathercoxrichardson` gave 17.
  - **A made-up handle** fails as `not_found`.
  - **The tests that failed** also fail on an untouched `main` worktree.
- **Rewritten ask:** make the Substack add flow follow the publication behind
  every link Substack gives readers, a profile through Substack's own answer;
  refuse the rest with what to paste.

## Plan
1. `normalize_substack`: share links map to the publication; profiles are
   stored as themselves; other substack.com pages are refused.
2. Substack plugin: `profile_feed` resolves a profile's `primaryPublication`
   before reading the feed.
3. Sources page: `substack.com` and `/p/<slug>` links go to the Substack route;
   app pages show the message.
4. Tests, then ADR-0077 and `docs/plugins.md`.

## Progress
- 2026-11-11: On `main` (f24ad24), Dhruv's 59ca34f had already fixed the
  archive API change the owner reported earlier. This task is only the link
  shapes.
- 2026-11-11: The test database was at migration 15, so many unrelated tests
  failed. Migrated only `dailytea_test` to 18 (`DATABASE_DIRECT_URL` set to the
  test URL). 104 of the 119 failures then passed. The other 15 fail identically
  on a clean `main` worktree.

## Recall
### 2026-11-11T21:33:50+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/core/sources/substack.py`, `plugins/substack/substack/__init__.py`, `plugins/substack/config.schema.json`
- `frontend/src/lib/paper/sources.ts`
- Tests: `backend/tests/test_sources_rules.py`, `test_plugin_substack.py`, `test_substack_db.py`, `frontend/src/lib/paper/sources.test.ts`
- `docs/adr/0077-substack-links-a-reader-copies.md`, `docs/plugins.md`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Every Substack link shape maps to the right source | `uv run pytest backend/tests/test_sources_rules.py -q` | 65 passed | that a real profile's publication is right; see the live row |
| A profile follows the publication it names, and fails typed otherwise | `uv run pytest backend/tests/test_plugin_substack.py -q` | 59 passed; mutation of the custom-domain branch fails 1 | real Substack answers, beyond the live row |
| Adding a profile through the API stores it and the refresh reads its publication | `uv run pytest backend/tests/test_substack_db.py -q -k profile` | 1 passed | the sources page's form submit (covered by detectSource tests only) |
| Real profiles resolve | live run of `substack.fetch` on `@astralcodexten`, `@heathercoxrichardson`, a made-up handle | 20 items, 17 items, `not_found` | profiles with no primary publication, live |
| The sources page routes every shape | `npx vitest --run` | 1324 passed; svelte-check 0 errors | Playwright: browsers not installed here |
| No regression | `uv run pytest backend/tests -q --ignore=backend/tests/test_recipe_desk.py`, then the failures on a clean `main` worktree | the remaining 13 failures and 2 errors also fail on `main` | `test_recipe_desk.py` does not collect on Windows (cp1252), on `main` too |

## Blockers
- none

## Terminal Status
- **Current state:** merged (PR #104).
- **Next action:** none. The task close is committed after the merge, in its own PR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/104
- **Merge commit:** 54f265c

## Verification

``` bash
uv run pytest backend/tests/test_sources_rules.py backend/tests/test_plugin_substack.py backend/tests/test_substack_db.py -q
cd frontend ; npx vitest --run
```
