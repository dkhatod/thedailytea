---
id: TASK-DK0051
title: "Make capture and promotion reliable"
owner: "Dhruv Khatod"
branch: ""
base: "78de12cb18fd4cbf5290930964f15e431dddb047"
status: DONE
subproject: "harness"
depends_on: []
created: "2026-10-21"
updated: "2026-10-31"
---

## Goal
Make capture identity safe, promotion reviewable, evidence durable, and the documented harness workflow executable. Preserve historical captures and unrelated work.

## Non-goals
No automatic LLM promotion, semantic clustering, new dependencies, product changes, or new branches. Commit only this session's work, as explicitly requested by the user.

## Definition
- **Beyond the ask:** Repair historical promotion lookup without guessing ambiguous usage or resolution attribution, and put harness regressions inside the normal verification gate.
- **Raw material:** `harness/bin/harness.py`, `harness/README.md`, harness tests, Makefile/CI, and the local inbox containing 38 colliding task/timestamp keys across 96 of 156 captures. The isolated repro selected the wrong record and suppressed both.
- **Method and tools:** Python standard library IDs and deterministic legacy lookup; subprocess/temporary-repository regression tests written red first; existing pytest/ruff/Pyrefly; CLI previews; domain and reference validation; targeted then broad gates.
- **Independent proof:** Tests select the exact intended capture, reject ambiguous aliases without writes, isolate usage and resolution, preserve original evidence, prove dry runs write nothing, align candidate pools, and collect harness tests in verify-fast.
- **Rewritten ask:** Implement the full approved review with a supported human-reviewed promotion path, concise capture guidance, safe history handling, correct recall scope, and verified commands.

## Design and approach
New captures receive unique IDs. Existing inbox lines are not rewritten: derive stable IDs when loading and accept old task/timestamp aliases only when uniquely resolvable. Interpret old promotion markers using exact stored rule evidence where possible; flag unresolved ambiguity and never attribute ambiguous usage by guesswork.

Promotion previews and explicit rule/rationale/scope overrides preserve raw captures in evidence. Same-issue evidence is collected into the rule while the selected records are marked precisely. Candidate views share types/window semantics, show IDs and supporting facts, and retain explicit usage signals. Document a trigger/action summary with incident/proof in resolution; unresolved failures need no invented lesson.

## Progress
- 2026-10-21: User approved the complete review, not only the initial identity tranche. Worktree contains unrelated product work; leave it untouched.

## Recall
### 2026-10-21T16:31:09+00:00 tooling: INBOX, INBOX, INBOX, INBOX
### 2026-10-21T16:31:09+00:00 testing: INBOX, INBOX, INBOX, INBOX, INBOX

## Artifacts
- `harness/bin/harness.py`: stable identity, compatibility lookup, per-command snapshots, editable promotion previews and amendment, grouped original evidence.
- `harness/tests/test_reliability.py` plus existing harness tests: 88 regression tests total.
- `Makefile`, `harness/README.md`, `AGENTS.md`: integrated test gate, working shortcuts, capture and review contract.
- `harness/memory/rules/RULE-005*` through `RULE-008*`, promotion markers, and `harness/digests/2026-W43.md`: approved promotions and scope corrections from this session.

## Claims
- kind: gate_passed
  command: UV_CACHE_DIR=.cache/uv make verify-fast
  result: pass; 611 tests passed, 6 skipped, 206 deselected; Svelte check clean.
- kind: command_ran
  command: .venv/bin/python -m pytest backend/tests harness/tests -x -q
  result: pass with approved local Postgres access; 817 passed, 6 skipped.
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass; 372 tests in 32 files.
- kind: command_ran
  command: node_modules/.bin/playwright test
  result: pass with local-server/browser access; 79 passed.
- kind: criterion_met
  criterion: Historical collisions do not suppress unrelated captures.
  evidence: Live-inbox read-only assertion found exactly two intended promoted records and two available neighbors across the two affected key pairs.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; the task's automatic make verify-fast gate passed.
- **Next action:** Commit only the explicitly scoped session files, as requested; PR and merge remain outside this task's current request.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** Not merged; commit requested by user.

## Verification
- Baseline review: 14 promotion/usage tests passed; CI-style harness slow selection deselected all 48 harness tests.
- Test-first regressions observed failures before fixes for identity, editorial preview, snapshots, empty summaries, grouping namespaces, and combined test collection.
- Scoped Ruff, formatting, Pyrefly, and git diff whitespace checks passed.
- `make verify-full` timed out at 120 seconds because sandboxed database sockets were denied. Its fast phase passed. Full backend/harness, frontend unit, and browser suites subsequently passed as separate commands with required local access. Do not claim that the aggregate full command completed. Docker boot/OpenAPI drift remain CI-owned and were not run here.
- Four captures for identity, combined collection, snapshot behavior, and sandbox verification were recorded under this task before review.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
