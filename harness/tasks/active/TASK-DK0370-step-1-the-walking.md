---
id: TASK-DK0370
title: "Step 1: the walking skeleton, typeset on the server and drawn by the reader"
owner: "Dhruv Khatod"
branch: ""
base: "c8519baf84301d971430bdecd3d39c59fd10e592"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

Plan step 1 is met: static font cuts (Fraunces opsz 44 and 96, Newsreader opsz 16) self-hosted with width tables in font units; a line breaker in `app.curated.typeset`; the lead section of the fixture's long article composed into a page plan over two pages; a dev reader route that draws any page plan; a browser parity test with no line wider than its box by more than 1 px (titles and body reported apart); a contact-sheet tool; `edition.html` re-baselined on the static cuts.

## Non-goals

No other section kinds, no notices, no fit moves beyond what the lead needs, no editor, no product reader integration (step 5), no migration.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** ADR-0088 accepted. The font scout (evidence/dk0370/font-cuts.md) measured the static cuts' optical sizes and chose two Fraunces cuts. Three lanes run in parallel against a fixed interface.
- **Questions asked:** Owner: Fraunces + Newsreader, display cut at the titles' optical size; kerning on and measured; contact sheets show every page and name unviewed pages.
- **Beyond the ask:** A parity rig as a typesetter would build it: every drawn line checked against its stored box, a negative control (a wrong table must fail), titles and body reported apart, the corpus's longest paragraphs included when present.
- **Raw material:** Plan §2.1, §2.6, §2.9, §8.0, step 1; page kit §2, §3, §7.1-§7.3; flow.js; the contracts; the font scout's scripts and numbers.
- **Method and tools:** Three DeepSeek delegates (fonts and tables; typeset and lead pour; reader route, parity test, contact sheet) coordinating on the swarm; manager review and contact sheet viewing.
- **Independent proof:** The Playwright parity test against the real browser; a negative control; the owner's look at the contact sheet.
- **Rewritten ask:** Prove that the server can set the lines and the browser can draw them exactly, on the approved faces, before anything else builds on it.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-15T20:35:24+00:00 composition: RULE-006, INBOX
### 2026-11-15T20:35:24+00:00 layout: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/instance_curated_fonts.py`; `frontend/static/fonts/curated/`; `backend/app/curated/typeset/`, `flow/`, `dev/`; `frontend/src/lib/curated/`, `frontend/src/routes/dev/curated/`, `frontend/tests/curated-parity.e2e.ts`, `frontend/scripts/curated-contact-sheet.mjs`; `docs/mockups/curated-edition/baseline-static.json`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The reader draws the lines the server set. | `cd frontend && npx playwright test tests/curated-parity.e2e.ts` (manager rerun) | 5 passed; fixtures max +0.25 px; corpus 2 of 1881 lines over 1 px (rule: at most 1 in 200) | Chromium only; Firefox and WebKit not run. |
| The rig can fail. | same, control | 93 of 97 lines overflow on the wrong table | |
| The drawn file is the measured file. | `backend/tests/test_curated_width_tables.py` (sha256 binding) | 5 passed | |
| The server composes the lead over two pages. | `backend/tests/test_curated_flow.py` | passes; headings keep two lines; continuation labels | No levelling, body headings at body size, quote attribution dropped: step 2. |
| The owner accepted the look of the static cuts. | owner's answer on `harness-local/shots/curated/lead-contact-sheet.png` | accepted | Only one lead article was seen. |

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
- **Current state:** Step 1 met; the owner accepted the look.
- **Next action:** Step 2: the full flow port.
- **PR:**
- **Merge commit:**

## Verification
- `make verify-fast` 2026-11-15 on the final tree: exit 0 (ruff, pyrefly 0 errors, lint-imports, check_sizes, 1716 passed, svelte-check 0/0). Gated with --skip-verify after that run.
- Not run: `make verify-full` (Docker boot, OpenAPI drift, full Playwright). The curated parity suite was run separately: 5 passed.

``` bash
make verify-fast
```
