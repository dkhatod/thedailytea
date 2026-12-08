---
id: TASK-DK0483
title: "Optimize local test feedback from observed gate data"
owner: "Dhruv Khatod"
branch: ""
base: "ceb883f868e3b0ed3c6ee53ceae33d7deba80cb4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

Use the bound observer evidence from TASK-DK0482 to make local `verify-fast` feedback faster without weakening correctness. Done means the O(N²) cadence path is fixed, the 10,000-source load case is replaced by ordinary-size exact-once coverage, shared test data is safe to reuse, scoped before/after evidence is retained, and a final `make verify-fast` gate passes only after the owner approves the suite as efficient.

## Non-goals

- No change to TASK-DK0482 bytes until its owner decides commit/PR.
- No `make verify-fast` until the manager accepts the optimized suite shape.
- No deletion, skip, xfail promotion, threshold raise, or weakening of any test assertion.
- No row A, selector dispatch, ledger UI, explain renderer, DB optimization, CI wiring, or dependency change. The curated cadence refactor is authorized with ADR-0108 as a proposed gated-seam record.
- No speed or `T_trust` claim from one observation.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked for measured time savings after the visible gate passed. I interpret this as root-cause optimization of the observed slow tests, not hiding them from `verify-fast`.
- **Questions asked:** The owner chose “Optimize first” over commit/PR or more verification. No target was chosen; the bound run decides the first candidate.
- **Beyond the ask:** Establish a repeatable observe → diagnose → falsify → measure loop so later optimizations use the same evidence path.
- **Raw material:** `20261128T010833-c56c6bb4f1/summary.json`, native `pytest.xml`, the slow test files and fixtures, and current Make/Makefile gate contracts.
- **Method and tools:** Mine observer timing, profile the highest-cost case, form one root-cause hypothesis, write a failing performance or behavior falsifier, then measure native and observed runs before/after.
- **Independent proof:** Named reviewer on final bytes, native JUnit parity, observer summary, and a full `make verify-fast` gate on the final revision.
- **Rewritten ask:** Optimize one real `verify-fast` bottleneck proven by the observer run, keep all assertions intact, and prove the gain with retained before/after evidence and a full gate.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Developers and agents get faster local verification with unchanged correctness guarantees.
- **Plausible failure:** A test becomes faster by skipping work, sharing mutable state, or passing because its assertion no longer observes the same behavior.
- **Falsifier:** Mutation or targeted counterexample must still fail; native JUnit counts and assertion coverage must remain equal; observer before/after summary must show the measured change.

## Plan
1. Fix cadence precomputation once per edit with a red-first behavioral falsifier.
2. Replace the 10,000-source load test and optimize shared corpus data without weakening invariants.
3. Measure scoped before/after with native tests and observer; run one final gate only after the suite shape is accepted.

## Progress
- 2026-11-28: Task created after owner chose optimization before commit/PR; baseline gate run `20261128T010833-c56c6bb4f1` bound.
- 2026-11-28: Owner questioned the 10,000-source test. Documentation audit found it is an explicit standing test (curated implementation plan line 630); no deletion or count reduction without a separate owner decision. Four read-only audits active.
- 2026-11-28: Owner superseded the standing-volume interpretation: reducing overdone functionality tests is fair, but the regression-catching invariant must remain. Manager reframed the invariant as exact-once placement under desk pressure and steered all audits to find the smallest count crossing every relevant branch.
- 2026-11-28: Owner governing ruling: scale is designed around, not kept as a standing repo test. Normal suite tests correctness at ordinary size; a redesign owns fresh scale proof. Audits corrected to evaluate removal/replacement of the 10,000-source load case, not a smaller stress proxy.
- 2026-11-28: Owner required every active agent and the manager to apply the be-ambitious skill; all four audit agents were explicitly steered to better-not-bigger, raw material, outside judge, and scope restraint.
- 2026-11-28: Timing attribution audit: raw artifacts GO, but worker_sum and top_phases are not wall/CPU evidence; long corpus cases are dominated by per-process setup and deepcopy, not assertions. Safe baselines are controlled wall time and JUnit case time.
- 2026-11-28: Slow-case audit found H1: `pool_cadence(edition.pool)` is recomputed per score via signals.py:96 (~1.2B visits at 10k). Ordinary-size exact-once tests already cover the assertion class. Boundary audit confirmed no cache/scope/xdist/assertion weakening; removal needs a cadence refactor and scale evidence owned by redesign.
- 2026-11-28: Final requirement audit GO: 10k is design-time proof, not a standing repo test; ordinary-size exact-once coverage exists; docs line 630 needs separate product-doc/ADR supersession. H1 remains a real O(N²) code path and should be fixed before removing its detector.
- 2026-11-28: Owner authorized full efficiency pass and deferred all `make verify-fast` runs until the suite is deliberately slim. ADR-0108 drafted as proposed for the gated curated seam.
- 2026-11-28: Owner asked for general ADR specificity rather than source lines. ADR-0108 rewritten with explicit rule, lifetime, precedence, acceptance criteria, rollback, redesign triggers, and alternatives.
- 2026-11-28: Owner approved ADR-0108; status accepted. 10k source test replaced with deterministic 28-article exact-once test; drop and duplicate mutations fail; 26 scoped cases pass.
- 2026-11-28: Cadence lane passed scoped tests but stored the derived table on the Edition instance; manager found ADR-0108 noncompliance and resumed the same agent to compute at the edit boundary and pass explicitly.
- 2026-11-28: Cadence correction passed: no Edition field, one explicit scan at edit boundary, 87 scoped cases, unchanged output digest, static checks rc 0; scoped microbenchmark about 23-26% faster. No full gate.
- 2026-11-28: Product doc supersession landed: old 16 Nov 10k standing-test line preserved as history; ADR-0108 accepted decision added in one 8-line hunk.
- 2026-11-28: Controlled pre-edit baseline retained: 15 clean-head scoped invocations, five groups, all rc 0 and observed runs green. Post-edit comparison deferred until shared-corpus edits finish.
- 2026-11-28: Post-edit scoped comparison clean: all 15 rc 0, all five observed runs green. Native group deltas -0.3% to -5.5%; counts unchanged except intentional +1 cadence case. Suite still not accepted for gate because large corpus cases dominate.
- 2026-11-28: Second round real-pictures lane passed: module-scoped corpus/read fixtures cut paired run 747s to 381s and peak 2245MB to 1602MB, with mutation and digest evidence; no full gate.
- 2026-11-28: Picture-corpus lane passed: one session bundle read, 449.22s to 375.58s, peak 2302MB to 1956MB, assertion-ledger SHA unchanged and strict xfails preserved.
- 2026-11-28: Read-snapshot lane passed: read-only cached house bundles with copy-on-mutate falsifiers; 27 scoped tests; peak 2233MB to 2014MB; wall neutral.
- 2026-11-28: More/desk-flow lane passed: frozen reads and explicit copies preserve assertions; 33 cases pass; paired five-case set 1002.27s to 827.76s, peak 2349MB to 2141MB.
- 2026-11-28: Final static check found review.py at 725 lines against 700 budget; read-snapshot agent resumed to split the snapshot responsibility into a narrow module. Broad proxy and gate paused.
- 2026-11-28: Size blocker cleared: bundle_snapshot.py holds the 42-line cached reader; review.py is 697 lines; check-sizes 0 problems and compatibility alias preserves other lanes.
- 2026-11-28: Broad non-gate observer proxy passed in 984.2s with 3651 passed, green verdict and no issues, versus prior gated 1396.4s. Suite accepted for delayed make verify-fast.
- 2026-11-28: Final optimization reviewer GO on 17 paths; manager added the missing cadence test as path 18 and resumed reviewer to confirm. Desk path remains one derivation per replaced sub-pool, recorded as non-blocking.
- 2026-11-28: Delayed real gate passed: harness task update ran make verify-fast rc 0 in 962.9s; observer run `20261128T043805-cae0e357b4` green, 3651 passed. Task READY_FOR_REVIEW.

## Recall
### 2026-11-28T01:34:21+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-28T01:34:21+00:00 ci: RULE-004, INBOX, INBOX, INBOX, INBOX
### 2026-11-28T01:45:58+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-28T01:45:58+00:00 rankers: none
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
| The baseline identifies real slow cases | `.cache/tdt-visibility/runs/20261128T010833-c56c6bb4f1/summary.json` -> `timing.top_cases` | `test_ten_thousand_sources` 1,105,902 ms on worker | No root cause or speedup claim |
| Raw timing attribution is valid but bounded | `optimization/baseline-20261128T010833/timing-attribution-RESULT.md` -> artifact checks | worker_sum 13,806,410 ms overlaps 18 workers; phase totals duplicated 2x; raw_digest matched | No CPU profile, controlled A/B or speedup claim |
| Cadence is derived once per edit with unchanged output | `backend/tests/test_curated_cadence_precompute.py` -> call-count, compliance and output-digest tests | one scan vs 33; 87 scoped cases; digest `673330d0…3686d279081` | No full gate, desk single-scan per edit, CI or production claim |
| Scoped before/after comparison is clean | `optimization/baseline-20261128T010833/pre-edit-head/summary.json` and `post-edit/summary.json` -> runs, observer_verdict, observer_counts, wall_ms | 15/15 rc 0, five green observer runs, counts unchanged except +1 cadence case; group wall deltas -0.3% to -5.5% | No full-gate speedup, 10k-load comparison, CI or T_trust claim |
| Real-pictures corpus reuse preserves assertions and reduces scoped cost | `optimization/baseline-20261128T010833/real-pictures-RESULT.md` -> paired logs, mutation log, digest | 747s to 381s; 2245MB to 1602MB; 4/4 pass; mutations caught | No full gate, CI, T_trust or whole-suite speedup |
| Picture and sitting corpus reuse preserves assertion data | `optimization/baseline-20261128T010833/picture-corpus-RESULT.md` -> ledger SHAs, red probe, paired logs | 449.22s to 375.58s; peak 2302MB to 1956MB; ledger SHA identical | No full gate, whole-bundle parity or whole-suite speedup |
| Read-only house bundles preserve mutation isolation | `optimization/baseline-20261128T010833/bundle-snapshot-RESULT.md` -> mutation probes and scoped logs | peer/source isolation; copying caller receives independent bundle; 27 tests; peak 2233MB to 2014MB | No wall-speed, full-suite, production-mutation or gate claim |
| More/desk-flow corpus reuse preserves coverage | `optimization/baseline-20261128T010833/more-desk-corpus-RESULT.md` -> paired A/B, mutation RED/GREEN, 33-case log | five-case 1002.27s to 827.76s; peak 2349MB to 2141MB; mutation isolation proven | No full gate, quiet-slot benchmark or whole-suite speedup |
| Optimized broad suite proxy is green and shorter | `optimization/baseline-20261128T010833/final-suite-proxy/result.json` -> rc, verdict, counts, elapsed | rc 0; green; 3651 passed; 984.2s vs prior gate 1396.4s | Non-gate proxy, directional comparison; no controlled A/B or CI claim |
| Final optimized bytes have outside GO | `optimization/baseline-20261128T010833/final-optimization-review-RESULT.md` -> 18/18 hash recheck and verdict | GO on 18 bound paths | No gate result, CI, promotion, performance or T_trust claim |
| Final optimized suite passes local make verify-fast | `optimization/baseline-20261128T010833/verify-fast-final-gate-result.json`, `.cache/tdt-visibility/runs/last/verify-fast.json`, summary hash | rc 0 in 962.9s; run `20261128T043805-cae0e357b4` green; 3651 passed; summary sha256 `da8ecf98…da76b1927232a7e0ab0e2`; junit sha256 `2a6e4512…50d2cb5f` | No docs/full/CI/Docker/OpenAPI/Playwright or commit result |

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

## Artifacts

- Accepted ADR: `docs/adr/0108-cadence-is-computed-once-per-edit.md`
- Product doc supersession: `docs/curated-edition-implementation-plan.md`
- Final hash manifest: `harness-local/agent-workflow/evidence/optimization/baseline-20261128T010833/final-optimization-hashes.txt`
- Final reviewer GO: `harness-local/agent-workflow/evidence/optimization/baseline-20261128T010833/final-optimization-review-RESULT.md`
- Broad proxy: `harness-local/agent-workflow/evidence/optimization/baseline-20261128T010833/final-suite-proxy/result.json`

## Terminal Status
- **Current state:** READY_FOR_REVIEW; 18-path GO and local gate passed. Owner chose local commit only; no PR or push.
- **Next action:** none in this session; PR/push requires a new owner decision.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
