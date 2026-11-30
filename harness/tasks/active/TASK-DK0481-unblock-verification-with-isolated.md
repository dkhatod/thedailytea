---
id: TASK-DK0481
title: "Unblock verification with isolated oracle repairs"
owner: "Dhruv Khatod"
branch: ""
base: "b1553e688ee5b600be2c8c97c54e00f10eaaaf39"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-26"
updated: "2026-11-26"
---

## Goal

Remove demonstrated test-oracle blockers without weakening verification. Isolate the cost and failure phase of the curated-review setup hook before changing its behavior.

## Non-goals

Do not modify the frozen Reader candidate, change production layout, increase timeouts without evidence, or rerun the unchanged full gate. Do not claim all 72 browser failures are fixed by these patches.

## Definition

- **Assumptions and readings:** The gate is red on problems that also occur without Reader. Review the existing repairs first; keep backend, browser locator, and hook diagnosis as separate diffs or reports.
- **Questions asked:** The owner chose to unblock verification through narrow oracle repairs and targeted hook measurement ahead of broader browser or Reader focus work.
- **Beyond the ask:** Repair the signal each consumer relies on. Measure wait and setup outside test case timing so real coverage gaps do not vanish from reports.
- **Raw material:** Use the exact frozen backend candidate at `b1553e68`, retained falsifiers, browser failure output and JSON, and the existing review hook code.
- **Method and tools:** Audit diffs against the source contracts and retained negative controls. Use exact target browser specs, monotonic per-phase hook timings, and native runner reports. Run only needed checks in guarded, separately scoped worktrees.
- **Independent proof:** Retain backend mismatch and injected-fault coverage. For the locator, prove the visible timestamp in its intended region and preserve failure on a real timestamp mismatch. For the hook, identify the measured phase and keep subsequent product assertions intact.
- **Rewritten ask:** Reuse the independent backend oracle repairs where their controls support them. Fix the duplicate timestamp locator without suppressing visible duplicate defects. Measure the 180-second review setup stall before proposing its repair.

## Budget

Isolated worktrees, separate artifacts, guarded runs with a 40 GiB disk floor. No full gate at this stage.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Maintainers can distinguish a real composition failure, a weak oracle and a setup bottleneck.
- **Plausible failure:** A narrower selector hides a product duplicate; a changed predicate hides a same-item contact; skipped hook coverage looks fast.
- **Falsifier:** Inspect exact IDs and assertion scope. Verify matching base failures and valid candidate checks. A hook timeout must show completed phases and the blocked phase, not a zero-duration test misread as speed.

## Plan

1. Review the existing backend test candidate and controls without repeating prior runs.
2. Find reusable browser locator diffs. Use a separate targeted browser candidate only for the demonstrated duplicate selector; stop if the visible output is itself wrong.
3. In a separate worktree, trace and instrument setup for the review hook. Propose the next small fix from phase timing. Keep that change out of the locator patch.
4. Review all evidence before choosing a changed integration candidate and its required gate.

## Progress

- 2026-11-26: Owner selected this scope. Existing backend test candidate is separate from Reader. Native browser reporter recorded a 180-second setup failure with 19 cases not run.

- 2026-11-26: The timestamp locator candidate has one hunk. Retained DOM evidence identifies the second match as an intentionally hidden print copy. The API case passed one targeted run on private ports. Keep this candidate separate.
- 2026-11-26: Independent backend review accepted schema/DB pins, XPASS promotions and spy repairs using retained controls. Hold the More test file until new controls reject a same-item exemption and a blanket More-page skip. The isolated review-hook phase probe is approved; do not increase its timeout.

- 2026-11-26: The separate More candidate adds two negative controls and leaves the existing predicate unchanged. Three focused cases passed. Dropping the same-item check failed its control; a blanket More-page skip failed both new controls. Verified restored file and JUnit artifacts. No corpus rerun and no spacing ruling.

- 2026-11-26: The isolated hook probe hit the 300 s guard in the synchronous bundle builder. It did not enter fixture parsing or readiness. This does not reproduce the full-run 180 s Playwright hook error. The readiness loop checks its deadline between fetches but does not bound a fetch. Treat that as a separate testable defect, not the confirmed cause of the full-run failure.

- 2026-11-26: Owner approved follow-through to green. Start independent, bounded builder profiling and readiness red/green. Require the actual review spec to run with all 16 cases and original assertions before calling the hook green. Do not equate that with the full gate.

- 2026-11-27: Readiness helper proof caught the stalled-response failure on the old loop. Three localhost controls passed on the candidate. Review found the retry sleep uses the budget sampled before the request; recompute after I/O and cover a late non-ready response before integrating. Real review and parity specs are not verified.

- 2026-11-27: The late-503 candidate recomputes time after I/O and rejects readiness outside the budget. The old helper hit a 1,200 ms watchdog; the changed helper ended at about 801 ms for an 800 ms budget. All four localhost controls passed. The updated readiness paths replace the earlier candidate only after real review/parity verification; keep both worktrees frozen.

- 2026-11-27: Builder-only replay independently identified CPU-active Python composition, not uv bootstrap. It spent 242.619 s across frame builds and hit the 300 s guard before publishing output. Its measured overlay differs from the frozen gate; approve one no-overlay canonical replay under the same guard, preserving output only if complete. A slow synchronous builder can contribute to an outer hook timeout when control returns; the original cause remains open.

- 2026-11-27: The matched no-overlay builder also exceeded 300 s. It completed 25 of 26 bundles, with 249.525 s in frame composition and no published output. Start a cold pilot that prepares the same fresh artifacts as a named stage outside Playwright, validates the manifest and changed-input refusal, then runs the actual 16 review cases on the tightened readiness candidate. No browser hook timeout increase or persistent cache.

- 2026-11-27: The cold exact-corpus pilot prepared 27 verified files in 319.07 s. Changed input and corrupt output were rejected. All 16 original review cases passed in 10.92 s wall, no skips and no timeout or assertion change. This is an isolated pilot, not canonical wiring or a full gate.

- 2026-11-27: Owner selected normal Playwright wiring gated by the selected review project. Accept a separate infrastructure row and a 480 s preparation-only budget. First prove real runner selection using a cheap sentinel. Use an asynchronous builder with explicit cancellation, preserve the caller's corpus configuration, and derive the bundle count from the supplied input rather than requiring the private corpus.

- 2026-11-27: Selected setup passed nine native sentinel selections and eleven synthetic controls. Manager review caught a positive-path defect: setup calls the consumer's ready check before publishing and looks for status under bundles instead of the run root. Hold the cold run. Prove a successful fake builder through real setup and consumer workers first, then verify canceled zero-exit cannot publish readiness. Keep the earlier candidate frozen and prefer removing needless setup code.

- 2026-11-27: Real Playwright dependency workers reproduced the ready-status bug with a fake successful builder. The repaired candidate passed a two-row native handoff and rejected interrupted zero-exit, missing output and bad index. Twelve standalone controls passed. Approve one cold canonical review run after the corpus-locality measurements, with candidate-local dependencies and the fake harness excluded.

- 2026-11-27: One fresh run on the normal Playwright config passed preparation and all 16 original review cases. Native JUnit shows 17/17 and the canonical type check was clean. Fixture Vite remained on port 4192 after automatic cleanup; the leaked process was terminated and the port cleared. The same shutdown pattern is present on the base; the failure mechanism is not yet established. Do not call the operational proof green. Isolate process-lifecycle diagnosis from full corpus composition. Evidence: `harness-local/agent-workflow/evidence/canonical-review-cold-proof/`.

- 2026-11-27: Owner approved a focused process-lifecycle proof. Keep the cold candidate frozen. Use a real Playwright worker and Vite with cheap prepared input in an isolated worktree. Verify process exit and exact host/port rebind from outside the worker. Preserve separate verdicts for a natural reproduction and a forced control. Do not repeat cold corpus preparation.

- 2026-11-27: The original worker reproduced the live Vite leak. The hook starts Vite twice on the same strict port, replacing its handle with the failed second child. Teardown reports success while the first child remains alive. External rebind failed until the validated process exited. The native red probe inadvertently ran 328 s of composition because `--grep` did not disable the dependency project. Approved one spec-only repair and a bounded green lifecycle proof with `--project=review --no-deps` and an execution guard against composition. Keep the initial red artifacts immutable. Evidence: `harness-local/agent-workflow/evidence/review-fixture-shutdown-proof/`.

- 2026-11-27: Reviewed the spec-only difference against the frozen canonical proof. The one-start repair passed the selected Playwright case in 7.678 s with the dependency disabled and builder guarded. Both owned Vite processes exited, external rebind passed on both ports, and no private copy remained. The first rebind probe hit address-in-use during socket teardown; the follow-up oracle passed with a live-listener negative control, without rerunning Playwright. The earlier 17/17 and this scoped proof are separate, not a post-fix full-gate result. Repair remains isolated. Evidence: `harness-local/agent-workflow/evidence/review-fixture-shutdown-repair/`.

- 2026-11-27: Owner approved integrated verification in layers. Assemble the exact nine-path review and shutdown overlay plus the separate test-only fixture-reuse file in a fresh worktree. Verify all ten hashes and batch the affected checks without cold composition. In parallel, map remaining clean-base failure clusters from native reports to existing candidates and focused falsifiers. Keep Reader separate. Do not start the required full gate until the combined revision and known blockers have been reviewed.

## Recall
### 2026-11-26T23:35:05+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-26T23:35:05+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-27T04:20:13+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX

## Artifacts

- `harness-local/agent-workflow/test-timing-baseline.md`
- `harness-local/agent-workflow/evidence/slow-baseline-final-verification/gate-summary.txt`

- `harness-local/agent-workflow/evidence/updated-locator-fix/RESULT.md` and `green.json`
- `harness-local/agent-workflow/evidence/curated-review-hook-probe/RESULT.md`, `spans.jsonl`, and `watchdog.log`
- `harness-local/agent-workflow/evidence/review-readiness-fix/RESULT.md` and red/green JUnit reports.
- `harness-local/agent-workflow/evidence/review-readiness-budget/`: late-response `RESULT.md`, native JSON, and JUnit.
- `harness-local/agent-workflow/evidence/review-builder-debug/`: matched canonical terminal and phase/guard evidence; `overlay-replay.md` is the unmatched replay.
- `harness-local/agent-workflow/evidence/review-fresh-prep-pilot/`: result, manifests, independent stage events and native JUnit.
- `harness-local/agent-workflow/evidence/selected-setup-handoff-proof/`: successful fake-builder worker handoff, refusal controls and repair diff.

## Claims

| Claim | Probe | Result | Not proved |
|---|---|---|---|
| Existing gate failures can be investigated without modifying Reader. | Exact failure IDs and frozen candidates recorded in DK0477. | All 72 browser failure IDs appeared without the Reader patch. | Root cause or repair for all browser failures. |

| The API test can verify the visible colophon without matching its hidden print copy. | `harness-local/agent-workflow/evidence/updated-locator-fix/RESULT.md` and `green.json` | Exact retained case failed unscoped. One scoped case passed with the timestamp literal unchanged; only the spec differs. | A full browser run or landing. |

| The More oracle still sees two invalid contacts on a More page. | `harness-local/agent-workflow/evidence/more-predicate-controls/` JUnit baseline and two mutations | Three controls passed; a dropped item check failed one, and a blanket page skip failed two. | A new composed-corpus run, visual spacing, or the final gate. |

| The isolated hook probe stopped in bundle creation before it could measure readiness. | `harness-local/agent-workflow/evidence/curated-review-hook-probe/spans.jsonl` and `RESULT.md` | Guard exit 124 at 300 s. Builder started and did not finish. No Vite process started. Exact spec lists 16 cases. | Cause within the builder, cause of the original 180 s error, and recovery of the skipped cases. |

| The readiness candidate cancels a stalled request and respects the remaining retry budget. | `harness-local/agent-workflow/evidence/review-readiness-fix/` and `review-readiness-budget/`; native red/green reports | Old loop hung until the 1.5 s watchdog; candidate aborted a 300 ms request. The late-503 check failed on the intermediate helper and passed after the budget fix. Four controls passed. | Cause of the original hook error, real Vite startup, review/parity specs, and the full gate. |

| The original review spec passes on freshly prepared, verified exact-corpus artifacts. | `harness-local/agent-workflow/evidence/review-fresh-prep-pilot/`: manifest falsifiers and native JUnit | 27 valid files; both mismatches refused; 16 passed, no skips. Preparation took 319.07 s; browser command took 10.92 s. | Canonical setup wiring, parity, historical timeout attribution and full gate. |

## Blockers

- The canonical cold run passed fresh preparation and all 16 review cases, but exposed a Vite leak. The single-start repair passed the focused shutdown proof. The combined candidate passed focused checks. Other clean-base failures still need triage. No integrated full-gate verdict.

## Terminal Status

- **Current state:** `../thedailytea-wt/verify-integration-candidate` holds the hash-checked nine-file review overlay plus one backend fixture-reuse file. The scoped batch passed 13 backend and 12 Node checks and confirmed the dependency-free Playwright selection. No browser ran on the combined candidate. Evidence: `harness-local/agent-workflow/evidence/verify-integration-candidate/`.
- **Next action:** Hold the full gate. Keep the ten-file candidate frozen. Probe parity setup and four remaining screen/print cases in parallel; preserve all assertions. See `harness-local/agent-workflow/evidence/gate-blocker-map/DECISIONS.md` for failure counts, known fixes, and remaining motion and layout decisions. Reuse checks only where the tested inputs match.
- **PR:** None.
- **Merge commit:** None.

## Verification

Planned: prior backend controls where hashes match; affected browser assertions and phase timings; final required gate on a changed candidate before any integration.
