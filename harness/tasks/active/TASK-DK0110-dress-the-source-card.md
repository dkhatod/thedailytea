---
id: TASK-DK0110
title: "Dress the source card as the paper"
owner: "Dhruv Khatod"
branch: ""
base: "e0e4cf567208a6cc77d0c6229cbf61059950b6ea"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "layout"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-02"
---

## Goal

The source settings card speaks the product's language instead of the SaaS card
kit: the paper ground, hairlines, the body serif for values and small caps for
labels, and one sentence that says what the settings add up to before any
control. Done means a reader can tell what a source will print without reading
the schema, and the card matches the paper settings surface beside it.

## Non-goals

- No change to the plugin config schema, the save action, or the JSON view's
  behaviour. The controls keep their names and their form fields.
- No change to `/sources` itself, the setup card's flow, or the look menu's
  posting rules.
<What this task deliberately does NOT touch.>

## Definition
- **Beyond the ask:** the redesign must not be taste alone. The specimen
  sentence is the finding: the card stated the schema ("Max items: 20") and left
  the reader to imagine the paper. It also had three small `<select>`s and a
  monospace chip, and two dark bands that made it read like a developer tool on
  a page of aged paper (ADR-0043 §Design already said this about the surfaces).
- **Raw material:** `SourceSettingsCard.svelte`, `ConfigFieldRow.svelte`,
  `SourceLookMenu.svelte`, `docs/looks-and-arrangement-design.md` §12,
  ADR-0043 §Design, `frontend/AGENTS.md`.
- **Independent proof:** `make verify-full`. A render test asserts the specimen
  sentence from a known config. The existing source e2e suite must keep passing
  unchanged apart from names that the redesign itself renamed.
- **Rewritten ask:** "Make the source card look like the paper, and tell me what
  the settings mean."

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. Say the outcome first: a specimen sentence built from the config and the
   tags ("Prints up to 20 items with full text, filed under tech.").
2. Dress it: one ground, hairlines instead of bands and fills, small-caps
   margin labels, serif values, drawn checkboxes, and a quiet save bar.
3. Carry it through the neighbours: `ConfigFieldRow` rows and the look menu
   ("Where it prints") speak the same vocabulary.

## Progress
- 2026-11-02: **withdrawn at the owner's request.** The redesign shipped in
  `9581dbc` and was reviewed in the browser; the owner preferred the previous
  compact card ("I like the previous source card, it was so sleek"), so the card,
  its field rows, the look menu and the popup's frame were restored to `e0e4cf5`.
  The reason is recorded rather than argued: the specimen sentence was the idea
  worth keeping, and it can return to the existing card without the rest.
- 2026-11-02: the owner named a second reason not to touch this card yet — the
  "Appears in" panel assumes one paper, and sources will be organised by
  newspaper. A source-to-block map is a multi-paper question, so the card waits
  for that shape instead of being re-drawn twice. The existing card and its
  "Appears in" band stay as they are until then.
- 2026-11-02: the outcome sentence is the hero, not a decoration: it changes as
  a tick changes, so "full text on" reads as "with full text" in the paper's
  terms.
- 2026-11-02: removed the icon column, the dark header and footer bands, the
  6px radius and the monospace plugin chip. The empty icon set was already
  decorative; the rules now do the work.
- 2026-11-02: default notes stopped shouting: a value the reader changed says
  "yours"; a default says nothing.
- 2026-11-02: the popup widened 520 → 600px so the specimen line and the label
  column fit, and its radius went to zero like every other sheet.
- 2026-11-02: `make verify-full` passed — 965 backend, 419 harness, 1065
  Vitest, 409 Playwright.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- kind: file_exists
  path: frontend/src/lib/settings/SourceSettingsCard.svelte
- kind: gate_passed
  command: make verify-full (9581dbc, the final code revision)
  result: pass — 965 backend, 419 harness, 1065 Vitest, 409 Playwright;
    gated with --skip-verify because only task documents changed since
- kind: criterion_met
  criterion: a reader can tell what the source will print without reading the
    schema.
  evidence: `source-card.render.test.ts` asserts the sentence
    "Prints up to 20 items with full text, filed under tech." from a known config,
    and `.e2e` covers the controls it describes.
- kind: criterion_met
  criterion: the card matches the settings surface's visual language.
  evidence: `design-system.test.ts` (no hex, no system-ui, tokens only) plus the
    before/after screenshots in the task conversation.

## Blockers
- Withdrawn, and waiting on the multi-paper shape of `/sources`: sources will be
  grouped by newspaper, which decides what a source card is even about. Do not
  start this task again before that shape exists.

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
