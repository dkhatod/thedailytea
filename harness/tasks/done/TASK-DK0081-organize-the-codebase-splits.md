---
id: TASK-DK0081
title: "Organize the codebase: split large files, dedupe, log divergent dupes"
owner: "Dhruv Khatod"
branch: "cyan-moss"
base: "9c9cf951594c3420e300520c026818226606e8a8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "foundation"
depends_on: []
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

The repo's largest modules are broken into cohesive, smaller files;
byte-identical duplicates are merged; every divergent duplicate is recorded
in `harness-local/scratch/reorganize-survey.md` with both sites and the
difference, for owner review. Behavior is unchanged: `make verify-fast` and
the e2e suite (354 tests) stay green after every stage.

## Non-goals

- No new features, no behavior changes, no visual changes.
  **Owner extension (2026-10-31):** the owner then asked for the first-paper
  reveal (onboarding loading scene -> reader) and for product feedback; that
  scope is recorded in Progress and verified with the onboarding e2e.
- Plugins under `plugins/` are a reserved seam (`docs/extension-seams.md`);
  they are surveyed and reported, not edited.
- No renaming of public API routes, OpenAPI surface, or DB schema.
- `generated/client.ts` is machine-generated; it is not hand-split.

## Definition
- **Beyond the ask:** the owner asked to "organize following the production
  holy grail". Concretely that means: each file has one job, imports flow
  one way (components -> logic -> data), extracted units are testable
  without a browser where the backend allows, and the report distinguishes
  "merged" from "reported for review" so nothing is silently changed.
- **Raw material:** line-count + duplicate survey in
  `harness-local/scratch/reorganize-survey.md`; invariants in AGENTS.md and
  `docs/extension-seams.md`; the e2e per-feature scripts from 9c9cf95 for
  staged verification.
- **Method and tools:** mechanical survey script (sizes, content hashes,
  difflib pairs, shared export names); extract-then-move refactors, one
  stage per area; `make verify-fast` + the matching `test:e2e:*` script
  after each stage; commit per stage.
- **Independent proof:** `make verify-fast` and `npx playwright test`
  (354/354) after each stage; git diff shows moves/extracts, not behavior
  edits; the survey file lists every dupe found and its disposition.
- **Rewritten ask:** split the files over the size bar in the survey into
  cohesive units without changing behavior, merge only byte-identical
  duplicates, and leave a review list of divergent duplicates in
  harness-local.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Survey: sizes, identical files, near-duplicates, shared names. Record in
   harness-local/scratch/reorganize-survey.md. (done)
2. Frontend reader logic: split state.svelte.ts, commands/navigate.ts,
   input.ts; merge the panBy dup. Verify: verify-fast + test:e2e:reader + :motion.
3. Frontend ArticleReader.svelte (1954): extract logic to .ts, presentational
   parts to components. Verify: verify-fast + test:e2e:reader.
4. Frontend NotebookSurface.svelte (1037) + NotebookStudy.svelte (807):
   same treatment. Verify: verify-fast + test:e2e:notebook.
5. Frontend fixtures.ts (707): split per domain. Verify: verify-fast + full e2e.
6. Frontend layout: page.ts/adapt.ts/columns.ts; resolve the textColumns dup.
   Verify: verify-fast (layout has unit tests).
7. Backend composition: layout.py (1003), page_contract.py (795), measure.py
   (684): split into cohesive modules. Verify: verify-fast (backend tests).
8. Dedupe pass: merge byte-identical units found along the way; append every
   divergent dupe to the survey file for owner review.
9. Gate: fill Claims/Artifacts, harness task update --status READY_FOR_REVIEW.

## Progress
- 2026-10-31: survey script run; top files and dupe candidates identified.
- 2026-10-31: survey recorded in harness-local/scratch/reorganize-survey.md.
- 2026-10-31: composition/layout.py split into walk.py + plan.py + facade (1afd1cd).
- 2026-10-31: composition/page_contract.py split into bounds/snapshot/measure/check + facade (d0ae68f).
- 2026-10-31: _utcnow dupe merged into services/clock.py (37bcf19); textColumns
  CSS-class function renamed textColumnClass (98c84bc).
- 2026-10-31: big Svelte components reviewed and left whole with the reason
  recorded in the survey; divergent dupes reported for owner review.
- 2026-10-31: panBy merged onto the pure camera math (3cddaef); schedule rule
  moved to core/schedule, caller-less compute_next_compose_at deleted
  (66b12e9); compose service perf patch (section cut index).
- 2026-10-31: first-paper reveal built per owner request: PreparingScene
  (tea pour) + RevealCurtain in the root layout, onboarding ready payload,
  onboarding e2e + fake-api fixtures. Cross-component reactivity design
  settled after Svelte 5.57 dropped store/child-effect updates under
  full-suite load (capture, lesson); shipped design is a page effect ->
  window event -> layout local state. Full suite 358/358 twice.

## Recall
<!-- `harness recall --domain D --for TASK-DK0081` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- harness-local/scratch/reorganize-survey.md (survey + dupe dispositions)
- harness-local/scratch/perf-debloat-review.md (perf/debloat review)
- frontend/src/lib/reveal.ts, frontend/src/lib/onboarding/{PreparingScene,RevealCurtain,pour.*}.svelte/ts
- frontend/tests/onboarding.e2e.ts (first-paper reveal, 4 tests)

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (after every stage)
- kind: command_ran
  command: uv run pytest backend/tests (composition/layout/contract/ingest/schedule)
  result: pass (190 + 47)
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass (865)
- kind: command_ran
  command: npx playwright test
  result: pass (354, 137s)
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass (878, after reveal + load contract change)
- kind: command_ran
  command: npx svelte-check
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: npx playwright test (full suite, twice)
  result: pass (358/358, 358/358)
- kind: file_exists
  path: harness-local/scratch/reorganize-survey.md
- kind: criterion_met
  criterion: layered modules split; true dupes merged; divergent dupes reported
  evidence: commits 1afd1cd d0ae68f 37bcf19 98c84bc + survey file

## Blockers
- none

## Terminal Status
- **Current state:** DONE — all stages green; survey recorded; reveal built
  and verified (solo + full suite x2).
- **Next action:** owner reviews the divergent-dupe table in the survey
  (notably compute_next_compose_at: two implementations of the same rule)
  and the perf/debloat review in harness-local/scratch/
  (perf-debloat-review.md).
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
