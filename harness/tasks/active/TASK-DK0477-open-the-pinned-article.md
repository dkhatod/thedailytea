---
id: TASK-DK0477
title: "Open the pinned article from a curated edition"
owner: "Dhruv Khatod"
branch: ""
base: "7bef625d1adabeea6b036030551169d6f0cf8bb7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-25"
updated: "2026-11-25"
---

## Goal
Open the full saved article version from a curated excerpt. Return to the originating edition position and control.

## Non-goals
Do not add exact paragraph resume, index targets, a chart form, or an API contract.

## Definition
- **Assumptions and readings:** Fix a verified Reader gap, not the composition layout.
- **Questions asked:** The owner approved the narrow Reader lane and delegated reversible decisions.
- **Beyond the ask:** Prove the edition still opens its pinned version after a newer version exists.
- **Raw material:** Use the landed curated load path, saved-version loader, Reader tests, and real edition identity.
- **Method and tools:** Reproduce first. Test the failing path. Reuse the existing loader if the boundary permits it.
- **Independent proof:** A separate reviewer checks rendered A4 and phone entry, version, return, and failure behavior.
- **Rewritten ask:** Open only the pinned full article and preserve the origin, or stop at the smallest missing contract.

## Budget
One isolated implementation lane. Use bounded checks and no parallel heavy job.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: stop_and_report

## Evidence plan
- **Consumer and outcome:** A reader sees the article saved with this edition and can return to it.
- **Plausible failure:** The Reader opens a blank body, a newer version, or the wrong origin after a late response.
- **Falsifier:** Distinguish two versions in the test; exercise return and an unavailable pinned version.

## Plan
1. Reproduce with existing identity and find the smallest owning seam.
2. Fix on an isolated branch only if the existing contract suffices.
3. Review the diff and actual A4 and phone behavior before any integration.

## Progress
- 2026-11-25: Owner authorized work while away. Shared branch stays unchanged until review.

- 2026-11-25: Isolated revision separates saved-body availability from optional marks. Manager checked the diff and disk floor.
- 2026-11-26: Read-only review verified the five frozen hashes, pinned-only routing, stale response protection and fixture isolation. The exact base already returns focus to the first of two same-item controls on one sheet. This is not a Reader regression. Track exact opener focus separately.
- 2026-11-28: Independent review (`harness-local/agent-workflow/evidence/pinned-reader-review/REVIEW.md`): GO, no blocking defects. Non-blocking N1-N4 are tracked separately.
- 2026-11-28: Integrated the five reviewed Reader paths unchanged onto 8261d4f0 as commit bf2eb6bc on lane/pinned-reader. Scoped check: 0 errors; Vitest: 16 passed; pinned Playwright: 8 passed with one worker and no retries.
- 2026-11-28: One guarded make verify-full stopped in verify-fast on a missing private-corpus fixture (StopIteration in test_a_video_lead_prints_on_the_cover_alone). The same scoped test fails on clean 8261d4f0 and passes with the corpus linked, so the failure is setup, not the Reader diff. A rerun with the corpus linked is in progress.
- 2026-11-28: ReaderGate ran the advisory test-visibility planner on the five-path diff vs 8261d4f0: tier T0, broad fallback with FULL_GATE (make verify-full), plus BINDING_STALE, COLLECTION_MISMATCH and UNKNOWN_SURFACE declines. Shadow-only; no test selected or skipped by it.
- 2026-11-28: Full frontend Vitest passed on bf2eb6bc (154 files, 1536 tests, 4 s). Full Playwright (Chromium, one worker, no retries) was red: 434 passed, 71 failed in 13 specs (797 s). All 71 failures reproduced with an identical title multiset on clean detached 8261d4f0 with the same links (398 s), so none is attributed to the Reader diff.
- 2026-11-28: Per manager scope change, no make verify-full and no backend slow tests were run in this lane; the canonical full gate is deferred to the one merge-time batch over all lanes.
- 2026-11-28: The manager opened lane E2EBaseline to root-cause the 71 pre-existing Playwright failures on 8261d4f0. The merge-batch full gate cannot be green until that lane closes.

## Recall
### 2026-11-25T22:14:40+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-25T22:14:40+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- Preflight and acceptance reports in the local manager inbox.
- `harness-local/agent-workflow/evidence/pinned-reader-exact-verify/red-classification.md`
- `harness-local/agent-workflow/evidence/pinned-reader-local-harness/report.md` and `candidate-run.log`
- `harness-local/agent-workflow/evidence/pinned-reader-type-gate/summary.md` and `check.log`
- In `../thedailytea-wt/reader-final-gate/`: `harness-local/agent-workflow/evidence/pinnedreaderfullgate-final/FINAL-REPORT.md`, `verify-full.log` and `verify-full.cmd`.
- In that same worktree: `harness-local/agent-workflow/evidence/reader-frontend-timing/2026-11-26/`, native JSON, commands, logs and review report.

## Claims
| Claim | Probe | Result | Not proved |
|---|---|---|---|
| The scoped Reader tests distinguish pinned content and optional marks. | `vitest run src/lib/reader/pinnedArticle.test.ts --project server` | Delegate reported 15 passed after red tests. | Browser rendering, full gate, and production integration. |
| Existing Reader unit tests remain green. | `vitest run --dir src/lib/reader --project server` | Delegate reported 154 files, 1,535 tests passed. | Independent A4 and phone interaction. |
| The isolated browser fixture serves a distinct newer version of the same item without affecting the default session. | Manager localhost fake-API HTTP probe on port 49187. | Pinned detail omits body; exact old and latest/new share item identity; default unchanged. | App rendering, Reader state, or browser focus. |
| Legacy omissions are not hydrated and curated loading/unavailable states declare a dialog. | `vitest run src/lib/reader/state.test.ts src/lib/reader/pinnedArticle.test.ts --project server` | ScopeFix reported 3 failing targeted tests before the fix and 36 tests passing across the two files after it. | Browser focus, A4/phone behavior, and full gate. |
| The isolated working diff has no whitespace errors. | `git -C ../thedailytea-wt/pinned-reader diff --check` | Manager verified exit 0. | Typecheck, API behavior, and visual quality. |
| The frozen candidate opens the saved version, handles the unavailable state, and returns focus in the tested first-heading path. | Exact `b1553e68` browser comparator with the same spec and fixture; candidate-local harness | Exact base: eight expected failures; frozen candidate: eight passed in 15.5 s with no retries | Exact opener focus for repeated headings, keyboard-origin browser path, full gate, visual quality, paragraph resume, and landing. |

| The frozen candidate passes the canonical frontend check. | Candidate-local `npm run check` | Zero errors and zero warnings; exit 0, five file hashes unchanged | Full gate and landing. |

| The canonical full gate stops at five reproduced clean-base slow failures. | One guarded `make verify-full` on detached `b1553e68` with the five frozen Reader paths; compare retained `reader-slow-baseproof/results.txt`. | Exit 2. Fast pytest: 3,554 passed; canonical frontend check: 0 errors and 0 warnings. Slow pytest: 5 failed, 39 passed, 574 skipped, 2 xfailed. Three strict XPASS markers, one ComposerBindingError, one assertion of 134 rows touching a rule. All five match the clean-base proof. | Full green, Vitest, full Playwright, database-backed proof, and landing. |

| The separate frontend diagnostic passes Vitest and all pinned browser cases, but full Playwright stays red. | Native JSON and stdout from `reader-frontend-timing/2026-11-26`; compare retained Playwright failure IDs in `slow-baseline-final-verification/verify-full.log`. | Vitest: 1,536 passed. Playwright: 430 passed, 72 unexpected, 1 skipped and 19 did not run. All 8 pinned cases pass. All 72 failure IDs also appear in the retained run without the Reader patch. | Same-environment attribution for every failure, visual quality, complete frontend coverage, and a green gate. |

## Blockers
- `make verify-full` is red on the clean-base composition failures. Keep the fixes separate from Reader. The full run stopped before frontend tests. Back3 and test-oracle candidates remain separate.
- Independent triage identified a stale schema-3 fixture, three stale strict XPASS markers, and a spine predicate that counts cross-item More separator contacts. Reuse the five-file `../thedailytea-wt/slow-baseline-candidate` and its retained targeted controls; do not recreate it. The prior backend and Vitest pass on that separate candidate does not make its full gate green. Its Playwright run was red. The More separator's visual acceptance remains open.

## Terminal Status
- **Current state:** In progress. Full gate ran once and is red. Five frozen hashes and HEAD are unchanged; no landing.
- **Next action:** Review the composition and browser oracle candidates separately. Route the duplicate locator and the review setup timeout as distinct findings. Do not rerun a full gate on unchanged inputs. Keep this task below READY_FOR_REVIEW until the required gate passes.
- **PR:** None.
- **Merge commit:** None.

## Verification
Use targeted evidence first. Run `make verify-full` on the final revision before integration.
