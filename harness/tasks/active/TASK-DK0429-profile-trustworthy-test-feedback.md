---
id: TASK-DK0429
title: "Profile trustworthy test feedback"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-28"
---

## Goal

Identify measured opportunities to reduce test feedback time without weakening behavior coverage.

## Non-goals

Do not remove tests or change gates without owner approval. Do not touch files owned by other agents.

## Definition
- **Assumptions and readings:** Read root and backend/frontend instructions, ambition, ponytail, evidence discipline, and test pruning skills. Interpret all suites as inventory plus bounded profiling, not permission for a disruptive full baseline. Owner approvals stand: the untracked pytest observer pilot, the cheap private-day classification oracle, the two-minute trusted affected lane, a local observer with one shadow recipe, cross-runner read-only probes, the untracked Playwright adapter plus dev-only falsifier kit, and the R1/R2 shadow `select plan` with a contract map. The evidence model is runner-inclusive: pytest, Vitest, Playwright, static/type/boundary checks, OpenAPI/client drift, harness seam/docs checks, Docker boot and dependency audits keep distinct lanes. Pytest is the first implementation substrate, not the boundary. The one-hop graph is explain-only; static checks are command-only sidecar lanes; the ledger has a final narrow dev-only GO (trusted pytest dirs, `index`/`check` plus four fixed queries, no export without `harness scrub`) with a 46-test final regression; general dev-only, gate, CI and production use remain NO-GO. Advisory selection never replaces mandatory merge or CI gates. The observer preserves nonzero child codes and returns 2 when a zero-child run lacks trustworthy observation. No test deletion, gate change, CI/dependency change, or tracked promotion is authorized.
- **Questions asked:** The owner explicitly requires approval before deletions or gate changes and coordination before expensive baselines. On 2026-11-27 the owner chose the pytest observer pilot, the cheap classification oracle, and the two-minute success bar. The owner then approved keeping the observer local, adding a one-command shadow recipe, and using it on the next needed pytest runs before any tracked promotion. The owner next authorized the cross-runner evidence rung: four read-only probes for Playwright visibility, browser falsifiers, recipe seed audit, and staged-preparation trial design. The owner then authorized the untracked Playwright adapter plus dev-only falsifier kit, including one cheap data-URL Chromium control. The owner expressed direction to implement evidence-bound adaptive selection after its architecture probe; the first slice remains shadow-only and subject to design review. The owner approved the R1/R2 shadow `select plan` slice with a small contract map, structured reasons, binding refusal, and broad fallback. No owner record approves tracked promotion, persistent result caching, parity execution, or a gate/CI change.
- **Beyond the ask:** Shorten edit-to-trusted-feedback time and free capacity for concurrent work. Agents implement with TDD and double-check their work, but the current workflow's full-suite habit makes testing time the bottleneck. Preserve independent consumer checks and the merge gate. Make interrupted and incomplete runs explain themselves without a misleading green summary. Explore a small concept graph only if it improves affected-test decisions over the existing contract index without weakening broad fallback.
- **Raw material:** Start with gate recipes, CI workflows, selected test IDs, native reports, worker events, and fixture build counts. The four completed design probes are under `harness-local/agent-workflow/evidence/testing-visibility-design/`.
- **Method and tools:** Identify the stage and worker that determine elapsed time. Track worker CPU separately. Batch clear reductions in repeated work. Use matched trials for uncertain tradeoffs. Use native reporters, a stdlib-only observer, discovery reconciliation, and atomic summary publication.
- **Independent proof:** Native reports must show unchanged required coverage and an elapsed-time or resource improvement under stated conditions. A focused run does not prove a whole-gate gain. The observer must reject stale, malformed, interrupted, duplicated, and incomplete evidence. A proposed selector must detect known regressions before it can be trusted to recommend checks.
- **Rewritten ask:** Build an untracked pytest observer pilot with bound run evidence and forced-kill, early-stop, stale-report, malformed-event, duplicated, and multiworker falsifiers. Add a cheap private-day oracle while the deep real-day test stays in the full gate; target two minutes for common affected backend checks with zero seeded misses. Prove cross-runner evidence for Playwright and Vitest, keep one-hop explanation and static lanes advisory, and leave parity, cache and performance candidates pending owner-gated proof; R3/R4 repaired implementation re-review and the DB incident-aware re-review are pending, and the promotion dossier opens no promotion path.


## Budget
- Observer lane: `memguard.sh 2000 180` for synthetic falsifiers and one four-ID real selection; no full suite or gate.
- Classification lane: `memguard.sh 2000 180` for the cheap oracle, valid control, and isolated mutation; no real-corpus composition.
- No new project dependency, CI change, or full-gate run in this pilot.
- Runner evidence rung: untracked adapters plus dev-only fixture kits; one cheap Chromium data-URL control is allowed. No real candidate, tracked change, dependency, CI change, or gate run.
- No full gate, heavy baseline, or gate-clearing run while TASK-DK0481 holds the gate and other lanes are active.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Contributors need a faster feedback loop without weaker regression protection. Agents must be able to distinguish failed, skipped, not-run, still-running, killed, and unknown work and see the slowest observed cases/phases.
- **Plausible failure:** A fast unit test can miss a reader-facing integration or isolation regression. A summary can also lie through stale bindings, missing discovery, cross-worker phase collisions, truncated evidence, or a killed run that inherits an older green.
- **Falsifier:** Exercise the consumer-facing `observe run/show` path with clean, early-stop, forced-kill, stale, tampered, malformed, duplicated, conflicting, and multiworker evidence. Existing consumer tests and matched focused runs must pass; timing comparisons must use comparable conditions.

## Plan

1. Keep the accepted dev-only pytest observer, four-ID shadow recipe, cheap oracle and fixture reuse; rerun their falsifiers after any change. Do not promote them to tracked gates.
2. Preserve runner-inclusive native authority: pytest observer, Playwright adapter (setup, attempts, retries, not-run, global errors, traces, ports, cleanup) and Vitest adapter (`unit_key`, version binding, discovery denominator). Static/type/boundary and seam/scrub checks stay command-only sidecars with `ids: []`; conjunctive precedence keeps every red lane red.
3. Grow the advisory control plane: edit signals -> flat contract index -> planner with typed lanes and structured reasons -> preparation -> adapters -> evidence ledger -> mandatory gates. Use broad T0 fallback on unknown, stale, unowned or dynamic evidence. A planner never executes tests or decides a gate.
4. Keep the one-hop graph explain-only: `explain(facts)` returns `surfaces`, `advice` and `graph_schema_hash`; no planner reasons, work selection or gate authority. Bind the hash to the exact projected bytes before any reader-visible `stale_field`; defer multi-hop traversal until a retained seed proves a two-hop miss or material gain.
5. Keep static explain/renderer/wrapper/pipe output dev-only and advisory. Apply C1-C5 display rules; never render advice IDs as case IDs or an aggregate as gate completion.
6. Use the ownership GO and R1/R2 planner as current shadow authority. The pure R3/R4 policy has independent GO for later integration (258 selection tests); the six-file validation-only implementation now passes 284 selection tests after the planner/test splits, row-A per-runner denominator enforcement and foreign-ID wording repair. Independent re-review is pending; all six mapped rows stay deferred/T0 with no select, narrow group, activation, runner, gate or promotion.
7. Keep the ledger inside its final narrow dev-only GO: trusted pytest run dirs, `index`/`check` plus four fixed queries, no export without `harness scrub`, no gate, CI, production or outcome authority. R1 and B1–B5 are closed at that scope; the final regression ran 46 combined tests green. General dev-only use is not accepted.
8. Treat cheap oracles as advisory probes only. Reader SSR is a `PARTIAL_PROBE`; geometry stays NO-GO until an owner-approved seed reds both named consumers. A backend `PARTIAL_PROBE` needs owner approval; nine hard-stop boxes and R1–R5/broad-observed-accounting repairs stay open. The frontend protocol remains NO-GO as written; the Reader SSR RESULT supplies the correct two-red/four-control list but does not repair the protocol.
9. Sequence performance work after the gate hold: reuse fixture builds locally, price corpus memoization with the real overlay, run one broad real-DB benchmark only after D0 and the incident-aware re-review, with head/schema/isolation/cleanup proofs, and run staged Playwright preparation only in a quiet slot after DK0481 clears, with `T_B <= 0.60 * T_A` (delta >20 s), equal semantic digests, exact three IDs with zero not-run, all named refusals/mutations, clean ports/processes and no tracked change. The DB plugin is offline-green (66 tests, 5 real-shape probes) but final incident-aware re-review is pending; D0 worker-digest measurer is in progress, capture `e7c61cfd` records 16 reformatted untracked files with stale hashes, and no real DB has run. No persistent cache, dependency, deletion or gate change.
10. Keep `T_trust` rev 3 as a conditional design GO with no run: owner `gate_scope`, gate-clear SHA, a quiet slot meeting the full §21 criteria, checked boxes and bound manifests are open. Treat the promotion dossier as the bar, not an approval; promote nothing until owner inputs, independent GOs and the final gate are recorded.


## Progress

- **Pytest lane:** Observer hardened and accepted locally (23/23 consumer and adversarial tests, four-ID run green at 6.32 s with 4/4 accounted); cheap private-day oracle and current-review fixture reuse proved with isolated mutations. All slices remain untracked; no gate, CI or full-suite timing claim.
- **Runner and advisory lanes:** Playwright observer final acceptance GO (22/22 falsifiers, 39/39 regressions after remediation). Vitest adapter has manager `ADAPTER_ACCEPTED` GO for the dev-only slice (29 adapter, 39 regression, 22 frozen cases plus a fresh real execute). Ownership final re-review GO (100/100 selector tests). One-hop, static projection, renderer, wrapper and buffered-pipe reviews are GO only as advisory chain. Ledger has a final narrow dev-only GO (R1 and B1–B5 closed at that scope) and a 46-test final regression; no general dev-only, gate, CI or production authority.
- **Planner and oracles:** R3/R4 pure policy has independent GO for later integration (258 selection tests). The validation-only six-file implementation now passes 284 tests after splits (planner 562, policy 699, policy tests 673 lines), row-A `(runner, role)` denominator enforcement and foreign-ID wording repair; §34 records the advisory GO on the exact 675/215-line native-consumer test files. All six mapped rows stay deferred/T0; no dispatch, activation, gate or promotion. Reader SSR cheap oracle is a labelled `PARTIAL_PROBE` (two named reds, four controls green, 13/13 accounted); the geometry seed is NO-GO because it reds one named consumer only.
- **Row A advisory bytes and producer design:** §34 accepts the exact 675/215-line post-split native-consumer test bytes and §37 accepts the exact 377-line loader and 695-line loader test bytes (396 selection tests). Both are advisory byte GOs only; row A stays deferred/T0 at `204becaf…`. The producer design has a design-only GO for a future bounded lane, conditional on owner inputs; suffix agreement stays a BLOCKED assembler precondition. No implementation, assembly, wiring, activation, gate, DB, browser, real run or timing follows.
- **Performance and parity:** Corpus memoization has GO for one quiet benchmark; the full-corpus red arm was killed at the guard. The DB plugin is offline-green (66 tests, 5 probes) with incident-aware re-review pending, D0 in progress, capture `e7c61cfd` and no real DB. `T_trust` rev 3 has conditional design GO and no run; staged prep stays held. Backend API allows only an owner-approved `PARTIAL_PROBE`; frontend protocol remains NO-GO. The promotion dossier is the bar and promotes nothing.

## Recall
### 2026-11-19T22:10:53+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-27T04:28:26+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- Decision record and index: `harness-local/agent-workflow/TESTING-VISIBILITY-DECISIONS.md` (D001-D045; §§34–37 record the advisory byte GOs and holds; D037-D045 carry the current narrow ledger GO, `T_trust` and DB/R3/R4 status), `verification-baselines.md`, `test-timing-baseline.md`.
- Pytest: `testing-visibility-observer/RESULT.md`, `manager-final-tests.txt`, `adversarial-run/RESULT.md`, `testing-visibility-pilot/RESULT.md`, `testing-classification-oracle/RESULT.md`, and the owner-approved `harness-local/test-visibility/private-index` recipe.
- Playwright and Vitest: `playwright-visibility/observer-final-acceptance-RESULT.md`, `playwright-visibility/staged-prep-trial.md`, `vitest-visibility/vitest-final-acceptance-RESULT.md`, `testing-visibility-design/vitest-contract.md`.
- Selector and advisory chain: `adaptive-selection/ownership-final-review-RESULT.md`, `one-hop-final-review-RESULT.md`, `r3r4-policy-acceptance-RESULT.md`, `r3r4-integration-acceptance-RESULT.md`, `r3r4-validation-integration-RESULT.md`, `r3r4-validation-integration-review-RESULT.md`, `testing-visibility-design/static-lane-projection-review-RESULT.md`, `select-explain-renderer-final-review-RESULT.md`, `explain-wrapper-review-RESULT.md`, `explain-pipe-final-review-RESULT.md`, `adaptive-selection/row-a-native-consumer-split-final-review-RESULT.md`, `adaptive-selection/row-a-native-consumer-implementation-RESULT.md`, `adaptive-selection/decision34-RESULT.md` (§34 advisory acceptance), `adaptive-selection/loader-ref-suffix-final-review-RESULT.md`, `adaptive-selection/loader-ref-suffix-final-acceptance-RESULT.md` (§37 advisory acceptance), `adaptive-selection/row-a-native-log-producers-final-review-RESULT.md`, `adaptive-selection/row-a-native-log-producers-RESULT.md` (design-only GO).
- Ledger: `testing-visibility-design/ledger-acceptance-final-RESULT.md` (narrow GO), `ledger-final-regression-RESULT.md` (46-test final regression), `ledger-RESULT.md` and prior review RESULTs.
- Cheap oracles: `testing-visibility-design/reader-ssr-oracle-RESULT.md` (`PARTIAL_PROBE`), `composition-geometry-oracle-RESULT.md` (NO-GO).
- Performance and promotion: `pytest-next/corpus-memo-review-RESULT.md`, `db-benchmark-plugin-RESULT.md`, `db-benchmark-plugin-review-RESULT.md`, `db-executor-wiring-RESULT.md`, `testing-visibility-design/trusted-feedback-final-review-RESULT.md`, `promotion-dossier-final-review-RESULT.md`, `pytest-next/current-fixture-reuse-RESULT.md`.
- Parity protocols and reviews: `adaptive-selection/backend-api-parity-trial.md`, `backend-api-parity-trial-RESULT.md` (adapter handoff), `backend-api-parity-final-review-RESULT.md`, `frontend-component-parity-trial.md`, `frontend-component-parity-final-review-RESULT.md`, `frontend-component-parity-acceptance-RESULT.md`.

Paths above are relative to `harness-local/agent-workflow/evidence/` unless prefixed with `harness-local/`.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Pytest observer and four-ID shadow recipe are accepted dev-only. | 23 observer/adversarial tests; isolated plain/observed four-ID run; owner local-keeper record. | 23/23 passed; green at 6.03 s plain and 6.32 s observed with 4/4 accounted, 0 not-run/unknown. | Long-gate overhead, CI wiring, tracked promotion or full-gate speedup. |
| Cheap private-day oracle and review fixture reuse pass targeted checks. | Synthetic-real cold run, isolated `private: False` mutation, shared-snapshot mutation, 14 exact affected IDs. | Oracle 1.23 s green; mutation failed at its assertion. Fixture mutation failed; 14 passed in 4.48 s with one 1.28 s setup. | Full real-corpus run, whole-suite wall savings, gate coverage change or browser behavior. |
| Playwright observer remediation is accepted dev-only. | Final acceptance reruns under memguard; frozen BASE/FINAL proofs and V1 redaction control. | GO: 22/22 falsifiers, 39/39 regressions; V1 BASE red / FINAL green; no guard kill. | Owner gate, full gate, real candidate/corpus, DB, OpenAPI, Docker, visual check, timing floors; fix 2 has no red-before row. |
| Vitest adapter is accepted dev-only (`ADAPTER_ACCEPTED`). | Canonical JSON/JUnit matching, version-binding falsifiers, fresh two-test `describe` execute, regression suites. | GO: 29 adapter tests, 39 observer/Playwright regressions, 22 frozen Playwright cases; fresh execute green with 2/2 accounted. | Real skip/todo, retry, interruption, full frontend suite, browser, gate, CI or tracked promotion. |
| Ownership is explicit, subtractive and accepted for the selector lane. | 100 selector tests, 21 plan probes, 8 helper probes and alias census after final re-review. | GO for canonical git inputs; importer alias leak closed and noncanonical spellings refuse T0 with structured params. No raw path leak there; a hand-built aliased `Facts.changes` can leak a name through `UNKNOWN_SURFACE` (non-blocking, not reachable via `select plan`). | Live-tree plan, manager manifest, downstream consumer, product gate, browser or DB. |
| One-hop/static/explain/renderer/wrapper/pipe chain is advisory, not authority. | Five independent final reviews: 119, 169, 200, 206 and 217 tests plus CLI/redaction/closed-reader probes. | GO for explanation only and dev-only display boundaries; no planner reasons, tier, gate result or work decision. | UI consumption, single-read contract binding for reader-visible `stale_field`, recovery of partial stdout after a closed pipe, semantic F3 scan, gate/CI. |
| R3/R4 pure policy is GO for later integration; §§34 and 37 record advisory GOs on the exact 675/215-line split test files and 377/695-line loader suffix bytes. | Pure-policy acceptance (258 selection tests, 83 probes); repaired six-file implementation (284 tests), split final-review RESULT, loader suffix final-review RESULT, final acceptance RESULT and decision §§34–37. | Pure module and implementation behavior GO; advisory byte GOs bind both exact test pairs and the loader, with 396 selection tests, 17 targeted passes and an intended disabled-helper red. All six rows deferred/T0 at `204becaf…`; no wiring, assembly, activation, gate or promotion. | Activation, CLI/runner, collect/discovery, drift, DB, real consumer, parity, timing or promotion. |
| Row A native log producer design is GO at design scope only. | Producer final review and RESULT v2, rebind audit, loader hash rebind and decision §§36–37. | `SPECIFIED, NOT AUTHORIZED`; design GO conditional on named owner inputs; loader hash rebound to 377 lines / `99a6a269…`; suffix agreement stays a BLOCKED assembler precondition. | Producer bytes, suffix owner/reviewer, real collect/drift, R artifacts, refs, binding, sign-off, assembly, wiring, activation, gate, DB, browser, row move or timing. |
| Ledger has a final narrow dev-only GO, not general acceptance. | Independent acceptance re-review plus 46-test final regression and unchanged file hashes. | R1 and B1–B5 closed at the narrow scope; 45 acceptance tests and 46 final combined tests green; no guard kill. | General dev-only use, export without scrub, >20 runs, non-pytest runners, outcome authority, gate/CI/production or promotion. |
| Reader SSR cheap oracle is a `PARTIAL_PROBE` only. | Paired control/seed Vitest JSON/JUnit on detached worktrees; exact two-red/four-control list; 13 accounted rows. | Both named SSR titles went red; four controls stayed green; 13/13 rows accounted in both arms; guard 2000/180 with no kill. | Browser, geometry, print, DB, full frontend suite, parity ratio, timing benefit, observer binding or promotion. |
| Geometry seed is NO-GO for a paired cheap oracle. | 33 exact IDs in matched control and seed arms under memguard; boundary hashes and red/green titles. | Control 33/33 green; seed 2 failed / 31 passed; only `test_no_primitive_leaves_the_content_box` red. | A seed that reds both named consumers; no wall, parity, browser or gate claim. |
| Corpus memoization and DB gate are benchmark candidates, not results. | Independent final reviews, controlled red/green/mutant probes, killed full-corpus arm, DB preparation checks. | GO for one quiet benchmark each; 11-file overlay cost recorded; DB prep ready. Full-corpus red arm killed at 2026 MB; no guard raise. | Matched wall pair, speedup, head/schema digest, real DB isolation/cleanup, staged-prep trial or promotion. |
| DB probe/sealer is offline-green but not accepted for a real run. | 66 combined offline tests, 5 real-shape probes, red-first controls, formatting-incident capture `e7c61cfd`. | Self-reported conditional GO for one future quiet safety run; final incident-aware re-review pending; D0 worker-digest measurer in progress; no real DB. | Real DB, migration, head/schema digest, xdist lifecycle, cleanup proof, guard peak under load, matched wall pair, promotion. |
| `T_trust` rev 3 is a conditional design GO with no run; the promotion dossier is a bar, not approval. | `trusted-feedback-trial.md` rev 3 and `trusted-feedback-trial-RESULT.md` rev 3, `trusted-feedback-final-review-RESULT.md` and `promotion-dossier-final-review-RESULT.md`. | F1–F7 design repairs GO conditional on owner inputs; dossier NO-GO as promotion bar with M4 stale; promote nothing. | No measured `T_trust`, gate-clear SHA, `gate_scope`, quiet slot, reviewer 4/4, tracked promotion or owner signature. |
| Parity trials remain blocked. | Backend/frontend protocol final reviews, current hard-stop boxes and gate-hold status. | Backend allows only owner-approved `PARTIAL_PROBE`; nine boxes and R1–R5/broad-accounting repairs remain open. Frontend acceptance review is NO-GO as written; TASK-DK0481 still `IN_PROGRESS`. | Any narrow/broad parity, timing result, gate clearance or owner promotion. |

## Blockers

- TASK-DK0481 still holds the gate and other lanes are active. No full gate, `verify-fast`/`verify-full`, gate clearance or matched quiet wall pair has been run.
- R3/R4 repaired implementation has advisory GOs only: §34 on the exact 675/215-line split test files and §37 on the 377/695-line loader suffix bytes; all six rows stay deferred/T0 at `204becaf…` with no wiring, assembly, gate, activation or promotion. The producer design GO is design-only; suffix agreement is a BLOCKED assembler precondition and owner inputs are unnamed. Real `C_SAFETY` stays HELD / NOT_READY. The DB plugin needs the D0 worker-digest measurer, incident-aware re-review after capture `e7c61cfd`, and one real-DB safety artifact. Per-arm manifests, adapter byte refs, nine backend boxes and frontend hard stops remain open.
- Ledger is accepted only at the narrow dev-only scope; the 46-test final regression is green, and general use, gate, CI and production remain blocked. The one-hop two-read hash residual must be closed before `stale_field` is reader-visible. `T_trust` has no run without owner inputs, and the promotion dossier opens no promotion path.
- Performance candidates need one quiet benchmark each with the real overlay and full DB invariants; the corpus full-corpus arm was killed at the guard. Staged Playwright preparation stays held; no persistent cache is authorized.
- Geometry needs an owner-approved seed that reds both named consumers. Reader SSR stays advisory. No owner promotion record, tracked slice, CI/dependency change or PR exists.

## Terminal Status

- **Current state:** IN_PROGRESS. Reviewed/GO: pytest observer and shadow recipe, Playwright observer, Vitest adapter slice, ownership, one-hop/static/renderer/wrapper/pipe advisory chain, Reader SSR narrow `PARTIAL_PROBE`, ledger narrow dev-only, R3/R4 pure policy, §34 advisory GO on the exact 675/215-line split test files, §37 advisory GO on the 377/695-line loader suffix bytes (396 selection tests), producer design GO at design scope only, `T_trust` rev 3 design. Held: real `C_SAFETY` HELD / NOT_READY, `T_trust` unmeasured, row A deferred/T0 at `204becaf…`, suffix agreement BLOCKED at the assembler. Not accepted/pending: DB plugin incident-aware re-review and D0. Blocked: ledger general use, activation, assembly, parity trials, geometry seed, real DB, quiet benchmarks, staged prep, any T_trust run, gate clearance and promotion.
- **Next action:** obtain owner gate-clear SHA, `gate_scope`, quiet slot and promotion decision; keep ledger narrow; close the one-hop single-read binding; obtain R3/R4 repaired implementation re-review before integration; finish D0 and the DB incident-aware re-review before any real run; record the promotion dossier bar and promote nothing.
- **PR:** none.
- **Merge commit:** none.

## Verification

Task-file-only checks, not gate evidence. The outputs below are from the final rerun on this revision, after the evidence edits:

```bash
uv run harness/bin/harness.py scrub
# scrub clean, rc 0

env -u TMPDIR harness-local/agent-workflow/memguard.sh 1500 180 uv run pytest \
  harness/tests/test_definition_gate.py -q -p no:randomly
# 7 passed in ~1 s; MEMGUARD peak ~45 MB, exit 0, rc 0

env -u TMPDIR harness-local/agent-workflow/memguard.sh 1500 180 \
  uv run harness/bin/harness.py check
# rc 0; pre-existing Definition-predates-rule warnings, seam touches from other lanes and recall reminder only; MEMGUARD peak ~18 MB, exit 0

git diff --check -- harness/tasks/active/TASK-DK0429-profile-trustworthy-test-feedback.md
# rc 0; no whitespace errors
```

These checks examined the task file only. Not run: `make verify-fast`, `make verify-full`, full backend/frontend suites, real-corpus review tests, Playwright, Docker boot and OpenAPI drift. Scoped evidence does not replace the merge gate.
