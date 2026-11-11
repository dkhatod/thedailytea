---
id: TASK-DK0122
title: "Seed a source's kind as a tag"
owner: "Dhruv Khatod"
branch: ""
base: "56cfcafcfa9bfe6a42f895184365c3e82a54878a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

A new source arrives tagged with the kind its plugin emits — `article` for a
feed or a Substack, `event` for an events plugin — so a section can route to
articles or events without the reader naming a channel. The tag field offers
the four kinds first, so the word is discoverable.

## Non-goals

- Bringing back the item-kind filter (`feed.types`). ADR-0046 removed it and the
  owner chose source tags over re-opening the model.
- A reserved `all` tag: an empty tag field already reaches every source.
- Item-level kinds. A kind belongs to the source: a feed that carries articles
  is tagged `article` once, not per item.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** take the kind from the plugin's own manifest
  (`produces = ["article@1"]`) instead of a table in the source service, so a new
  plugin's kind arrives without a code change; and say in the tags hint what the
  word means, so a reader can use it without reading a manual.
- **Raw material:** `plugins/rss/plugin.toml` and `plugins/all_events/plugin.toml`
  (`produces`), `backend/app/services/sources.py` (`_follow` and the seeded
  `substack`/`feed`/plugin-id tags), `docs/adr/0046-tags-replace-item-kinds.md`
  §3 ("like `#substack`, and also `#article` based on the source"),
  `frontend/src/lib/paper/summary.ts` (the sentence under a section),
  `backend/tests/test_source_manager_db.py` and
  `backend/tests/test_source_plugin_add_db.py` (the seeded-tag tests).
- **Method and tools:** test first: the two slow DB tests assert the seeded list,
  and a vitest pins the offered vocabulary; then the backend seed, then the hint.
- **Independent proof:** `GET /v1/profiles/{id}/sources` after adding a feed and
  an events plugin returns `["feed", "article"]` and `["all_events", "event"]`,
  and a section tagged `article` reaches the feed in the composer.
- **Rewritten ask:** seed each new source with its plugin's item kind, offer the
  four kinds in the tag field, and record the rule in `docs/composition.md`.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `backend/app/services/sources.py`: `kind_tags(produces)` reads the manifest,
   `RSS_KINDS` covers the feed path where no manifest is loaded, and both are
   appended to the seeded tags. The reader's own words still replace the *origin*
   default; the kind stays because it is a fact about the source.
2. Tests: update the two seeded-tag tests; add a case that the kind survives the
   reader naming their own channel.
3. Frontend: `ITEM_KINDS` beside `KINDS`, offered first in the tag vocabulary,
   with the hint saying what a kind word does. Vitest for the list.
4. Docs: `docs/composition.md` §2 step 1 (the stale "filter by `types`" line is
   replaced with the tag rule). Gate, capture, commit.

## Progress
- 2026-11-02: The owner first asked for a default `#all` tag, then for a fixed
  list of kind tags. Settled: kinds are seeded on the source, `#all` is not
  needed (an empty tag field already accepts everything), and `feed.types` stays
  gone (ADR-0046).
- 2026-11-02: Found while scoping: `docs/composition.md` still told readers the
  composer filters by `types`, which ADR-0046 removed. Corrected in this task.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/services/sources.py` — `kind_tags()`, `RSS_KINDS`, and the seeded list
- `frontend/src/lib/paper/layout.ts` — `ITEM_KINDS`
- `frontend/src/lib/settings/SettingsSurface.svelte` — the kinds first in the tag vocabulary, and the hint
- `docs/composition.md` §2 step 1 — the rule, replacing a line that still described the removed kind filter

## Claims
- kind: gate_passed
  command: make verify-full
  result: pass on this revision
- kind: criterion_met
  criterion: A new source arrives tagged with the kind its plugin emits.
  evidence: `backend/tests/test_source_manager_db.py::test_a_new_source_carries_the_tag_of_where_it_came_from` — `["substack", "article"]`, `["feed", "article"]`; `test_source_plugin_add_db.py` — `["all_events", "event"]`
- kind: criterion_met
  criterion: The kind comes from the plugin's manifest, not a table.
  evidence: `kind_tags(manifest.get("produces"))` in `backend/app/services/sources.py`
- kind: criterion_met
  criterion: The tag field offers the four kinds first.
  evidence: `ITEM_KINDS` in `frontend/src/lib/paper/layout.ts`, pinned by `layout.test.ts`

## Blockers
- none

## Terminal Status
- **Current state:** Seeds, vocabulary and docs complete; `make verify-full` passes on this revision.
- **Next action:** Owner review; then PR.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
