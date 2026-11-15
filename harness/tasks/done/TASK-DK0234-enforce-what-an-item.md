---
id: TASK-DK0234
title: "Enforce what an item can carry before a look is chosen"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`allowed_looks` exists in `looks.py` and **no caller uses it**, so a Spotify `track` can be printed as a `story`
and a recipe's title-only item can be printed as an article with a headline and no text. Done means a look is chosen only
when the item can carry it: eligibility is **derived** from the fields the item actually has against the look's `needs`,
a refused look records `because: "unmet"` naming the field, and a plugin or recipe declares only the fields it can fill
— never a look.

## Non-goals

No change to what a look draws, no new look, no stance change, no page grammar change. It does not
choose the look (the composer and the reader do) and it does not decide the page (M2's archetypes do).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The user's example (a track must not be an article) is already *written down* as
  `ALLOWED_LOOKS` and never consulted — so the defect is not a missing rule, it is an unconsulted one, the *two authors*
  class. I read the ask as "make capability the gate", not "add a table", because a table has to be kept in step with
  every new plugin and recipe, and the owner has just asked about recipes, which are data the composer cannot enumerate
  at build time.
- **Questions asked:** asked how a plugin's items should get their presentation; the owner chose **capability + kind**,
  and asked whether recipes should be explicit or derived. Answer recorded in this task's Plan: **derived**, because a
  recipe already declares the fields it extracts (`title`, `url`, `body`, `summary`, `author`, `image`, `published_at`,
  `external_id`), so a title-only recipe is an item with no body and the same rule covers it without a recipe-specific
  table.
- **Beyond the ask:** a professional would make the **refusal legible and narrow**: `unmet` naming the missing field,
  then the next eligible look rather than the fallback — so a track whose art has not fetched yet prints as a `line`
  today and a `tile` when the art arrives, and the page says which. That turns a guardrail into a gradient instead of a
  cliff.
- **Raw material:** `looks.py` (`LOOKS[...].needs`, `DEFAULT_LOOKS`, `ALLOWED_LOOKS`, `allowed_looks`,
  `resolve_look`), the item envelope (`docs/plugins.md` §3, `app/plugins/sdk.py`), one plugin manifest
  (`plugins/youtube/plugin.toml` `produces`), one recipe (`web_recipe` fields, `backend/app/plugins/recipe.py`), the
  profile (`intent/profile.py` — what it already counts per item), and `services/layout_resolved.py` (the answer's
  `because`/`decided_by` shape).
- **Method and tools:** derive `eligible(item, look)` from `needs ⊆ fields`; keep `allowed_looks` as the *computed*
  function rather than a second table (or delete it once the derivation exists and the tests agree); make `resolve_look`
  consult it before narrowing by span; and let the plugin manifest keep `produces` only.
- **Independent proof:** four falsifiers, red-before: (1) a `track` with `look: "story"` resolves to something else with
  `because: "unmet"` naming `body`; (2) a title-only `web_recipe` item cannot be a `story` for the same reason; (3) a
  `video` with art and no body may be a `tile` but not a `story`; (4) an item that has every field a look needs keeps
  its reader-chosen look unchanged, so the guardrail does not override a legitimate choice. Plus: `allowed_looks` and
  the derivation name the same set for every known kind, or the table is deleted.
- **Rewritten ask:** "Make what an item carries decide which looks it may print in: derive eligibility from the look's
  `needs` against the item's real fields, refuse with `unmet` naming the field, let a plugin or recipe declare only its
  fields, and prove a track and a title-only recipe can never be stories."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write `eligible(fields, look)` and a table of every look's `needs` against every known kind's fields; publish
   the table in the task before changing code, so the disagreement with `ALLOWED_LOOKS` is visible.
2. Consult it in `resolve_look` before any narrowing; `because: "unmet"` names the missing field, and the next eligible
   look wins rather than the fallback.
3. Recipes: the capability is the recipe's declared fields **and** the item's actual payload; a declared field the item
   leaves empty counts as missing, with the field named. No recipe-specific code path.
4. Four tests as above, plus one that deletes or agrees with `ALLOWED_LOOKS`.
5. Run the composition suite and the layout tests: the settings surface's `resolved` answer must now report `unmet` too.


## Progress
- 2026-11-11: opened from the owner's Spotify question. `allowed_looks` is defined and called
  by nobody, which is the whole defect. Owner chose capability-derived eligibility over a table.

## Recall
### 2026-11-11T10:56:53+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
