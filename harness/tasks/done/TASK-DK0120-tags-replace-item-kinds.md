---
id: TASK-DK0120
title: "Tags replace item kinds"
owner: "Dhruv Khatod"
branch: ""
base: "e68ef64cefcdd4bfaf8413fcc558b295e3bfacba"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

The settings surface no longer asks "What prints". A section selects by source
alias and by tag only: `feed.types` is gone from the model, the presets stop
writing it, and a stored key is ignored. Done means a section's editable
controls are Tags, Look back and Items, and a paper saved before this change
prints exactly what it printed before until its next save (which drops the
key).

## Non-goals

- No change to how an item's kind is displayed (`KINDS` stays a display
  vocabulary).
- No fix for a video in the lead module: if one renders badly, that is a
  renderer task. ADR-0046 records the trade.
- No migration: stored editions are immutable, and a layout key is dropped on
  its next save, not rewritten in place.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the removal is proved in both directions — a stored key
  changes nothing, and a submitted key cannot sneak back in (the validator
  refuses it, so the frontend must drop it).
- **Raw material:** `backend/app/services/compose.py` (`Feed`, `_feed_of`,
  `_feed_match`), `backend/app/core/papers.py` (presets),
  `backend/app/services/layouts.py` (`FEED_KEYS`),
  `frontend/src/lib/settings/SettingsSurface.svelte`,
  `frontend/src/lib/paper/layout.ts`, `docs/composer-design.md` §3.2.
- **Method and tools:** prove it at the composed edition (a video prints), at
  the validator (an unknown `types` key is refused), and at the rendered
  surface (no "What prints" row, and one sentence per section still reads).
- **Independent proof:** the four updated backend tests, the two updated
  Playwright tests, and `make verify-full`.
- **Rewritten ask:** Remove the item-kind filter from the layout model, the
  presets and the settings surface, keep stored papers printing the same, and
  record the trade in an ADR.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `Feed` loses `types`; `_feed_of` stops reading it; `_feed_match` stops
   filtering. `FEED_KEYS` and `BLOCK_SELECTION_KEYS` drop it.
2. Presets stop writing `feed.types`.
3. The settings surface loses the row and its `kindsrow`/`.kinds` styles;
   `summary.ts` loses `describeKinds`.
4. `layout.ts` drops the key on read-in and on save.
5. ADR-0046, two doc paragraphs, and the tests that proved the old contract.

## Progress
- 2026-11-02: Owner chose "remove kind filtering, tags only" over hiding the
  filter, knowing a video can now reach the front page's lead module.
- 2026-11-02: Removed from model, presets, surface and both docs; ADR-0046
  drafted. Tests inverted to prove the key is ignored.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- A section has no kind control: the settings surface shows Tags, Look back and
  Items (`settings.copy.e2e.ts`, "says what the empty tag field means").
- A stored `feed.types` changes nothing: `test_a_stored_kind_filter_is_ignored`
  proves both kinds come through.
- A submitted `types` key cannot return: the layout validator refuses it as an
  unknown key, and `layout.ts` drops it before the POST.
- A video prints now (`test_the_front_page_takes_every_kind`), which exposed a
  latent bug: a tile placement wrote `role="tile"` into `edition_items`, whose
  constraint allows only `main`, `filler`, `pull_quote`. The row now carries
  the drawing role, and the unit stays in `display`.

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

## Verification
- `make verify-full` on this revision: PASS (ruff, Pyrefly, import-linter,
  999 fast pytest + 426 slow, svelte-check 0/0, Playwright 412/412).
- `docs/adr/0046-tags-replace-item-kinds.md` drafted for human review.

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
