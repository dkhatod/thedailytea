---
id: TASK-DK0440
title: "Preserve ambiguous video story pictures"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-20"
updated: "2026-11-20"
---

## Goal

Preserve video-host stills when host and path alone do not establish source furniture. Prove the facts consumer retains a valid story still while known author furniture remains classified.

## Non-goals

Do not rebaseline layout tests, change schema versions, delete legacy data, or treat all publisher branding as decorative.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Read the r10 handoff, ADR-0088 amendment 07, backend instructions, ambition, ponytail, evidence discipline, and the current classifier. Interpret the owner's preservation rule as requiring positive semantic evidence before a destructive refusal.
- **Questions asked:** The owner already chose to preserve ambiguous editorial material. No new product decision is needed to apply that rule.
- **Beyond the ask:** Protect story imagery from false refusals without weakening legitimate author and avatar filtering or hiding the effect of crown layout.
- **Raw material:** Review actual source-linked images and story identities, source facts, classifier callers, focused tests, and the existing contract.
- **Method and tools:** Reproduce consumer-level failure with synthetic inputs, make the smallest classifier correction, then rerun focused and real-corpus composition probes.
- **Independent proof:** Consumer-level regression tests plus the independently inspected sample must distinguish preservation from refusal. Layout and final browser quality remain separate evidence.
- **Rewritten ask:** Keep a story's video still unless independent evidence proves it is source furniture, and retain the existing targeted furniture protections.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Facts consumers receive the original editorial still and its video metadata.
- **Plausible failure:** A helper returns false but the facts producer removes or replaces the still elsewhere.
- **Falsifier:** A producer-level test must preserve a video still and omit the source-chrome edit; existing author and avatar refusal tests must still pass.

## Plan
1. Record the independent sample and reproduce the refusal in a producer test.
2. Remove the unsupported destructive inference and preserve known furniture tests.
3. Run focused tests and compare real-corpus outcomes without blindly rebaselining.

## Progress
- 2026-11-20: Independent visual review found subject imagery or graphics in all 12 selected video-host stills; host and URL path do not prove decoration. The portrait alt independently matches its creator.
- Added a producer-level preservation test and confirmed it failed before the fix. Removed the host/path-only refusal. Updated dependent expectations without weakening the promo, links, or body-only avatar assertions. The 115 focused facts tests and both previously failing live cast/crown tests pass. This does not establish crown content continuity or rendered quality.

## Recall
### 2026-11-20T03:03:41+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Independent private evidence: `harness-local/agent-workflow/evidence/dk0439-review/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The selected video-host stills show story subjects or topic graphics. | Independent image contact and story-identity ledger in `harness-local/agent-workflow/evidence/dk0439-review/` | Agent inspected 12 selected video stills and matched each video ID to its source item. | This sample does not establish that all video-host stills are editorial or that crown layouts preserve all content. |
| Video stills survive the facts producer as lead and distinct body pictures; targeted furniture and text handling still work. | `uv run pytest backend/tests/test_curated_facts.py backend/tests/test_curated_facts_source_chrome.py backend/tests/test_curated_facts_generic.py -q -p no:randomly` | 116 passed in 0.18s. The lead regression failed before the fix; the body regression failed with an in-process recreation of the previous host/path rule. | The real reader and all publishers are not covered. |
| The available real-corpus facts still satisfy the suite's extraction and image invariants. | `uv run pytest backend/tests/test_curated_facts_corpus.py -q -p no:randomly` | 24 passed in 9.65s. | These checks do not prove all retained images are editorially appropriate or rendered successfully. |
| With current still preservation, crown-off and crown-on produced identical full plans for the refetched live day. | `uv run python harness-local/agent-workflow/evidence/dk0439-review/crown-bound.py`; private `bound-current/manifest.private.json` | Both outputs have 13 pages and SHA-256 `de16aecb64c0c6ce6a190284c46491f1ee7f4cb9cf37b755e71f0a9f4e5e236b`; exact facts, editorial plan, style and curated source hashes are retained. | One sample, not visual quality or other days. Independent review is pending. |
| The two prior live cast/crown assertions pass with stills preserved. | `uv run pytest backend/tests/test_curated_cast.py::test_the_crown_ends_the_live_days_cast_of_equals backend/tests/test_curated_cast.py::test_the_live_day_answers_every_judged_cast_it_can -q -p no:randomly` | 2 passed in 78.48s. | Passing cast assertions does not establish preservation of article text or pictures across crown variants. |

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
- Independent crown content continuity and final-tree gates remain open.

## Terminal Status
- **Current state:** Conservative producer fix and focused checks complete; task remains in progress pending final evidence and gate.
- **Next action:** Compare real-corpus facts and layout, integrate independent review, and verify the final revision.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
