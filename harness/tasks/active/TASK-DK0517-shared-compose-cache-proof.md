---
id: TASK-DK0517
title: "Shared compose cache proof of concept"
owner: "Dhruv Khatod"
branch: "lane/compose-cache"
base: "0c2f6b8ec9abdb16c202efe24622c9923e316abe"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Prove that a small content-keyed compose cache, shared through the existing harness-local/cache symlink, lets one real-day test reuse a composed bundle instead of recomposing it. Record cold and warm seconds, a negative key control, and one byte-identity check.

## Non-goals

No full suite, no six-day baseline, no product behaviour change, no settings, no conversion of other tests or tools.

Routine proof of concept: the brief fixes the scope, the data and the proof, so one approach is enough.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The shared cache is the `harness-local/cache` symlink; "engine" means curated Python and style fragments; the target test is `test_a_real_day_draws_nothing_past_the_paper`. Chosen because the brief names the path and the symlink.
- **Questions asked:** none needed — one reasonable approach; the brief fixes the seam and the proof.
- **Beyond the ask:** name the other tests and tools that should adopt the same helper, without converting them.
- **Raw material:** `scripts/edition_reel/reel.py:73`, `compose_days.py`, `loop.py:487`, `backend/tests/test_curated_boxes.py:96`, the real corpus behind `review.CORPUS`.
- **Method and tools:** widen `reuse_or_compose`; content hash with `hashlib`; atomic `os.replace`; one timed pytest run cold and one warm under `memguard.sh`.
- **Independent proof:** wall seconds from two pytest runs, a sha256 compare with a fresh compose, and a key change after an engine edit.
- **Rewritten ask:** make one shared compose cache from the existing reuse path, wire the reel, loop and one slow test to it, and report the five measurements without a broader suite.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** reel, loop and the one real-day test read the same bundle for the same content key.
- **Plausible failure:** the key ignores an engine edit, or a warm read sees a half-written bundle.
- **Falsifier:** an engine edit changes the key and recomposes; a docs commit does not; warm bytes equal fresh bytes.

## Plan
1. Add a content engine key and an atomic shared-cache entry to `scripts/edition_reel/compose_days.py`; widen `reuse_or_compose` to use it.
2. Wire reel and loop to the new key, and point one real-day test at the cached bundle.
3. Time cold and warm runs; prove the negative control and byte identity; save evidence.

## Progress
- 2026-11-30: opened the task on branch lane/compose-cache at 0c2f6b8e.
- 2026-11-30: widened `reuse_or_compose`, wired reel/loop/one slow test, measured cold 53 s and warm 1 s; saved EXIT-EVIDENCE.md.

## Recall
### 2026-11-30T14:16:41+00:00 composition: RULE-006
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- harness-local/agent-workflow/evidence/compose-cache/EXIT-EVIDENCE.md

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The one real-day test reuses a bundle | `EXIT-EVIDENCE.md` cold/warm seconds | cold 53 s, warm 1 s, both rc 0 | no other test was converted |
| An engine edit invalidates the key; a docs commit does not | `EXIT-EVIDENCE.md` negative control | engine key changed, cache miss, docs key unchanged | no concurrent double-miss race was exercised |
| A warm bundle is byte-identical to a fresh compose | `EXIT-EVIDENCE.md` sha256 compare | both `6fbc1ad5…` | only one day and one key |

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
- **Current state:** EVIDENCE. Focused ruff/pyrefly and import checks pass; one slow test passes cold and warm; no full gate run (per brief).
- **Next action:** manager reviews EXIT-EVIDENCE.md and decides on adoption by other real-corpus tests.
- **PR:** none
- **Merge commit:** none

## Verification

Focused checks only (brief: no full suite): ruff and pyrefly on the changed files, the one slow test cold and warm, and the two cache probes. No `make verify-fast`.
