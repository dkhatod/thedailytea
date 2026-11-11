---
id: TASK-DK0118
title: "Seed a new source with a default tag"
owner: "Dhruv Khatod"
branch: ""
base: "4f550819283fe9d26bcc126db05969a7b23a665c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

Every followed source starts with one tag that says where it came from, so a
section can filter by a tag before the reader has named a channel: `substack`
(a Substack), `feed` (any other RSS or Atom feed), or the plugin's own id (a
configured plugin). Done means an added source lists that tag in the paper's
source list, and the reader can replace it with the channel API in the same
step.

## Non-goals

- No manifest field and no plugin SDK change: the default is decided where the
  source is created, because a Substack and a blog are both the `rss` plugin.
- No new request field yet. Choosing the tag as you add a source is the next
  task; this one only seeds the value.
- No change to the settings surface's "What prints" row. It goes after the
  seeding lands.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep the default editable. A seeded tag the reader cannot
  remove is a locked setting, so it stays an ordinary channel: the existing
  `PUT /v1/sources/{id}/tags` replaces it, and a test proves it.
- **Raw material:** `backend/app/services/sources.py` (`add_substack`,
  `add_feed`, `add_configured`, `RESERVED_TAGS`), `docs/plugins.md` §4,
  `backend/tests/test_source_manager_db.py`,
  `backend/tests/test_source_plugin_add_db.py`.
- **Method and tools:** Seed the tag at each call site; assert at the API
  surface (the paper's source list), not on the helper.
- **Independent proof:** the two DB tests below, plus `make verify-fast`.
- **Rewritten ask:** Give a new source a default tag derived from where it came
  from, keep it editable, and prove both at the API.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `FEED_TAG` in the sources service; `add_feed` seeds it, `add_configured`
   seeds the plugin id, `add_substack` keeps its own.
2. Prove it at the paper's source list, and that the reader can replace it.
3. Prove a configured plugin source carries its id.

## Progress
- 2026-11-02: Seeded `feed` for a generic feed and the plugin id for a
  configured plugin; a Substack already had `substack`. The owner chose
  "seed first, then drop `What prints`", so this lands before that row goes.

## Recall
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
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
