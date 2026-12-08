---
id: TASK-DK0360
title: "Experiment with plan native paper sheet"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Design and test a reversible development-only experiment that makes the existing reader's page sheet more flexible for generated full-article plans. Preserve its shell, navigation, newspaper/magazine modes, and legacy-edition appearance.

## Non-goals

Do not change the production or archive reader, API, persistence, ranking, article-shortening policy, print policy, or shared unowned artifacts. Do not present a hand-made mockup as engine output.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Use real existing plans as experimental input; Broadside informs hierarchy but is not a rigid template. Extend the existing reader where cohesive instead of defaulting to a second sheet. Archive behavior remains untouched.
- **Questions asked:** The owner initially chose a separate sheet, then clarified the existing reader navigation and modes are good and chose to make the existing reader flexible instead. Preserve legacy behavior. Use full articles and procedural output, not a hand-composed mockup.
- **Beyond the ask:** A sheet must make the plan's decisions legible, expose unplanned air honestly, and let the owner judge where the planner itself falls short.
- **Raw material:** North star, owner feedback, plan-in-reader route, `editionFromPlan`, current reader output, existing plans and controls.
- **Method and tools:** The manager explores the existing reader and composes a specific design and ownership brief before dispatching implementation. Identify a narrow capability boundary and preserve navigation, modes, legacy defaults, and existing leaf renderers. Apply Svelte and evidence skills and browser-check desktop and phone. Stop at reserved production seams pending accepted ADR and owner review.
- **Independent proof:** Test real plan-derived content and a changed plan, an intact legacy route, and visible desktop/phone output. Identify partial or unsupported content instead of silently omitting it.
- **Rewritten ask:** Provide a reviewable, reversible generated-paper experiment that removes legacy chrome constraints without claiming a finished composer or production integration.

## Budget
- The manager sets proportionate, task-specific budgets and stops or re-scopes work when the evidence, cost, or time warrants it. There is no fixed tool-call or duration cap for this task.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner views actual plan content in a distinct sheet at desktop and phone widths.
- **Plausible failure:** New styling hides content, invents a pleasing layout, silently ignores plan decisions, truncates text, or leaks changes into the legacy reader.
- **Falsifier:** Change the input plan or remove a block; the output or coverage check must reflect the change. A continued story and an intentionally short page must remain valid. Capture real DOM and legacy control.

## Plan
1. Manager explores the existing reader sheet, plan types, capabilities, constraints, and archive controls; delegates may do bounded read-only evidence work.
2. Manager designs and aligns on the minimal flexible contract and a reversible first experiment; give the implementer exact ownership and falsifiers.
3. Only after design alignment, implement and review real output and controls. Ask before any production wire, archive or reserved seam change.

## Progress
- Owner approved the proposed design and a single composed paper per chosen page format. Phones should default to a simple reading view with access to paper view; this edition-wide mapping is not yet designed or implemented. No separate phone compositor is in scope.
- Box and headline scouts reported read-only. `sheetGridStyle` derives symmetric per-page margins with a 24px floor; existing headline fields and estimated rows do not prove actual fit or a collision. A follow-up scout found that the floor changes a phone-format dev-plan width from 358px to 342px, but not in the sampled A4 plans; no browser probe was run. A separate scout is seeking actual A4 paper evidence. Do not require drawn rows to equal reserved rows: unused space is valid.
- Phone-flow scouts report existing single mode stacks pages and the article view renders one item. Do not equate that with the approved edition-wide reflowed reading view. Dirk `011f7dac` reproduced repeated article bodies in SSR, synthetic accessibility tree and print emulation for a pinned fixture; hydrated production print remains unproved. Fixing this production-facing fallback is separate from the dev experiment; no merge key, ordering policy, or full-body treatment of briefs is approved.
- A4 browser scout `933df783` bound a long-read plan (SHA-256 prefix `2aa0f6f8`) to a dev route on a dirty tree and reports A1 and A13 body bottoms below sheet height. Its conclusion that overflow is expected continuation is unsupported. Dirk scout `b07b3bde` independently reports A1 text clipped by the sheet and A13 figure/image box clipped; the A13 image was not loaded. A2 begins a different block. The control detects injected overflow and resets. Manager inspected the browser measurement scripts and DOM output but has not rerun the probe. Do not claim production/archive impact. Failure capture `4aa9fcd9-feff-4018-9347-c2fc8032135f`.
- Planner scout `427ec3d7` reports the plan adapter estimates image rows from a width-based 4:5 cut; manager verified this at `fromPlan.ts:linesOf`. Its conclusion that the reader clipping is disproved relies on slice-surface DOM, not the same reader surface, and is rejected. Dirk's browser control reports the A1 plate draws 484.5px while the adapter charges 135px; shrinking the plate in DOM removed clipping. Full plan-side cause remains unproved.
- Owner permits resizing images within bounded percentages (bounds not yet chosen). If opening and image cannot coexist under an acceptable treatment, put the story first and the image later. Do not invent a threshold, silently discard text or image, or treat a larger row alone as a fix.
- Dirk `0731afce` traced the stored plan: the planner charges the plate's declared height, unlike the frontend width-based estimate. A fresh in-memory measured planner run using current DOM defers the image to page 2; manager reran `/tmp/dt_probe8.py` and confirmed page 1 blocks `[0,7,8]`, page 2 `[8,6,9,10,11]`, and different plan hash `25ed6e73…`. This is not proof the new plan fits in the real reader.
- Dirk `d7b6ca26` updated `fromPlan.ts` to reserve declared lifted-plate height separately from column-flow estimates, reusing `plateAndCuts`; added `A4PlateClipping.test.ts`. Manager independently ran the new tests plus `fromPlan.test.ts` and `explicitMastheadRows.test.ts`: 15 passed.
- Dirk `46796e44` fixed the masthead-test helper signature. Manager reran `cd frontend && npm run check` (0 errors, 0 warnings) and the focused test (4 passed).
- Browser scout `7036ebb7` reports a post-change reader probe: old plan `2aa0f6f8` still clips A1 text; fresh plan `25ed6e73` fits A1 and moves the image to A2, while a later figure overflows in both plans and fresh p6 has a marginal text crossing. Deep-page painted pixels were not verified. Evidence and exact limits: `harness-local/agent-workflow/evidence/dk0360-reader-fit/README.md`. Manager checked probe syntax and code hash, but did not independently rerun the browser. The manager removed text excerpts from probe output to protect private material; the saved probe alone no longer repeats the original manual continuity comparison.
- The owner first approved a separate sheet treatment, then explicitly changed direction: make the existing reader flexible so future composers are not constrained. Existing navbar, newspaper/magazine modes, navigation, and legacy-edition behavior must remain.
- The owner corrected the delegation boundary: the manager must explore and design first. The implementer should receive an approved, specific implementation brief rather than make the architecture. The initial implementer stopped and reported no edits.
- Four local read-only boundary scouts reported. Manager inspected `page.ts`, `fromPlan.ts`, `adapt.ts` and `PlacedSheet.svelte`, and ran the Svelte documentation listing CLI. Wrote `harness-local/agent-workflow/flexible-reader-boundary-draft.md`; it is not evidence of production behavior. The manager identified `mastheadRows || contract.mastheadRows` as a zero-value case requiring a focused control.
- The owner approved proceeding with a narrow experiment around explicit per-page boxes, masthead space and headline constraints inside the existing reader while preserving legacy defaults. Exact production wire/archive semantics and wider capabilities remain unapproved.
- A local implementer changed `page.ts` to preserve explicit zero masthead with nullish fallback and added `explicitMastheadRows.test.ts`. It reported red before the change; manager independently ran from `frontend/`: focused `explicitMastheadRows.test.ts` plus `page.test.ts`, 45 passed; `storedEdition.render.test.ts` plus `reader.render.test.ts`, 25 passed. `git diff --check` for `page.ts` passed. Capture `cdf899cc-c17d-4b69-ac8c-2c2732c77273`. No browser or full gate is claimed for this change. The delegate reported broader tests failing in its tooling context; manager's two targeted reader rendering files passed with frontend-local Vitest, but other failures remain unverified.

## Recall
### 2026-11-12T22:29:24+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-12T23:04:12+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-12T23:04:12+00:00 rendering: INBOX, INBOX, INBOX, INBOX, INBOX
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
- `npx vitest run src/lib/layout/planInReader.test.ts` fails 1/9: local long-read A4 front has two columns, but the test expects one. The implementer reported the same failure before its change; verify fixture provenance and intended invariant before changing it.
- `make verify-fast` previously stopped at 10 E501 errors in HEAD's `backend/tests/_goldens.py`. No final full gate or independent manager rerun of the browser probe has passed. Failure capture `24def343-7ec6-48cc-b454-564f830ae7de`.

## Terminal Status
- **Current state:** In progress. Focused checks pass; browser scout reports fresh A1 fits, but old A1 text and a later figure still overflow. Manager has not rerun the browser evidence. The flexible reader is not finished.
- **Next action:** Investigate later-figure overflow and the plan fixture assertion, and coordinate the baseline Ruff failure. Preserve plan hashes and keep evidence tied to the actual reader.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
