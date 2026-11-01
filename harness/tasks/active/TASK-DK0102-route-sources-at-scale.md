---
id: TASK-DK0102
title: "Route sources at scale: channels, pins and coverage"
owner: "Dhruv Khatod"
branch: ""
base: "779b8af8cf419e12620aedb491d0e95b5d087141"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0098"]        # the editor and the one save path
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make routing a paper work at 10,000 sources, and make a quiet section visible
without wasting paper.

Done means:

- A reader names a few **channels** (tags), and assigns sources to them, one at
  a time and in bulk. Every source carries zero or more channels.
- A section routes by channel (`feed.tags`) with a source list that is a
  **search**, not a table: an alias pins a source to a section and wins over
  its channel.
- The editor shows **coverage** in counts: how many sources are in each
  section, how many are in none, and how many items each section would print
  in the look-back window.
- A section with nothing prints **no band and no page**, and the edition page
  says the section was quiet, so the reader knows without ink being spent.
- The last section may be a catch-all, so no source disappears silently.

## Non-goals

- No auto-placement: the machine may suggest, never move a source alone.
- No source-by-section matrix and no 10,000-row list.
- No drag-and-drop canvas and no free positioning (see below).
- No change to ranking, cuts or the page contract.
- No free-text tag syntax in a *section*: a channel is named by the reader and
  chosen by name from a list.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the failure mode at scale is silence, not clutter. A
  source with no channel and no pin must be named as unrouted, and a section
  that would print nothing must be named as quiet before the edition is made.
  The reader must also be able to get back: removing a channel returns its
  sources to "unrouted", never deletes them.
  Agreement (owner, 2026-11-01): channels first, pins as exceptions, quiet
  sections print no band and say so on screen. Reason: an empty page costs
  paper and ink.
- **Raw material:** `backend/app/services/compose.py` (`_feed_match`,
  `MAX_ITEMS_PER_EDITION`), `backend/app/composition/pipeline.py` (`select`,
  `window_delta`), `backend/app/repositories/editions.py` (`frozen_layout`,
  `editions.frozen_layout` column), `backend/app/repositories/sources.py`
  (`tags` are written at insert only), `backend/app/services/layouts.py`
  (the validator's `FEED_KEYS`), `frontend/src/lib/paper/layout.ts`,
  `frontend/src/routes/papers/[slug]/settings/`,
  `frontend/src/routes/sources/`, `docs/composer-design.md` §3.1, §3.2, §13,
  `docs/composer-extensibility.md` §9, ADR-0038.
- **Method and tools:** test-driven at the consuming surface. A source-tag
  write endpoint (scoped, `user_id`), a bulk assign by alias list, and a
  coverage function that takes the pool and the layout and returns counts (pure,
  no database). Reuse `_feed_of` for routing; do not add a second matcher.
  Playwright for assign-in-bulk and the coverage summary.
- **Independent proof:** `make verify-full`. A composed edition where two
  channels print, one is quiet, and the edition page names the quiet one with
  its section title; the printed HTML contains no band for it. A Playwright
  path that names a channel, assigns two sources, saves, composes, and sees
  both print.
- **Rewritten ask:** "Give a paper with thousands of sources a way to route by
  a few reader-named channels, pin the exceptions by search, see coverage as
  counts, and learn about a quiet section without printing an empty page."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain api --domain frontend
   --for TASK-DK0102`.
2. Backend: `PUT /v1/sources/{id}/tags` and a bulk `PUT /v1/sources/tags`
   (alias list → add/remove a channel), both user-scoped, 404 for another
   user's source. Tests: scoping, idempotence, a channel name the same as an
   existing one, a source with no tags.
3. Backend: derive quiet sections from `frozen_layout` minus printed
   `edition_items` at read time, and return them on the edition. No schema
   change and no write to `editions` (immutability). Test: a composed edition
   with one quiet section names it.
4. Frontend: a channels manager on `/sources` (create, rename, assign in bulk
   from a filtered list), and the section card's chooser becomes "channels by
   name" plus a source search that writes pins.
5. Frontend: coverage counts on the settings page ("N sources unrouted", "N
   items in 7 days" per section), computed by one pure function over
   `GET /v1/profiles/{id}/sources` and the layout, and a dry-run that composes
   nothing.
6. Edition page: a quiet-section line that says the title and links to the
   section's settings. Printed output unchanged. The section's `empty`
   sentence becomes that on-screen line (today it is authored and validated
   but read by nothing), so one piece of copy serves the quiet state and no
   page is spent on it.
7. Composer: allow a catch-all last section (empty `feed` already means every
   source — test it, do not change it), and confirm a quiet section emits no
   band and no page.
8. Docs: `composer-design.md` §3.1/§3.2 (channels) and §9 (coverage). Gate:
   `--status READY_FOR_REVIEW --full`.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-01T17:13:13+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED (Definition agreed with the owner 2026-11-01).
- **Next action:** step 1 of the Plan.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
