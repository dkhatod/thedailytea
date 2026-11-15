---
id: TASK-DK0355
title: "Assess composition reader baseline and delivery order"
owner: "Dhruv Khatod"
branch: ""
base: "859f93ca0a736968df06ac1b8e80d3954feda64a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Assess the current composition-to-reader path against the owner-aligned north star. Present a revision-bound evidence map, open blockers, and a recommended first vertical slice without changing product behavior.

## Non-goals

Do not implement reader, composer, setting, or production behavior changes. Do not overwrite other agents' work or claim a live browser observation is revision-pinned unless it is.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Assess the whole product path before changing chrome. ADR-0072 accepts a new path alongside the legacy composer; preserve archived editions and verify the current implementation. Composer-led pages retain coherent identity and reader controls. Treat handoff status as historical until checked.
- **Questions asked:** The owner chose lead-and-align management, a whole-paper assessment, and composer-led pages. The owner approved the ADR-0072-aligned game plan and mixed-day vertical slice. DeepSeek balance is ready if genuinely needed. The owner requires evidence discipline for every agent and cautions against rushed implementation.
- **Beyond the ask:** Separate visual ambition, renderer constraints, mechanical trust, and production readiness. Identify ownership and revision drift before delegating edits.
- **Raw material:** North star, editorial direction, reader and adapter source, production compose path, current tree, representative plans and rendered reader pages.
- **Method and tools:** Read source and applicable instructions; delegate bounded read-only investigation; inspect a live reader when available; compare stated geometry and visible output; record revision, dirty state, and limits.
- **Independent proof:** A second reviewer can trace each claim to a file, command, plan, or browser observation and reproduce each proposed falsifier. No browser observation proves a frozen revision unless the binding is established.
- **Rewritten ask:** Assess the actual composition-to-reader path and recommend the evidence-backed order and first vertical slice for a curated, visually ambitious paper, without presuming that removing chrome is the first fix.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner and implementation agents need a credible, ordered assessment of the actual reader and its production path.
- **Plausible failure:** A development screenshot or passing planner test may hide renderer overrides, dirty artifacts, stale records, or broken production persistence.
- **Falsifier:** Trace a representative plan through the adapter and reader and compare each claim with the actual surface; separately inspect the production save/reopen path. Report unbound browser or stale evidence as incomplete, not passing.

## Plan
1. Record the scope, owner decisions, and recall.
2. Independently trace the renderer boundary and inspect available representative evidence, preserving the shared tree.
3. Report pinned facts, limitations, blockers, and a recommended ordered first slice with falsifiers.

## Progress
- The owner clarified they disliked the appearance of their previous intent-composer revamp and pointed to the slice surface. Manager inspected saved `harness-local/slice/shots/s1k-long-read-1440-p1.png` and `p6.png`: these prototype sheets suggest a single article flowing through repeated pages rather than an edition-wide experience. This is a creative observation of two historical captures, not a production-reader or current-output verdict. The p1 sidecar records plan sha `e20cd07a...`, while the currently stored plan hashes `2aa0f6f8...`; the capture is not bound to current plan bytes. A local scout identified the slice surface as intermediate, not the production reader. Four replacement local scouts are running after reload.
- Owner approved the north-star and ADR-0072-aligned game plan. Dispatched five bounded, read-only local scouts on architecture, product path, creative evidence, backlog and ownership, and workbench reuse; the fifth queued under the launcher limit. Reports and manager reconciliation are pending; no new implementation or gate is claimed.
- 2026-11-11: The owner approved a whole-paper assessment and composer-led direction. Delegation is read-only until an implementation decision is aligned.
- 2026-11-11: DeepSeek-profile source review reported that the production intent adapter starts each page at row zero, charges body-derived rows, and uses the edition-wide grid. Independent source inspection confirmed those statements in `backend/app/services/plan_rows.py` and confirmed `frontend/src/lib/layout/adapt.ts` does not copy per-page geometry. This is source evidence, not a persisted-edition browser test. The delegate did not read the required Svelte analysis skills; this process gap must be corrected before further Svelte analysis.
- 2026-11-11: Two later DeepSeek calls failed with provider 402 insufficient balance before reporting. Capture `b8183b0a-b2a1-40a7-b4ae-aac49be3c77b` records the failure. After the owner restored balance, both assignments were resumed; no results from the failed attempts exist.
- 2026-11-11: After the first reload, both delegates again received 402 insufficient-balance errors. A later minimal availability check succeeded, so both read-only assignments were resumed. Their reports remain pending.
- 2026-11-11: The owner clarified that multiple writers may work in parallel. Coordinate ownership, do not fix foreign red tests, and use `harness-local/questions.md` and `harness-local/answers.md` for blocked decisions.
- 2026-11-11: Both delegates returned source-only reports after a successful availability check. Answered their questions without approving new contracts or red tests. Wrote `harness-local/agent-workflow/composer-led-reader-execution-plan.md`; the production reopen probe and full baseline remain unexecuted.
- 2026-11-11: Started the baseline inventory in `harness-local/agent-workflow/composer-led-baseline-2026-11-11.md`. Recorded HEAD, dirty-tree caveat, current plan hashes, an explicitly unbound live DOM observation, and initial source ownership. Hashes were not bound to the running server or browser; a reproducible visual capture and production reopen remain open.
- 2026-11-11: A delegate ran an isolated same-edition backend save/API-function/frontend-model probe in a rolled-back test DB. The reported model mismatches include planned 104px front head versus 26px and nine reserved masthead rows versus zero; valid and mutant controls were reported. The manager inspected the probe source but did not independently rerun it. The probe did not exercise HTTP or a browser reopen; its plan-grid assumptions still need review. Output is under `/tmp/tdt-prod-probe-20261111-190719-18630/`.
- 2026-11-11: All four delegated tracks reported. Wrote `harness-local/agent-workflow/composer-led-build-plan-review.md` for owner review. The browser evidence agent's control remains red and is held outside collection with its assertions intact; its test-only fake-API hunk remains in the working tree.
- 2026-11-11: The owner approved the integrated recommendations, including the mixed-day slice, intent/legacy comparison and recognizable identity, and invited evidence-backed debloating and modularity. Start parallel bounded studies and engineering; align on the specific visual and archive/wire contract before implementing consequential behavior.
- 2026-11-12: Resumed four bounded tracks: a shared-page attribution and pagination falsifier, a hand-laid visual iteration, a production contract and archive analysis, and independent browser evidence. Each has separate write ownership. The capability check on a freshly discovered agent profile called `fffind`, `ctx_execute`, and `codemode`; the normal profile may remain cached until session reload. The seven unused Python page-bound constants remain untouched pending the checks in answer Qr3.
- 2026-11-12: The owner requested active manager coordination, current-only todos and a complete backlog/handoff update while DeepSeek balance is reloaded. The production contract continuation failed with 402 before producing its new report (capture `bc011f28-6393-465e-8b51-15e294a940ee`). Observed HEAD advanced to `b9868883`; prior adapter findings need revalidation. See the current section in `harness-local/agent-workflow/backlog.md` and manager handoff; no final gate or independent fresh browser pass is claimed.

## Recall
### 2026-11-11T23:38:06+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
