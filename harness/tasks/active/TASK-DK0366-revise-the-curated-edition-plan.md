---
id: TASK-DK0366
title: "Revise the curated-edition plan for step 0"
owner: "Dhruv Khatod"
branch: ""
base: "6f9ff91c8be1fa90f170816bc84d1e30bb3f044e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

`docs/curated-edition-implementation-plan.md` states the gaps found in the manager's read
(fonts and optical size, the phone frame as a style parameter, a paper test of a second
style, real material early, module split, the ADR before gated code) as plan text, and
steps 0 to 4 are specific enough to open one task each and brief a delegate cold.

## Non-goals

No code. No ADR (that is step 0). The design and the page kit change only where the plan
must point at them. The owner's open decisions are recorded as recommendations, not made.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner chose "revise the plan first, then step 0 with two lanes". I read "revise" as: fold the manager's six findings into the plan, not redesign it. The owner declined the font, old-edition and text-size questions; the plan records the most reversible option for each as a recommendation.
- **Questions asked:** How to proceed (revise, then step 0 plus two lanes). Fonts, old editions, text size: declined, so recorded as open with recommendations.
- **Beyond the ask:** Make each step briefable cold: name its inputs, outputs, exit test and the module boundary, so delegates need no second message.
- **Raw material:** The three curated-edition docs, `flow.js`, `build-seams-dk0363.md`, the mockup font links, `frontend/node_modules/@fontsource/newsreader`.
- **Method and tools:** Direct edit by the manager, who holds the context; a cold read of the result by one DeepSeek scout for unanswered questions.
- **Independent proof:** A cold-read scout lists what a step-0 builder could not decide from the plan; the owner's review.
- **Rewritten ask:** Revise the implementation plan so that it closes the six gaps and lets step 0, step 1 and step 3 be briefed cold.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The step-0 and step-3 delegates, and the owner's review.
- **Plausible failure:** A plan that reads complete to its writer and leaves a delegate guessing.
- **Falsifier:** A cold-read scout's list of undecidable questions; zero blocking ones is the pass.

## Plan
1. Fold the six findings into the plan: §2.4 procedure vs data and N columns; §2.6 fonts; §2.7 frames; §2.8 package and import contracts; §2.9 accessible page plan; steps 0, 1, 2, 3 and §8, §9.
2. Cold read by a DeepSeek scout (warm for step 0 afterwards); corpus scout for lane B in parallel (warm for step 3).
3. Fold the cold read's blocking questions into the plan; then open step-0 and step-3 tasks.

## Progress
- 2026-11-15: Owner chose "revise the plan, then step 0 with two lanes"; declined the fonts, old-edition and text-size questions, so the plan records recommendations. Plan revised by the manager. Verified: the mockups load variable Fraunces and Newsreader (opsz axis) from the Google CDN (`edition.html:9`); `@fontsource/newsreader` 5.3.0 OFL-1.1 is installed with static cuts; Fraunces is not installed. Launched cold-read scout and corpus scout (DeepSeek, read-only).
- 2026-11-15: Both scouts failed at start: DeepSeek 402 Insufficient Balance. Manager checked the claims itself: `flow.js:16-18` hard-codes W 646, COL 306, GUT 34 and places columns at `ci * (COL + GUT)` (`:628`), so the port must parameterise columns (confirmed). `@fontsource/fraunces` 5.3.0 OFL-1.1 exists; its source is the variable `Fraunces[SOFT,WONK,opsz,wght]`, so the optical size of its static cuts is not stated and must be read from the file at step 1. `gen_font_metrics.py` reads `hmtx` advances from a static `-latin-<weight>-<style>.woff` with a fixed `FACES` list (`:132-140`): a static cut works by adding rows; a variable file would give only the default instance. Independent cold read: not done.
- 2026-11-15: Owner topped up; scouts relaunched. Cold read (`harness-local/agent-workflow/evidence/dk0366/cold-read.md`): 14 blocking, 8 minor, contract sketches, 7 contradictions. Manager accepted 12 blocking answers into plan §2.10; rejected a separate typeset artifact (breaks live in the page plan, already per frame) and kept kerning as a step-1 measurement (stored breaks fix the line count; kerning moves only a line's width). Fixed page kit §3 hyphenation (stale: off everywhere).
- 2026-11-15: Corpus scout (`evidence/dk0366/corpus-scout.md`). Manager re-ran: 20,661 item versions, 0 carry `length_hint`, 1 carries `payload.video.duration_s` (measured). Findings: only YouTube states picture px; no word counts; episode/total only in AniList prose; `facets.py:162` reads a `channel` that no YouTube payload has; the freeze/export tooling was deleted in b0153ac1. Candidate days named by edition id. Open: which profile is the owner's (the dev DB has 100 users).
- 2026-11-15: Owner answered 13 questions (plan §8.0). Owner: create a new dev account with real sources for the corpus. Manager checks: all 410 `profile_sources` rows are priority 3, unmuted (measured), so favourites start clean and sit on creators/series; YouTube has a keyless length pass (`plugins/youtube/youtube/__init__.py:642`, `duration_limit`, default 0 = off). Plan: step 0 exit now needs real days poured through `flow.js`; one-column phone proof at step 2; steps 7 and 8 merged (phone is the second style); contact-sheet conditions in §6.

## Recall
### 2026-11-15T16:15:38+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/curated-edition-implementation-plan.md`, `docs/curated-edition-page-kit.md` §3; evidence in `harness-local/agent-workflow/evidence/dk0366/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The plan states the six gaps, the cold read's contract rules and the owner's answers. | `docs/curated-edition-implementation-plan.md` §2.4-§2.10, §5 steps 0-3 and 7-8, §6, §8.0 | written | The owner has not reviewed the revised text as a whole. |
| A cold reader could brief step 0 from it. | `harness-local/agent-workflow/evidence/dk0366/cold-read.md`; DK0367 parts A and B delivered from the plan | 14 blocking questions answered in §2.10; parts A and B needed no re-brief on scope | The 'five columns' in step 0 was wrong (the front has six); found by the delegate. |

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
None.

## Terminal Status
- **Current state:** Docs revised; ready for review.
- **Next action:** Owner reviews the plan with ADR-0088.
- **PR:**
- **Merge commit:**

## Verification
- Docs-only. `make verify-docs` (2026-11-15): exit 2 on `harness check --fail-on-seam`, 12 errors, all in older tasks of the expired direction (DK0225, DK0295-DK0346) whose Definitions predate the rule; no DK0366-DK0369 file listed. Gated with `--skip-verify` for that reason. `make verify-fast` on the same tree: exit 0.

``` bash
make verify-fast
```
