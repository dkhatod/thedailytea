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
updated: "2026-11-27"
---

## Goal

Identify measured opportunities to reduce test feedback time without weakening behavior coverage.

## Non-goals

Do not remove tests or change gates without owner approval. Do not touch files owned by other agents.

## Definition
- **Assumptions and readings:** Read root and backend/frontend instructions, ambition, ponytail, evidence discipline, and test pruning skills. Interpret all suites as inventory plus bounded profiling, not permission to run a disruptive full baseline. The owner approved an untracked pytest observer pilot, a cheap private-day classification oracle, and a two-minute trusted affected lane. Merge gates and test selection stay unchanged. The observer preserves nonzero child codes and returns 2 when a zero-child run lacks trustworthy observation. The long-term evidence model is runner-inclusive: pytest and harness tests, Vitest, Playwright, static/type/boundary checks, OpenAPI drift, harness seam/docs checks, Docker boot, and dependency audits each retain a distinct evidence lane. Pytest is the first implementation substrate, not the scope boundary; advisory selection never replaces mandatory merge or CI gates.
- **Questions asked:** The owner explicitly requires approval before deletions or gate changes and coordination before expensive baselines. On 2026-11-27 the owner chose the pytest observer pilot, the cheap classification oracle, and the two-minute success bar. The owner then approved keeping the observer local, adding a one-command shadow recipe, and using it on the next needed pytest runs before any tracked promotion. The owner next authorized the cross-runner evidence rung: four read-only probes for Playwright visibility, browser falsifiers, recipe seed audit, and staged-preparation trial design. The owner then authorized the untracked Playwright adapter plus dev-only falsifier kit, including one cheap data-URL Chromium control. The owner expressed direction to implement evidence-bound adaptive selection after its architecture probe; the first slice remains shadow-only and subject to design review. The owner approved the R1/R2 shadow `select plan` slice with a small contract map, structured reasons, binding refusal, and broad fallback.
- **Beyond the ask:** Shorten edit-to-trusted-feedback time and free capacity for concurrent work. Agents implement with TDD and double-check their work, but the current workflow's full-suite habit makes testing time the bottleneck. Preserve independent consumer checks and the merge gate. Make interrupted and incomplete runs explain themselves without a misleading green summary. Explore a small concept graph only if it improves affected-test decisions over the existing contract index without weakening broad fallback.
- **Raw material:** Start with gate recipes, CI workflows, selected test IDs, native reports, worker events, and fixture build counts. The four completed design probes are under `harness-local/agent-workflow/evidence/testing-visibility-design/`.
- **Method and tools:** Identify the stage and worker that determine elapsed time. Track worker CPU separately. Batch clear reductions in repeated work. Use matched trials for uncertain tradeoffs. Use native reporters, a stdlib-only observer, discovery reconciliation, and atomic summary publication.
- **Independent proof:** Native reports must show unchanged required coverage and an elapsed-time or resource improvement under stated conditions. A focused run does not prove a whole-gate gain. The observer must reject stale, malformed, interrupted, duplicated, and incomplete evidence. A proposed selector must detect known regressions before it can be trusted to recommend checks.
- **Rewritten ask:** Build an untracked pytest observer pilot that publishes bound run evidence and passes forced-kill, early-stop, stale-report, malformed-event, and multiworker falsifiers. Then add a cheap private-day classification oracle for the local lane while retaining the deep real-day test in the full gate. Target two minutes for common backend/unit affected checks with zero missed seeded regressions. Next, design cross-runner evidence for Playwright without a heavy run or tracked change.

## Budget
- Observer lane: `memguard.sh 2000 180` for synthetic falsifiers and one four-ID real selection; no full suite or gate.
- Classification lane: `memguard.sh 2000 180` for the cheap oracle, valid control, and isolated mutation; no real-corpus composition.
- No new project dependency, CI change, or full-gate run in this pilot.
- Cross-runner evidence rung: four read-only probes; no browser execution, tracked change, or heavy run until the DK0481 candidate is ready.
- Playwright implementation rung: untracked adapter plus dev-only fixture kit; one cheap Chromium data-URL control is allowed. No real candidate, corpus, tracked change, dependency, or gate run.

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
1. Write failing consumer tests for the observer: clean run, early stop, forced kill, stale binding, malformed events, and two workers sharing a phase name.
2. Implement the untracked stdlib-only pytest observer and atomic summary reader. Keep native reports authoritative, preserve nonzero child exit codes, and return observer error 2 for a zero-child run without trustworthy evidence.
3. Run the observer and adversarial falsifiers, then one four-ID real selection in an isolated worktree. Record overhead, coverage accounting, and limits.
4. Add a cheap private-day classification test with a small valid fixture. Keep the existing deep real-day test unchanged. Because this characterizes existing behavior, prove it with an isolated wrong-private mutation rather than inventing production code to force a red.
5. Prove the cheap oracle rejects a wrong private marker and that the deep test still protects real-corpus behavior. Run the affected backend batch under the observer.
6. Review the combined evidence, update the design, and choose whether to promote the pilot or revise it. Do not change Makefile, CI, or default gates in this task.
7. Design Playwright native/outer evidence, browser falsifiers, retained-seed recipe auditing, and one staged-preparation trial protocol. Keep this rung read-only until the gate candidate is ready.
8. Implement the untracked Playwright adapter and dev-only falsifier kit. Preserve the 23 pytest observer tests, run the 11 Playwright falsifiers, and record consumer-visible evidence before any real candidate run.
9. Adapt the proved review-fixture reuse into the current test file without changing deep real-corpus tests. Keep the independence mutation and fresh-build/patched-compose controls.
10. Treat evidence-bound adaptive selection as the roadmap's orchestration spine. Every runner adapter supplies native evidence and collection manifests to the same concept graph; the planner emits typed lanes and structured reasons with broad fallback. Implement only a shadow `select plan` slice after the design is reviewed; do not make it a gate or authority.
11. Implement the approved R1/R2 shadow planner and 10–20-entry contract map. Reconcile current collection/importer bindings, emit advisory plans with structured reasons, and prove broad fallback plus stale/missing-ID refusal. Do not add R3/R4 or execution authority.
12. Map the remaining verification lanes onto the same evidence ladder after Playwright proof: frontend Vitest via native/JUnit evidence, static/type/boundary checks as non-test signals, OpenAPI/client drift as contract evidence, harness seam/docs checks as workflow evidence, and Docker boot/dependency audits as CI-only integration evidence. Keep every lane reason-coded and preserve mandatory gates.
13. Sequence the remaining work as Playwright acceptance, minimal Vitest adapter, static/type/boundary lane model, then R3/R4 multi-lane shadow planning. Prove parity on backend API changes first, frontend component changes second, and composition/browser behavior third. Trial staged preparation before persistent result caching; ask the owner before adding caches, dependencies, or gate changes.
14. Scout a minimal concept-graph model against the actual agent TDD workflow and full-suite bottleneck. Manager decision: evolve the existing small contract index into a graph-ready node/edge schema, but implement only one-hop affected-consumer lookup first. Add multi-hop graph traversal only if the scout or seeded comparison shows it catches a real consumer miss, reduces broad decline, or improves planning enough to justify staleness and maintenance cost. Preserve mandatory broad gates.
15. Keep parallel optimization routes active: reduce fixture/DB preparation cost, stratify fast/affected/full feedback, profile and reorder slow tests, improve cheap oracles and hermetic isolation, then evaluate duration sharding and content-bound result caching. Selection is one lever; no route may weaken mandatory gates or delete tests without owner approval.

## Progress
- 2026-11-19: Inventoried all suites and profiled three bounded samples. The owner approved full baselines after agents become idle and after coordination. Existing Playwright artifacts must not be overwritten. A frontend snapshot needs approximately 250–500 MiB plus new test artifacts; this is an estimate, not a measured run. Tests hardcode ports 4173 and 4180, so an isolated copy needs temporary port-only substitutions and routing verification. PostgreSQL 17 image is present; use a new isolated container and verify its database target.
- 2026-11-20: Profiled two fixture-bundle assertions and the real-private-day index assertion separately, while independent agents ran. Fixture tests each took under one second; the real-private-day test took 85.58 seconds because `build_bundles()` composes all available real days with an explicit style. The CLI write test also calls the full builder; inspect duplication and consumer coverage before changing it. The measurements are samples under concurrent load, not a suite-wide baseline or a before/after speedup. Avoid speculative fixture caching.

- 2026-11-26: Owner asked for native timing artifacts alongside useful test runs. The Reader full gate measured 48:57.70 fast pytest and 10:27.29 slow pytest; no per-case data was collected. Started a separate Reader frontend diagnostic with native reporters. Log the next targeted composition repros with pytest phase durations and stage-specific JUnit. Do not rerun an unchanged gate just to collect timings.

- 2026-11-26: Native JSON captured all frontend case records from the frozen Reader diagnostic. Vitest reported 10.47 s and 1,536 passes. Playwright reported 598.604 s at two workers, 430 passes and 72 unexpected. Investigate the 180 s curated-review `beforeAll` first: its affected attempt recorded 0 ms and 19 cases did not run, so ranking only case durations misses the most conspicuous setup cost. Weather used 55.116 s of aggregate browser attempt time, not elapsed wall time. Reuse the reports before scheduling another baseline.

- 2026-11-26: Owner requested a visibility pipeline, not just timings. Pilot the review builder and readiness lanes with independently identified stage/phase events, process samples, native reports, and explicit interruption evidence. Compare only matched inputs. Test an interrupted child and interleaved worker events before suggesting a shared adapter or CI change.

- 2026-11-27: Owner is open to pruning obsolete coverage. Audit the review/composition cluster first. Bind each proposed deletion or move to an independent regression check or a confirmed retired behavior. Measure repeated setup separately from assertion cost. Keep the selected-setup repair and any gate or coverage change in separate reviews.

- 2026-11-27: Owner prioritized verification before resuming composition. Run independent read-only critical-path and coverage audits. Compare shared fixture setup, test layering, retirement and worker scheduling. Choose one bounded paired trial with unchanged behavior coverage before changing default gates.

- 2026-11-27: Coverage audit found ten fixture builds in one backend review file. Treat in-run fixture sharing as a candidate, not measured savings. Real-bundle caching is per process; enumerate all call sites and measure worker locality before proposing grouping. Keep browser rendering, parity, refusal, and legacy fallback coverage. Consider splitting private-index classification from deep real-day membership only if the command and corpus-absent behavior stay covered.

- 2026-11-27: Critical-path audit confirmed fast pytest dominates the retained gates (33:25–48:58), but worker count, DB and coverage differ across those runs. Reject a two-full-stage worker benchmark for now. Run a bounded fixed-worker corpus-locality trial on the same selected nodes, measuring cache fills and elapsed wall separately. Record full-stage timings on the next needed gate, not a telemetry-only rerun.

- 2026-11-27: Owner approved implementing obvious, low-risk savings without per-change timing A/B. Keep targeted correctness checks. Reserve attribution experiments for uncertain changes. Started one-file fixed review-fixture reuse in isolation; preserve fresh builder and mutation-sensitive tests. No full-gate savings claim.

- 2026-11-27: Matched three-node, two-worker locality trial reduced cache fills from two to one and worker CPU by 343.25 s. Wall was 340.088 s versus 336.152 s, inside observed spread. All three cases passed in both valid arms. Keep the default scheduler; do not repeat the slice. See the baseline index for excluded controls and raw evidence.

- 2026-11-27: Reviewed the isolated one-file fixture reuse diff and matched all 13 affected IDs to native JUnit; all passed. Seven fixed-fixture consumers use independent copies. The intentional fresh-build check and both patched-composer cases still build. No full-gate timing claim. The full-file guard and the pristine private-days diagnostic are preserved separately. Candidate is unmerged. Evidence: `harness-local/agent-workflow/evidence/review-fixture-reuse/`.
- 2026-11-27: Four independent HY4 design probes completed: native reporting, critical path, selection/coverage, and agent interface. They converge on native outcome reports plus a thin local observer, shadow-only affected recipes, and setup-first optimization. No probe ran a suite or changed tracked files.
- 2026-11-27: Owner approved the pytest observer pilot, the cheap private-day classification oracle, and a two-minute trusted affected lane. The observer stays untracked during the pilot. The deep real-day test and all merge gates remain in place.
- 2026-11-27: Cheap classification oracle landed as one test-only change. The new synthetic-real path passed in 1.23 s cold; an isolated `private: False` mutation failed at the intended assertion. The deep real-day test is unchanged. Evidence: `harness-local/agent-workflow/evidence/testing-classification-oracle/RESULT.md`.
- 2026-11-27: Ephemeral library probes found pytest-json-report 1.5.0 compatible with pytest 9.1.1 and useful for phase durations, but it lacks not-run IDs and open-phase identity. py-spy is available through uvx but requires root to attach on this macOS host. Playwright Trace Viewer is already available. No dependency added. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-design/library-evaluation.md`.
- 2026-11-27: Shadow recipe design selected four exact fixture/index IDs for the two-minute local lane, retained the deep real-day test in the full gate, and placed memguard inside the observed command. Product classification ignores harness task/evidence bookkeeping. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-design/recipe-shadow.md`.
- 2026-11-27: Observer pilot passed 13 consumer falsifiers and one real selection, but adversarial static review found five false-green/privacy risks: missing published-summary requirement, JUnit key collisions, run-time staleness disagreement, stale Markdown, and relative parent-path leakage. Acceptance is held until those findings are fixed and retested.
- 2026-11-27: Deeper pytest-json-report review recommends no integration: it duplicates completed-phase data but cannot replace discovery, open-phase, publication, or redaction responsibilities. Keep it ephemeral; no dependency or lock change. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-design/json-report-integration-plan.md`.
- 2026-11-27: Observer hardening fixed all five adversarial findings. Final manager run passed 23/23 consumer and adversarial tests. The immutable pre-fix snapshot failed all five adversarial falsifiers for the intended reasons. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-observer/manager-final-tests.txt` and `adversarial-run/RESULT.md`.
- 2026-11-27: Isolated four-ID integration passed: plain 6.03 s wall; observed 6.32 s wall; 4 discovered, 4 accounted, 0 not-run, 0 unknown, verdict green. The 0.29 s difference is one sample, not an overhead benchmark. Manager reran the wrong-private mutation: valid control passed; mutation failed at `assert False is True`. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-pilot/` and `testing-classification-oracle/manager-mutation.txt`.
- 2026-11-27: Owner approved keeping the observer local. Added `harness-local/test-visibility/private-index`, a shadow-only four-ID recipe with memguard inside the observed command. Its first run was green at 6.233 s with 4/4 accounted. No tracked promotion or dependency change.
- 2026-11-27: Owner authorized the cross-runner evidence rung. Four read-only HY4 probes will map Playwright evidence, design browser falsifiers, audit recipes against retained seeds, and define a staged-preparation trial. No browser or heavy run is authorized yet.
- 2026-11-27: Offline seed audit found two recipe graduation blockers: the four-ID lane misses the retained fixture-copy mutation, and native browser green misses the post-run Vite leak without an external port/process oracle. Old 13/14-ID baselines are stale; the current file has 17 functions / 19 cases. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/recipe-seed-audit.md`.
- 2026-11-27: Captured a current 19-ID collection manifest for `test_curated_dev_review.py`, bound to SHA `b1553e68` and test-file hash `e1c6a3cd473b`. Collection only; no tests executed. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/current-review-collection.json`.
- 2026-11-27: Captured a current advisory static importer map: 2,433 `app.*` import records across 233 modules, bound to SHA and a backend-tests hash. It does not see fixtures, string patches, entry points, plugins, runtime imports, or transitive imports; ambiguity still falls broad. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/current-importer-map.json`.
- 2026-11-27: Staged-preparation trial protocol is complete. It measures whole cold operation, requires exact three-ID/data identity, changed/corrupt/stale refusals, a composer mutation, and external cleanup checks. Go requires at least 40% cold wall reduction beyond spread; expected result is no-go if staging only moves the same compose outside pytest. Do not run while DK0481 holds the gate or another heavy lane is active. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/staged-prep-trial.md`.
- 2026-11-27: Playwright falsifier design covers 11 consumer-visible cases: 0 ms setup timeout, not-run discovery, retries, duplicate titles, stale binding, malformed reports, interruption, webServer/global setup, post-green process leak, trace status, and redaction. Ten need no browser; one uses a data-URL Chromium case. No fixture or command ran. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/falsifiers.md`.
- 2026-11-27: Reconciled Playwright contract approved additive `flaky`/`interrupted`/`setup_rows`, runner-owned two-stage discovery bound through `--input discovery=...`, and explicit `--runner playwright` plus `--playwright-mode discovery|execute`. First implementation slice is untracked adapter plus dev-only falsifier kit; real candidate surface remains deferred. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/DESIGN.md`.
- 2026-11-27: Owner authorized implementing the untracked Playwright adapter and dev-only falsifier kit. Two disjoint lanes will build the adapter and fixtures; one cheap Chromium data-URL control is allowed. No real candidate, corpus, tracked change, dependency, or gate run.
- 2026-11-27: Froze the pytest observer as an immutable pre-Playwright snapshot for red baselines. Adapter and fixture lanes are now running in parallel; the fixture tests default to the live observer and honor `TDT_OBSERVER`.
- 2026-11-27: Keeping all four HY4 slots productive: while Playwright adapter/fixture lanes run, two read-only pytest scouts are ranking the next safe optimization and auditing observer scalability for a 3,000+ test gate. No heavy run or tracked edit.
- 2026-11-27: Pytest scouts found the next large leverage in full-corpus compose and recommended implementing the already-proved fixture-bundle reuse now. Observer scale audit found repeated event parsing and xdist discovery amplification as the main long-gate risks. Evidence: `harness-local/agent-workflow/evidence/pytest-next/`.
- 2026-11-27: Current review fixture reuse landed with a module-scoped snapshot and deepcopy readers. Shared-snapshot mutation failed; 14 affected IDs passed in 4.48 s with one 1.28 s fixture setup. Deep real-corpus tests were not run or changed. Evidence: `harness-local/agent-workflow/evidence/pytest-next/current-fixture-reuse-RESULT.md`.
- 2026-11-27: Bounded collection profile measured 3.10 s normal wall for 3,607 selected fast cases, about 0.1% of the retained fast stage. Collection/import cost is dropped as an optimization target; no lazy production import is justified. The importtime stream did not expose project imports, and the +2 versus retained 3,605 is under reconciliation. Evidence: `harness-local/agent-workflow/evidence/pytest-next/collection-profile.md`.
- 2026-11-27: Current fast inventory reconciled to 3,607 unique selected IDs, zero duplicates, sorted-ID hash `1c191dc54bb6`. The +2 versus the retained 3,605 count matches the synthetic-real and fixture-copy tests added here; the old 3,605 ID list is absent, so this is an inference rather than a full set difference. Evidence: `harness-local/agent-workflow/evidence/pytest-next/current-fast-inventory.json`.
- 2026-11-27: Started a read-only evidence-bound adaptive selection probe while the three Playwright/collection lanes continue. It will design concept/signal/reason/confidence rules on top of R1-R5, not a custom dependency graph.
- 2026-11-27: Adaptive selection design is complete. Recommended first slice is untracked `select plan` plus a 10–20-entry contract map, R1/R2 exact-ID emission, structured reasons, binding refusal, and broad fallback. No new consumer or authority is promoted. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/DESIGN.md`.
- 2026-11-27: Owner approved the R1/R2 shadow planner. Selection implementation will use new `select` plus `harness-local/test-selection/**`, disjoint from the adapter lane's observer files.
- 2026-11-27: R1/R2 shadow planner is implemented with 28 passing tests. Valid signals emit T1 advisory four-ID plans; broad/unknown/stale cases emit T0. The live plan correctly refuses stale 19-ID/test hashes. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/selector-RESULT.md`.
- 2026-11-27: Independent selector review found unbound-symbol crash, bogus consumer-ID T1, untracked-path false broad/leak, HEAD-only importer binding, and path-boundary defects. Fix lane is running before any R3/R4 activation. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/selector-review.md`.
- 2026-11-27: Selector fixes are complete: 42 tests pass, all five review defects have falsifiers, and the live plan remains T0 on the mid-edit tree with no non-product reason paths or execution path. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/selector-fixes-RESULT.md`.
- 2026-11-27: Independent fixed-selector review passed 42/42 and six extra falsifiers. One conservative residual remains: unrelated untracked files under product roots force T0 and enter reason params. Acceptance holds broad until an explicit ownership authority is designed. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/selector-fixes-review.md`.
- 2026-11-27: Ownership design recommends an explicit untracked `--ownership PATH` manifest, subtractive foreign-path filtering, exact candidate/untracked-set binding, and broad-on-unknown. Manager ruled foreign shared/DB/generated/active-contract paths are conflicts and the manager captures the manifest per candidate. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/ownership-design.md`.
- 2026-11-27: Explicit ownership implementation passed 75/75, but independent review returned NO-GO: in-repo manifests self-invalidate candidate hashes, foreign paths can leak through importer reasons, zero-count ownership reasons are omitted, and deep JSON raises recursion. Manager ruled manifests must live outside the repo or under excluded runs; red-first fixes are running. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/ownership-review.md`.
- 2026-11-27: Selector manifests refreshed and rebound to checkpoint `82b1c9a1`: 20 unique review IDs, 2,433 importer records, candidate `ffc211bb…`, no drift, all self-checks clean. Strict binding is current until the next tracked checkpoint. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/selector-manifest-rebind-RESULT.md`.
- 2026-11-27: Graph scout recommends keeping the flat contract index as authority, spiking only a one-hop graph-ready typed schema, and deferring multi-hop until a retained seed proves a ≥2-hop miss or material gain. Manager authorized the bounded untracked spike after ownership re-review. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/graph-scout.md`.
- 2026-11-27: Vitest contract design recommends the minimal adapter before static-lane modeling. Manager approved built-in list/JSON/JUnit only, additive Vitest counts, conjunctive lane precedence, conservative orphan/retry refusal, and dev-only guard ceilings. Implementation waits for observer remediation. Evidence: `harness-local/agent-workflow/evidence/testing-visibility-design/vitest-contract.md`.
- 2026-11-27: Adapter remediation plan now covers duplicate outcome rows, stable-vs-execution config binding, space-form flags, global.error diagnostics, IPv4/IPv6 + lsof ownership, phase/reason allowlisting, render counts, setup matching, and trace digests. Implementation remains held until the live run stops. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/adapter-remediation.md`.
- 2026-11-27: First live fixture run failed 22/22 before falsifier assertions due to fixture path/helper/CURRENT/selector defects. Adapter static 16/16 and pytest regressions 23/23 remained green. Fixture-only remediation is now running against the frozen adapter. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/live-falsifiers-RESULT.md`.
- 2026-11-27: Fixture remediation fixed all ten fixture defects. Full kit now passes 20/22 against the frozen adapter; the two remaining failures are adapter-owned retry binding and trace staleness/path handling. Adapter+observer regressions pass 39/39. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/fixture-fixes-RESULT.md`.
- 2026-11-27: Remediation review added five acceptance blockers: reproducible BASE/FINAL red-green snapshots, renderer versioning for old runs, phase/reason allowlisting, observer-owned port-holder validation with fail-closed cleanup, and one asserted setup-timeout reason code. Publication writes must precede digest or remain excluded diagnostics. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/remediation-review.md`.
- 2026-11-27: Renderer/publication design keeps schema 1, freezes v1, adds v2 diagnostics, removes Markdown self-healing, defines exact write/digest order, and specifies BASE/FINAL proof. Observer implementation remains held until fixture fixes finish. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/publication-renderer-design.md`.
- 2026-11-27: Observer fix-brief review returned no-go as written: impossible discovery green control, static-holder ownership mismatch, unpinned per-fix test bytes, ineffective replay digest mutant, and under-specified renderer/phase redaction. Documentation revision is running; no observer code has changed. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/observer-fix-brief-review.md`.
- 2026-11-27: Independent fixture-fix review reproduced 20/22 and 39/39 regressions. No new fixture defect was confirmed. The two remaining failures are adapter defects: effective retries must bind from project config, and trace staleness must compare bound attachment digests rather than a sidecar. Retry must require `red`, and trace-absent needs a resolvable-path control. Observer remediation is now authorized on the released files. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/fixture-fixes-review.md`.
- 2026-11-27: Revised observer brief closes all five no-go findings and is conditional GO after BASE freeze/no live run. Ownership implementation and selector manifest refresh are running; observer edits remain held until the independent fixture run finishes.
- 2026-11-27: R3/R4 shadow design is complete and additive. Independent review found five unbound preconditions: adapter acceptance, edition-API per-file IDs, candidate-bound drift/DB evidence, missing EVIDENCE_INVALID/PARITY_MISMATCH declines, and selector file ownership/consumer existence. Manager accepted all five as T2 blockers; R3/R4 remains T0/T1 shadow-only. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/r3-r4-review.md`.
- 2026-11-27: R3 evidence design defines six manifests (candidate, per-file IDs, drift, DB, Playwright accounting, ports) and prohibits self-certifying refs. Edition API collect-only found 19 IDs; the retained fast candidate hash is stale, so fresh per-candidate binding is required. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/r3-evidence-manifest.md`.
- 2026-11-27: First edition-API M1 attempt correctly recorded zero native IDs because `-m "not slow"` deselected all 19 slow-marked tests. An unfiltered collect-only repair is running; G3 still requires slow+Postgres execution evidence.
- 2026-11-27: R3 M1/M0 repair bound 19 native edition-API IDs with zero duplicates and 17/17 self-checks. Candidate drift during materialization is explicitly recorded, so the manifests are point-in-time evidence; G3 slow+Postgres execution remains open. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/edition-api-collection.json`.
- 2026-11-27: Independent R3 review confirmed the JSON bindings and found four prose defects: candidate-vs-test SHA labeling, stale probe values, incomplete status line, and binding-ID environment provenance. Prose-only repair is running; JSON artifacts remain unchanged. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/r3-manifest-review.md`.
- 2026-11-27: Playwright dev-only fixture kit is complete: 11 falsifiers / 22 pytest cases, all expected-red against the immutable pre-adapter snapshot. Browserless sanity and one data-URL Chromium trace control passed; live-adapter verification awaits adapter completion. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/fixture-RESULT.md`.
- 2026-11-27: Untracked Playwright adapter is implemented: 16 adapter tests and 23 pytest observer regressions pass. It supports explicit runner/mode, strict port checks, bound discovery, JSON/JUnit reconciliation, retries, setup rows, global errors, trace diagnostics, and redaction. Live 11-falsifier verification is now running. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/adapter-RESULT.md`.
- 2026-11-27: Independent fixture review found acceptance-blocking defects: required bin helpers are not copied into fixture repos, tampered Markdown self-heals on a second read, and trace staleness depends on a fabricated sidecar rather than a bound digest. It also found an unused redaction mutant, a PID-reuse cleanup race, and weaker timing/hook claims. Acceptance is held pending remediation. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/fixture-review.md`.
- 2026-11-27: Independent adapter review found duplicate-outcome-row loss, over-strict discovery config equality, unparsed space-form flags, lost global-error diagnostics, and loopback-only port checks. Manager ruled discovery binds stable selection identity; workers/retries/reporters/trace/timeouts bind from execution, and repeatEach != 1 remains unsupported. Evidence: `harness-local/agent-workflow/evidence/playwright-visibility/adapter-review.md`.
- 2026-11-27: R3 prose repair passed independent consistency review; all four corrected statements match the JSON/log artifacts. JSON bindings remain unchanged and G3 remains open. Evidence: `harness-local/agent-workflow/evidence/adaptive-selection/r3-prose-review.md`.
- 2026-11-27: Checkpoint commit `148d3a61` added the current fast curated-review oracles and fixture reuse. Fresh scoped verification passed 14/14 in 4.42 s; Ruff, format, Pyrefly, and diff checks are clean. Evidence: `harness-local/agent-workflow/evidence/pytest-next/checkpoint-14.txt`.

## Recall
### 2026-11-19T22:10:53+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-27T04:28:26+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/verification-baselines.md`: shared index of reviewed timing and coverage baselines, comparison limits, and raw artifact links.
- `harness-local/agent-workflow/test-timing-baseline.md`: local collection format, critical-path analysis, and comparability rules.
- `harness-local/inbox/oaknova.md`: `2026-11-27T02:10Z — VerificationCoverageAudit` (contract ledger and proposed falsifiers) and `2026-11-27T02:12Z — VerifyCriticalPathAudit` (retained stage comparison and options).
- `../thedailytea-wt/reader-final-gate/harness-local/agent-workflow/evidence/reader-frontend-timing/2026-11-26/`: first native JSON reports and exact commands.
- Collection inventories in /tmp/tdt-{fast,slow}-inventory.txt, /tmp/tdt-vitest-inventory.json, and /tmp/tdt-playwright-inventory.txt.
- `harness-local/agent-workflow/evidence/testing-visibility-design/native-reporting.md`
- `harness-local/agent-workflow/evidence/testing-visibility-design/critical-path.md`
- `harness-local/agent-workflow/evidence/testing-visibility-design/selection-and-coverage.md`
- `harness-local/agent-workflow/evidence/testing-visibility-design/agent-interface.md`
- `harness-local/agent-workflow/evidence/testing-visibility-design/DESIGN.md`: owner-approved pilot architecture, verdict rules, falsifiers, and rollout.
- `harness-local/agent-workflow/evidence/testing-classification-oracle/RESULT.md`: cheap-oracle timing, valid control, isolated mutation, lint, and limits.
- `harness-local/agent-workflow/evidence/testing-visibility-design/library-evaluation.md`: ephemeral pytest-json-report/xdist probe and profiler/reporting recommendations.
- `harness-local/agent-workflow/evidence/testing-visibility-design/recipe-shadow.md`: exact four-ID local recipe, browser/API lane, broad fallback, seeds, and graduation criteria.
- `harness-local/agent-workflow/evidence/testing-visibility-design/json-report-integration-plan.md`: capability matrix, no-integration decision, conditional diff, rollback, and falsifiers.
- `harness-local/agent-workflow/evidence/testing-visibility-observer/RESULT.md`: final 18-falsifier hardened pilot and bounded real selection.
- `harness-local/agent-workflow/evidence/testing-visibility-observer/adversarial-review.md`: five confirmed static defects that drove hardening.
- `harness-local/agent-workflow/evidence/testing-visibility-observer/test_adversarial.py`: five immutable-snapshot falsifiers; all pass against the hardened observer.
- `harness-local/agent-workflow/evidence/testing-visibility-observer/manager-final-tests.txt`: independent 23/23 final run.
- `harness-local/agent-workflow/evidence/testing-visibility-observer/adversarial-run/RESULT.md`: five intended pre-fix failures against the immutable snapshot.
- `harness-local/test-visibility/private-index`: owner-approved local shadow recipe; first run recorded in `testing-visibility-pilot/private-index-recipe.txt`.
- `harness-local/agent-workflow/evidence/testing-visibility-pilot/RESULT.md`: manager verdict, 23/23 tests, isolated four-ID timing, library decision, and limits.
- `harness-local/agent-workflow/evidence/playwright-visibility/ACCEPTANCE.md`: cross-runner design acceptance checklist.
- `harness-local/agent-workflow/evidence/playwright-visibility/recipe-seed-audit.md`: retained seed mapping, stale baselines, fixture-copy and Vite-leak graduation blockers.
- `harness-local/agent-workflow/evidence/playwright-visibility/current-review-collection.json`: current 20-ID manifest bound to checkpoint `82b1c9a1`; collection only.
- `harness-local/agent-workflow/evidence/playwright-visibility/selector-manifest-rebind-RESULT.md`: stable candidate/test/tree hashes, 20 IDs, 2,433 records, and strict-current binding.
- `harness-local/agent-workflow/evidence/playwright-visibility/current-importer-map.json`: advisory AST import map with explicit blind spots and tree hash.
- `harness-local/agent-workflow/evidence/playwright-visibility/staged-prep-trial.md`: one bounded paired protocol with whole-operation timing, data-identity and operational controls, go/no-go thresholds, and explicit no-run conditions.
- `harness-local/agent-workflow/evidence/playwright-visibility/DESIGN.md`: manager rulings, explicit CLI, authority split, unit/state rules, verdict, first implementation slice, and deferred work.
- `harness-local/agent-workflow/evidence/playwright-visibility/pre-adapter-snapshot.sha256`: immutable pre-Playwright observer hashes for red baselines.
- `harness-local/agent-workflow/evidence/pytest-next/RESULT.md`: ranked next pytest optimizations; fixture reuse is the immediate low-risk cut.
- `harness-local/agent-workflow/evidence/pytest-next/observer-scale.md`: inferred 3,605-case event/memory costs, six local fixes, and next-needed-gate trial thresholds.
- `harness-local/agent-workflow/evidence/pytest-next/current-fixture-reuse-RESULT.md`: current-file reuse red/green evidence and 14 exact affected IDs.
- `harness-local/agent-workflow/evidence/pytest-next/collection-profile.md`: 3.10 s collection measurement, importtime boundary, and decision to drop collection/import optimization.
- `harness-local/agent-workflow/evidence/pytest-next/current-fast-inventory.json`: 3,607 unique selected IDs, sorted/collection-order hashes, candidate/test-tree hashes, and comparison limits.
- `harness-local/agent-workflow/evidence/adaptive-selection/selector-RESULT.md`: 28 planner tests, live T0 stale-binding refusal, and limits.
- `harness-local/agent-workflow/evidence/adaptive-selection/selector-review.md`: five confirmed planner defects and unverified risks.
- `harness-local/agent-workflow/evidence/adaptive-selection/selector-fixes-RESULT.md`: 42 passing tests, five defect fixes, live T0 plan, and limits.
- `harness-local/agent-workflow/evidence/adaptive-selection/selector-fixes-review.md`: 42/42 plus six falsifiers; product-root untracked ownership residual and stale stored-plan warning.
- `harness-local/agent-workflow/evidence/adaptive-selection/ownership-design.md`: explicit manifest schema, subtractive filtering, binding/conflict/privacy rules, and manager rulings.
- `harness-local/agent-workflow/evidence/adaptive-selection/ownership-RESULT.md`: 75/75 ownership/legacy selector tests before adversarial review.
- `harness-local/agent-workflow/evidence/adaptive-selection/ownership-review.md`: NO-GO findings for manifest convergence, importer redaction, zero-count reason, and deep JSON.
- `harness-local/agent-workflow/evidence/adaptive-selection/graph-scout.md`: flat-index authority, one-hop spike, deferred multi-hop trigger, and full-suite bottleneck evidence.
- `harness-local/agent-workflow/evidence/testing-visibility-design/vitest-contract.md`: built-in reporter contract, conservative evidence envelope, falsifiers, and manager ruling.
- `harness-local/agent-workflow/evidence/playwright-visibility/live-falsifiers-RESULT.md`: 22 fixture-path failures, diagnostic classification, and preserved raw runs.
- `harness-local/agent-workflow/evidence/playwright-visibility/fixture-fixes-RESULT.md`: 9/9 sanity, 20/22 live kit, 39/39 regressions, and two adapter-owned failures.
- `harness-local/agent-workflow/evidence/playwright-visibility/remediation-review.md`: BASE/FINAL proof, renderer versioning, redaction, port ownership, setup reason, and publication-order blockers.
- `harness-local/agent-workflow/evidence/playwright-visibility/publication-renderer-design.md`: schema/renderer versions, exact publication/digest order, tamper persistence, global/trace diagnostics, and BASE/FINAL proof.
- `harness-local/agent-workflow/evidence/playwright-visibility/observer-fix-brief.md`: ordered observer-owned remediation with BASE/FINAL proof, renderer/publication rules, falsifiers, and rollback.
- `harness-local/agent-workflow/evidence/playwright-visibility/observer-fix-brief-review.md`: five no-go findings and conditional implementation criteria.
- `harness-local/agent-workflow/evidence/playwright-visibility/adapter-remediation.md`: ordered adapter fixes, falsifiers, acceptance impact, and rollback.
- `harness-local/agent-workflow/evidence/adaptive-selection/r3-r4-design.md`: additive R3/R4 contract-map/policy/test design, worked examples, and T2 seed criteria.
- `harness-local/agent-workflow/evidence/adaptive-selection/r3-evidence-manifest.md`: M0–M5 schemas, authorities, stale/self-certification refusals, and edition API example.
- `harness-local/agent-workflow/evidence/adaptive-selection/edition-api-collection.json`: 19 native edition-API IDs, hashes, point-in-time staleness, and G3 limits.
- `harness-local/agent-workflow/evidence/adaptive-selection/r3-manifest-review.md`: JSON recomputation passed; four prose defects and provenance limits.
- `harness-local/agent-workflow/evidence/adaptive-selection/r3-candidate-binding.json`: M0 candidate/command/binding evidence and staleness.
- `harness-local/agent-workflow/evidence/adaptive-selection/r3-r4-review.md`: five accepted T2 blockers and manager ownership/precondition rulings.
- `harness-local/agent-workflow/evidence/adaptive-selection/DESIGN.md`: concept/signal/reason/tier architecture, worked examples, falsifiers, and narrow first-slice recommendation.
- `harness-local/agent-workflow/evidence/playwright-visibility/fixture-RESULT.md`: 22 expected pre-adapter failures, fixture sanity, and Chromium trace control.
- `harness-local/agent-workflow/evidence/playwright-visibility/adapter-RESULT.md`: 16 adapter tests, 23 pytest regressions, implementation scope, and limits.
- `harness-local/agent-workflow/evidence/playwright-visibility/remediation-plan.md`: ordered observer/fixture fixes, acceptance impact, rollback, and verification sequence.
- `harness-local/agent-workflow/evidence/playwright-visibility/adapter-review.md`: duplicate-row, config-compatibility, flag-parsing, global-error, and port-oracle false-result paths.
- `harness-local/agent-workflow/evidence/playwright-visibility/fixture-review.md`: confirmed helper-copy, Markdown-tamper, trace-binding, redaction-mutant, and PID-reuse findings; acceptance held.
- `harness-local/agent-workflow/evidence/playwright-visibility/test_adversarial.py`: 11 Playwright consumer falsifiers / 22 pytest cases.
- `harness-local/agent-workflow/evidence/playwright-visibility/native-contract.md`: installed-source and retained-report contract analysis.
- `harness-local/agent-workflow/evidence/playwright-visibility/falsifiers.md`: 11 cheap Playwright consumer falsifiers with valid controls, command shapes, and browser requirements.
- `harness-local/agent-workflow/evidence/testing-visibility-pilot/`: isolated plain/observed four-ID run, summary JSON/Markdown, raw run directory, and harness test output.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Suite inventory is available. | `uv run pytest backend/tests harness/tests --collect-only -q -m "not slow" -p no:randomly` and `-m slow`; `npx vitest list --json`; `npx playwright test --list` | 3020 fast, 572 slow, 1344 Vitest, 511 Playwright cases | Execution or durations of full suites |
| Three bounded samples passed. | `uv run pytest harness/tests/test_definition_gate.py -q --durations=10 -p no:randomly`; `uv run pytest backend/tests/test_curated_facts_generic.py -q --durations=10 -p no:randomly`; `cd frontend && npm run test:unit -- --run src/routes/home/summary.test.ts --reporter=verbose` | 7 passed in 1.31s; 14 passed in 0.07s; 18 passed in 148ms reported Vitest duration | Other files, wall-clock baseline, or suite-wide slowest cases |
| A real-corpus index test is much slower than two fixture checks in this sample. | `uv run pytest backend/tests/test_curated_dev_review.py::test_the_private_days_are_marked_private_in_the_same_index -q --durations=1 -p no:randomly`; same invocation for `test_a_frame_states_its_box_its_pages_or_its_refusal` and `test_every_primitive_names_an_item_the_bundle_prints`. | 85.58s call versus 0.83s and 0.85s, respectively; all three passed. | Concurrent load, one observation each, no whole-suite ranking, and no evidence that any coverage can safely be removed. |
| A cheap synthetic-real oracle exercises the real index consumer and rejects a wrong privacy marker. | `test_a_synthetic_real_day_is_private_in_the_index` targeted cold run; isolated HEAD worktree changed `index_of` to `private: False`; `ruff check` and `ruff format --check`. | New test passed in 1.23 s call; valid fixture-only control passed; mutation failed at `assert False is True`; lint clean. | Full real-corpus file, browser marker mapping, other classification defects, and any gate speedup. |
| The hardened observer reports bound outcomes, accounts for all discovered work, and resists the tested false-green paths. | Final `test_observer.py` + `test_adversarial.py`; immutable pre-fix snapshot; isolated four-ID integration; static checks. | 23/23 passed; pre-fix snapshot failed all five adversarial falsifiers; observed lane green at 6.32 s with 4/4 accounted and 0 not-run/unknown. | Long-suite overhead, xdist retries, wrapper-SIGKILL publication, browser/Vitest adapters, CI/gate wiring, and any full-gate speedup. |
| Shadow recipes remain ungraduated because retained seeds expose missing selection and lifecycle evidence. | Offline `recipe-seed-audit.md` over retained browser/slow/observer artifacts and current test IDs; current `--collect-only` manifest; current AST importer map. | Private-classification mutation is selected; slow seeds fall broad; fixture-copy and Vite-leak seeds are missed; current collection is 20 IDs and a 2,433-record advisory importer map replaces stale/missing baselines. | No selector execution, matched narrow/broad arms, migrated-DB arm, dynamic-import coverage, or browser ID-accounting implementation. |
| A minimal Playwright evidence contract can distinguish setup, attempts, not-run work, retries, interruption, and cleanup without changing gates. | Installed Playwright 1.64 source, retained native reports, current observer contract, four design probes, 16 adapter tests, and 23 pytest regressions. | Adapter static suite passes 16/16 and pytest regressions 23/23; live fixture review found helper-copy, Markdown-tamper, trace-binding, redaction-mutant, and cleanup-race defects. | Live 11-falsifier acceptance, real candidate, cleanup verdict, timing result, full gate, and tracked promotion.
| Current review tests can share one immutable fixture build without sharing mutable reader state. | Deliberate shared-snapshot mutation; final 14-ID scoped run with native JUnit; ruff/format/Pyrefly. | Mutation failed at the independence assertion; 14 passed in 4.48 s with one 1.28 s setup; static checks clean. | Full file, real-corpus tests, full gate, suite-wide wall savings, DB/network, and production behavior. |
| Current fast selection contains 3,607 unique IDs and is bound to the working tree. | Guarded collect-only run; sorted/collection-order hashes; comparison with retained collect-normal log and test-path diff. | 3,607 unique IDs, zero duplicates; +2 matches the two added tests; candidate/test-tree hashes recorded. | Retained 3,605-ID list is absent, so historical set difference, deselected IDs, coverage, and gate behavior remain unproved. |
| The R1/R2 shadow planner emits advisory narrow plans and broad declines without executing tests. | 28 planner tests; live `select plan`; stale 19-ID/test-hash refusal. | Valid R1/R2 signals produce T1 four-ID plans; shared/DB/drift/dynamic/unknown/stale cases produce T0; live plan is T0 with structured reasons. | Current refreshed bindings, seed mutations, observer execution, narrow/broad parity, timing, and promotion. |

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
- Playwright live acceptance is held on fixture helper-copy, persistent Markdown tamper, trace digest binding, redaction mutant, cleanup-race, duplicate-outcome, config-compatibility, space-form flag, global-error, and port-family remediation. Recipe graduation also remains blocked on fixture-copy selection evidence, Playwright not-run accounting, and an external Vite port/process oracle. R3/R4 T2 is blocked on accepted Playwright proof, a current edition-API per-file manifest, candidate-bound drift/DB evidence, and non-self-certifying evidence refs; R3/R4 shadow planning may proceed at T0/T1 only. Ownership live use is blocked on four NO-GO fixes and re-review; manifests must be external or under excluded runs. The one-hop graph-ready spike waits for ownership re-review, and Vitest implementation waits for observer remediation. The stored `selector-current-plan.json` is stale and must not be cited as current evidence.
- The full gate remains intentionally held while other lanes edit and TASK-DK0481 retains its gate hold. Promotion of the untracked observer needs a separate owner decision and reviewed slice.

## Terminal Status
- **Current state:** IN_PROGRESS; pytest pilot and local recipe are verified and checkpointed. Playwright adapter/fixture evidence is at 20/22 with 39/39 regressions; observer remediation is active. Selector manifests are strictly current at 20 IDs and 2,433 importer records; ownership is NO-GO pending four fixes and re-review. Graph scouting supports a one-hop graph-ready spike after ownership review. Vitest design is approved and queued behind observer remediation. No tracked promotion, full gate, real candidate, OpenAPI, or Docker proof has occurred.
- **Next action:** Close ownership findings and re-review; complete Playwright 22/22; then start the bounded one-hop selector spike and minimal Vitest adapter in their released lanes. Rebind selector manifests after the next tracked checkpoint.
- **PR:** none.
- **Merge commit:** none.

## Verification

Passed on the final pilot revision:

```bash
# Observer contract plus independent adversarial falsifiers.
memguard.sh 2000 180 uv run pytest \
  harness-local/agent-workflow/evidence/testing-visibility-observer/test_observer.py \
  harness-local/agent-workflow/evidence/testing-visibility-observer/test_adversarial.py \
  -q -p no:randomly --confcutdir=harness-local/agent-workflow/evidence/testing-visibility-observer
# 23 passed in 19.65s, peak 46 MB, exit 0.

# Isolated four-ID integration.
harness-local/agent-workflow/evidence/testing-visibility-design/run-isolated-integration.sh
# plain: 4 passed, 6.03s wall; observed: green, 6.32s wall, 4/4 accounted.

# Harness and static checks.
memguard.sh 1500 180 uv run pytest harness/tests -q -p no:randomly  # 112 passed
uv run ruff check --select F,E9,I <pilot paths>                    # clean
uv run ruff format --check <pilot paths>                           # clean
uv run ruff check backend/tests/test_curated_dev_review.py          # clean
uv run ruff format --check backend/tests/test_curated_dev_review.py # clean
uv run pyrefly check backend/tests/test_curated_dev_review.py       # 0 errors
uv run python scripts/check_sizes.py                                # 0 problems
uv run harness/bin/harness.py scrub                                 # clean
git diff --check -- <two tracked task files>                        # clean
```

Not run: `make verify-fast`, `make verify-full`, full backend/frontend suites, real-corpus review tests, Playwright, Docker boot, and OpenAPI drift. The branch has unrelated active edits and TASK-DK0481 holds the gate. Scoped pilot evidence does not replace the merge gate.
