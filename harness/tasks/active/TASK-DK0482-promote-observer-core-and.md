---
id: TASK-DK0482
title: "Promote observer core and opt-in make target"
owner: "Dhruv Khatod"
branch: ""
base: "ceb883f868e3b0ed3c6ee53ceae33d7deba80cb4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-27"
updated: "2026-11-28"
---

## Goal

Make local test proof trustworthy and token-efficient. Ship the observer core as tracked tooling, an opt-in `make test-visible`, and verified local-first visibility in `verify-fast`: one-line output, a stable last-run pointer, retained native logs, and compact failure reasons. Native pytest/JUnit reports remain outcome authority; CI is unchanged. Done means final revisions pass the full gate and an independent reviewer GO.

## Non-goals

- No `verify-full`, CI, dependency, product-code, or backend-config change. `verify-fast` may wrap its pytest command with the observer under fail-closed rules.
- No R3/R4 row activation, selector dispatch, ledger UI, explain renderer promotion, adapter promotion, or persistent cache.
- No performance or `T_trust` claim from this PR; the DB safety run was `NO_GO` and is separate.
- No selector, ledger, row A, renderer-version, or runner-version correction in this PR; those are recorded limitations.
- No move of the untracked pilot; raw runs and local evidence stay local.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** “All at once” means one coordinated PR for observer core plus the opt-in make target. The reviewed 19-path migration plan is the unit; no default gate change is included.
- **Questions asked:** Owner chose observer core as first promotion target, approved fast+full gate scope, authorized real runs, and said to do it all. No cryptographic gate SHA was supplied; owner declared gate clear as `OWNER-DECLARED-CLEAR-2026-11-27`.
- **Beyond the ask:** Establish a reproducible tracked evidence path, explicit rollback, and opt-in developer command, not merely copy files.
- **Raw material:** `tracked-migration-plan.md`, live untracked source/tests, native pytest/JUnit behavior, `Makefile`, and repo gates in `AGENTS.md` and `harness/harness.toml`.
- **Method and tools:** Copy the exact 19 paths; apply reviewed R0–R4/T1–T2 red-first; add one make target; run scoped regressions, hash manifest, independent review, then full gate.
- **Independent proof:** Named reviewer GO on post-rewrite bytes, 40-case tracked suite, cross-runner import/show probes, `make verify-fast`, seam check, `scrub`, `verify-docs`, `verify-full`, and CI after PR.
- **Rewritten ask:** Promote only pytest observer core and an opt-in make target in one reviewable PR, preserving native authority, structured reasons, and targeted rollback.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Developers and agents run `make test-visible` and get native pytest reports plus a bound summary.
- **Plausible failure:** Tracked default path imports Playwright/Vitest, loses child exit codes, writes outside ignored cache, or changes CI defaults.
- **Falsifier:** 40-case tracked suite, cross-runner import/show refusal probes, native rebinds, `make verify-fast/full`, and targeted revert of 19 paths.

## Plan
1. Copy the reviewed 19 paths into `harness/bin` and `harness/tests`; apply R0–R4/T1–T2 red-first.
2. Add opt-in `make test-visible` and verify it preserves exit codes and native artifacts.
3. Run post-rewrite regressions, hash manifest, independent review, then full gate and PR.

## Progress
- 2026-11-27: Task created after owner approved observer-core promotion and opt-in make target; recall recorded for testing and ci.
- 2026-11-27: Owner asked for all work at once and explicit ambition. Manager read be-ambitious and ponytail, framed the unit as a five-verb trust chain, and set #394 as the sole in-progress todo with #391–393 named agent leaves and #395 as the DB blocker.
- 2026-11-27: Makefile lane landed opt-in `test-visible`; `make -n`, token parity, syntax and diff checks passed. Capture `73da647f-01f5-44d6-99fc-a5b75b53eede` was recorded and used; runtime proof is deferred to the tracked wrapper.
- 2026-11-27: Post-migration review brief landed with 20 PASS/FAIL rows, exact post-rewrite hash fields, and a rollback superset covering the 19 paths plus the Makefile hunk. No reviewer verdict yet.
- 2026-11-27: 19 tracked observer paths landed: 40/40 focused and 152/152 harness tests pass with guards and native artifacts. Tracked-byte gate debt found: 14 ruff and 16 pyrefly diagnostics; capture `768200e2-7859-4de8-80c8-ed52b3616c04`. Repair lane #402 assigned; no gate or reviewer GO yet.
- 2026-11-27: Gate repair cleared all owned ruff/pyrefly diagnostics; ruff 0, observer pyrefly 0, 40/40 and 152/152 tests still pass, fresh 19-path manifest in `migration/gate-repair-hashes.txt`. A narrow typed local in untracked fixture scratch cleared the last whole-repo pyrefly error (0 errors). Independent reviewer #403 is active; full gate is still pending.
- 2026-11-27: Modified full gate passed with unrelated untracked debris isolated: `make verify-fast` rc 0, 3,633 passed / 10 skipped / 4 xfailed, svelte-check 0 errors, wall time 1,501.3 s. Raw: `final-gate/verify-fast-modified-timed.log`.
- 2026-11-27: First baseline timing attempt timed out at 1,650 s without a result; 17 moved paths restored. Detached baseline rerun started with PID 40643, marker log, raw log, and JSON timing artifact.
- 2026-11-27: Fair baseline completed rc 0 in 1,438.2 s (3,593 passed); modified run 1,501.3 s (3,633 passed). Delta +63.1 s / 4.39%; wall-time cost only, no speedup or T_trust claim. Raw: `final-gate/verify-fast-baseline-detached.log` and `baseline-detached-result.json`.
- 2026-11-27: Real make test-visible exposed an env-namespace collision: observer TDT_* handshake vars are rejected by backend config; child collected zero tests. Final root-fix review NO_GO. Owner chose handshake rename to TDTOBS_* with narrow removal of observer-owned TDT_* vars; backend config unchanged.
- 2026-11-28: Owner asked for ambitious fixes to observed limits. Four disjoint hy4 lanes: handshake repair, interpreter pin, retained A/B/B/A timing runner, and real-defect fail-closed probe. Interpreter pin landed: make test-visible runs the wrapper under uv Python with byte-identical native argv and defaults.
- 2026-11-28: Handshake repair landed: TDTOBS_* child vars, narrow observer-owned TDT_* strip, child-env falsifier. Focused 41/41, harness 153/153, ruff/pyrefly/sizes/imports pass, 19/19 hashes match handshake-hashes.txt. Configured ruff format drift is pre-existing; isolated 19-path format is clean. Real make test-visible proof is running.
- 2026-11-28: Owner approved the agreed local-first design: wrap `verify-fast` with observer, one-line output, stable last-run pointer, retained logs, compact failure reasons, and bounded retention. Earlier full consumer proof was stopped cleanly (12 files restored) because its bytes are now stale; final consumer proof must run after integration.
- 2026-11-28: Owner set the gate-then-optimise sequence: finish visible design, fresh reviewer, real make verify-fast gate, then use retained run data for measured optimizations. No optimization or T_trust claim before that gate.
- 2026-11-28: Owner rule for agents: finish with a bounded handoff on questions; manager may reinstate the same agent after answering. Recorded in decisions §53.
- 2026-11-28: Retention helper landed with 4 red-first falsifiers; manager ruled protected paths are run directories, and resumed the compact-output agent to wire post-publish pruning.
- 2026-11-28: Local AGENTS.md rewritten around handoffs, cleanup and scoped verdict vocabulary; swarm wording removed. Task-evidence automation deferred to follow-up; manual gate reference will be added to Claims after the real gate.
- 2026-11-28: Final review brief v2 landed with 50 PENDING fields and a reviewer checklist for the approved local-first scope.
- 2026-11-28: Compact output, last-run pointer and prune wiring landed. Manager verified 19/19 hashes against compact-output-raw/hashes.txt, 48/48 focused tests, ruff/pyrefly/sizes/imports rc 0. Fresh outside review is the last step before make verify-fast.
- 2026-11-28: Fresh outside reviewer GO on exact final bytes. Harness `task update --status READY_FOR_REVIEW` ran the real `make verify-fast` gate: rc 0, 1,396.4 s, observer run `20261128T010833-c56c6bb4f1` green, 3,641 passed. Task now READY_FOR_REVIEW; no commit or PR.

## Recall
### 2026-11-27T20:27:52+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-27T20:29:04+00:00 ci: RULE-004
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Makefile opt-in target: `harness-local/agent-workflow/evidence/testing-visibility-observer/make-target-RESULT.md`
- Success capture: `73da647f-01f5-44d6-99fc-a5b75b53eede` (used)
- Review brief: `harness-local/agent-workflow/evidence/testing-visibility-observer/post-migration-review-brief.md`
- Task-evidence bridge design: `harness-local/agent-workflow/evidence/testing-visibility-observer/task-evidence-bridge-DESIGN.md` (follow-up; patch unapplied)
- Final review brief: `harness-local/agent-workflow/evidence/testing-visibility-observer/final-gate/final-review-brief-v2.md`
- Final hash manifest: `harness-local/agent-workflow/evidence/testing-visibility-observer/compact-output-raw/hashes.txt`
- Compact output evidence: `harness-local/agent-workflow/evidence/testing-visibility-observer/compact-output-RESULT.md`
- Interpreter pin: `harness-local/agent-workflow/evidence/testing-visibility-observer/make-interpreter-RESULT.md`
- Migration evidence: `harness-local/agent-workflow/evidence/testing-visibility-observer/migration/RESULT.md`
- Final hashes: `harness-local/agent-workflow/evidence/testing-visibility-observer/migration/gate-repair-hashes.txt`
- Reviewer GO: `harness-local/agent-workflow/evidence/testing-visibility-observer/post-migration-review-RESULT.md`
- Success capture: `cfda2ffd-8867-40d9-b9f7-c878ae3cf911`
- Default gate evidence: `harness-local/agent-workflow/evidence/testing-visibility-observer/default-gate-RESULT.md`
- Retention evidence: `harness-local/agent-workflow/evidence/testing-visibility-observer/retention-RESULT.md`
- Final integrated reviewer GO: `harness-local/agent-workflow/evidence/testing-visibility-observer/final-gate/final-integrated-review-RESULT.md`
- PR URL: pending.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| `verify-fast` runs native pytest argv through the observer with fail-closed observation; `verify-full` and CI are unchanged | `final-gate/final-integrated-review-RESULT.md` -> `make -n verify-fast`, `make -n verify-full`, shlex parity | token-exact 15-token argv; wrapper interpreter pinned; CI and `verify-full` untouched | No gate rc, CI, Docker, OpenAPI or Playwright result yet |
| The tracked observer contains the reviewed final 19 paths | `compact-output-raw/hashes.txt` and `final-gate/final-integrated-review-RESULT.md` -> independent hash recomputation | 19/19 SHA-256, line and mode matches; wrapper mode 0755 | No claim about CI, DB, browser or untracked pilot bytes |
| Native outcomes and structured guards survive integration | `compact-output-RESULT.md` raw logs -> 48/48 focused, 160/160 harness, ruff/pyrefly/sizes/imports | all rc 0; child rc, native JUnit, reasons, redaction and adapter refusal preserved | No performance or `T_trust` claim |
| Local-first visibility is token-efficient and referenceable | `compact-output-RESULT.md`, `compact-output-raw/sample-block.txt`, `last/<stage>.json` probe | green one-line stdout with empty stderr; non-green compact block; fail-closed stage pointer; 48/48 focused | No gate rc, concurrent-writer safety, CI, `T_trust` or performance claim yet |
| Local run retention preserves referenced runs | `retention-RESULT.md` -> 22-run falsifier and `prune_runs` contract | RED 4 failed, GREEN 4 passed; 20-run cap; CURRENT and stage targets protected | No concurrent-run or >20-protected case proved |
| Earlier observer-shipping cost was measured on pre-integration bytes | `final-gate/verify-fast-modified-timed.log` and `final-gate/baseline-detached-result.json` -> elapsed seconds | 1,501.3 s modified vs 1,438.2 s baseline; +63.1 s / 4.39% | One run each, before wrapper/compact/retention changes; not a final-revision measurement |
| Independent reviewer GO is on exact final bytes | `final-gate/final-integrated-review-RESULT.md` -> verdict and manifest A1 | GO scoped to `compact-output-raw/hashes.txt` and two Makefile hunks | No gate-success, promotion, row-A, performance or CI authority |
| Final revision passes local `make verify-fast` with a bound observer run | `final-gate/verify-fast-final-gate-result.json`, `.cache/tdt-visibility/runs/last/verify-fast.json`, `summary.json` hash | rc 0 in 1,396.4 s; run `20261128T010833-c56c6bb4f1` green; 3,641 passed, 10 skipped, 4 xfailed; summary sha256 `c8cc270e…c64da038`; junit sha256 `c2b55355…fe45fd53` | No Docker, CI, OpenAPI, Playwright smoke, `verify-full`, promotion or commit result |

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
- **Current state:** READY_FOR_REVIEW; final-byte GO and local gate passed. Owner chose local commit only; no PR or push.
- **Next action:** none in this session; PR/push requires a new owner decision.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
