---
id: TASK-DK0426
title: "Run the round 10 review shoot"
owner: "Dhruv Khatod"
branch: ""
base: "a847280231183e3cb40bb2bee9c903ce8987deb6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal

Give the owner a current, reviewable set of r10 shots: four frozen days, both Looks and both frames, composed from the working tree rather than stale bundles. Done means the shots exist, their provenance is stated, and the report names what the eye can and cannot see in them.

## Non-goals

Do not add filler or weaken the bar to hide defects. Do not claim that a screenshot alone proves editorial quality. Leave the work uncommitted.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Round 10 shots" is the four-day, both-Looks, both-frames shoot queued in the manager handoff §10; the four days are live, fullstory, heavy and watching, with quiet and nopictures as refusal controls.
- **Questions asked:** the owner ruled: fix all r10 eye findings and judge with tests + bar + re-shoot; the owner later authorized committing once the work is ready. The owner approved one bounded contested-spread attempt and the integration and polish plan. Preserve ambiguous editorial content even if some chrome remains. Remove false lead-refusal attribution and defer a lead-specific contract change. Keep the specific source_chrome edit kind; use shared v2 for new artifacts and require v2 inputs for new compositions, while retaining immutable v1 reads. Continue an oversized headline onto another page without losing words or lowering the type floor. After an oversized headline, keep a keyed three-picture exhibit intact on a fresh page when it fits. Refuse with a clear structured failure when the plate and key cannot fit on a fresh page; use the existing curated-failed reason with error code exhibit_plate_too_tall, a dedicated flow-error subtype, and an additive structured review-bundle cause while preserving its prose refusal. Include the magazine-style preview editions and matching refetched full editions in the final visual shoot. Fix production phone-frame selection before the shoot. Keep the current frame if a resize cannot map the reader's place; offer an explicit switch from the beginning. Fall back to A4 when a phone plan is missing and use A4 for print. Plan removal of v1 curated support and the old engine, including affected data, and obtain owner approval before deleting either; existing v1 compatibility remains in force until a replacement decision.
- **Beyond the ask:** bind every shot to its revision and bundle, report image failures, and turn eye findings into plan-number falsifiers for fix lanes.
- **Raw material:** the working tree, the frozen corpus days, the review station's bundles, the shots and the r10 bar rig.
- **Method and tools:** regenerate bundles for both Looks, shoot every page with Playwright, inspect contacts and plans, run the bar, and delegate narrow fixes with TDD.
- **Independent proof:** the bar's numbers on the final tree and a fresh shoot of the affected pages; the owner's eye rules the result.
- **Rewritten ask:** Shoot the current r10 paper from fresh bundles in both Looks and frames, publish provenance, then fix every eye finding with red tests and prove the result with the bar and a re-shoot, leaving the code uncommitted.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner reviews the current r10 paper visually and can tell whether the staged grammar landed.
- **Plausible failure:** Stale bundles or a Look switch that does not reach the page would make old work look like progress; a failed remote image would be read as a hole.
- **Falsifier:** Bundle and source mtimes, the palette stock per Look, image-failure logs and plan-box overflow checks (six phone pages failed the last one).

## Plan
1. Regenerate bundles and shoot six days, both Looks, both frames; publish contact sheets and provenance.
2. Delegate the verified eye findings to narrow subagent lanes with TDD and abstract thinking.
3. Validate the interrupted phone-lead fix and integrate the lane results.
4. Try one bounded contested-spread fix. Keep chrome refusals and reject filler or regressions. Extract mockup fixture loading into `curated/dev/fixture_inputs.py`, because the review station exceeds its 700-line budget and fixture loading is a separate responsibility. Extract shared v2 input validation into `curated/flow/versions.py`; both full and lead-only composition must reject v1. Preserve the committed v1 lead fixture as a separate historical test fixture before regenerating the current lead fixture from v2 inputs. Move the curated exhibit worker-failure test to `backend/tests/test_curated_worker_failure.py` so worker observability stays within its recorded budget. Extract the remaining oversized reader responsibilities into narrow modules before the final size gate.
5. Audit reason transparency and remaining reader-visible gaps. Re-shoot both Looks and frames, including paired preview and full refetched live and fullstory editions. Explicit Weekend full plans are registered beside preview from the same refetched corpus; the existing default is `articles=auto`. A focused registration test passes and a real-corpus probe found both modes for both days; rendered bundle and reader verification remain. Make owner-facing contact sheets lossless PNGs from the original shots. Run the final gates and report the limits.

## Progress
- 2026-11-21 (r11 manager): r10 checkpoint committed as 1d5defaa (113 paths; plan in harness-local/agent-workflow/evidence/r11-r10land/commit-plan.md). Changed expectations attributed by one-cause interventions (folio size, source-chrome facts, exhibit register). test_curated_video_credit now tests its stated rule (no length where the still prints); the quiet type-only cover keeps its length. Gate: make verify-fast in an isolated UTF8 cluster: 3029 passed, 9 skipped, 11 xfailed; svelte-check 0. Still open in this round: the r10-final shoot, the phone edge-case browser pass, the performance baseline, make verify-full.
- 2026-11-19: 282 shots captured from fresh bundles; bar measured (rhythm only FAIL); three fix/audit lanes opened on the owner's ruling.
- 2026-11-20: Prepared a new final shoot without overwriting the original. The screenshot runner now fingerprints failed image URLs rather than logging private URLs or query tokens. `node --check` and a synthetic fingerprint shape, determinism and separation check passed; no browser request-failure scenario was run for this change.
- 2026-11-20: Captured a new **candidate**, not a passing final: both Looks, both frames, six desk days, refetched live/fullstory auto plus preview/full comparisons. The isolated server used a copied frontend and private dependency copy, separate ports and per-Look generated bundles; 704/704 pages captured, zero image-request failures, zero gallery manifest warnings. Generated lossless PNG contact sheets, a clickable comparison, and opened both for the owner. The native quality bar fails contested spreads and rhythm; final visual review and full verification remain open.

## Recall
### 2026-11-19T07:23:32+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- harness-local/review/shots/r10/index.html (282 shots, 4 contact sheets, bar.txt, provenance.json)
- harness-local/review/shots/r10-candidate-jevcoh/index.html (704 candidate shots, 4 lossless contact sheets, bar.txt, provenance.json)
- harness-local/review/shots/r10-candidate-jevcoh/preview-full.html (refetched live/fullstory, both Looks and frames; editorial selections may differ)
- harness-local/agent-workflow/handoffs/2026-11-19-r10-shoot-and-fix.md
- harness-local/agent-workflow/handoffs/2026-11-19-r10-compaction-phone.md (current resume handoff)
- harness-local/review/shots/r10-draft-resume/index.html (House-only draft; heavy and live, both frames)
- docs/adr/0088-amendment-07-source-chrome-version.md and docs/adr/0088-amendment-08-exhibit-refusal.md (accepted by owner; implementation details require review)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The shots come from the current tree, both Looks | `harness-local/review/shots/r10/provenance.json` -> git_head / bundle_source | a8472802 + 74 modified files; House restored after Daylight | Does not prove the checkpoint commit changed nothing |
| Every page in the six days was shot | `{paper,daylight}-manifest.json` -> shot/pages | 141 shots per Look, 0 missed, 0 image failures | Does not prove the pictures are readable or correct |
| The r10 bar's honest state is measured | `harness-local/review/shots/r10/bar.txt` -> bar rows | completeness 28/28, holes 0, contested 17, rhythm FAIL (live 0.17/0.18) | A bar pass would still not prove reader comprehension |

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
- Final integrated tests, bar and re-shoot are pending. The non-fitting plate now reports the owner-required structured cause; a targeted isolated Postgres test proves the compose path writes no edition, but real worker/job persistence remains unproved. The draft bar fails contested (26) and rhythm. Source-chrome disclosure lacks lead-specific provenance. The owner approved ADR-0088 amendments 07 and 08; v1/v2 reader and cutover evidence still has limits. The production reader currently requests A4 on phones; the owner chose to fix phone selection before the shoot. The owner also requested a removal plan for v1 curated support and the old engine, but has not approved deletion. `make verify-docs` stops on unrelated TASK-DK0414 Definition placeholders.

## Terminal Status
- **Current state:** The pre-fix shoot is complete. An isolated House-only draft captures heavy and live in both frames: 83/83 pages and zero image-request failures. Fixes and the continuation draft are uncommitted; the final shoot has not run. Targeted continuation/opener/exhibit/spine tests: 37 passed; pour/desk/block tests: 53 passed. The fast gate stopped with corpus variety and front-matter snapshot failures after 2488 passes; cover fill now uses the printable box. The draft is not ready for review.
- **Next action:** Design and obtain review for the versioned facts contract and structured non-fitting-plate failure. Verify stored version-1 editions remain readable. Investigate the corpus and front-matter failures without blindly updating hashes. Re-run final tests, bar and bounds checks, then shoot both Looks and frames into the separate r10-final directory with provenance.
- **PR:** none; the owner authorized a commit when the work is ready.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
