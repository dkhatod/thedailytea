# ADR-0108: Cadence is computed once per edit

- **Status:** accepted
- **Date:** 2026-11-28
- **Approved:** 2026-11-28 by Dhruv Khatod
- **Deciders:** Dhruv Khatod, OakNova
- **Related:** TASK-DK0483, TASK-DK0482, ADR-0088 a10 §6d, ADR-0096, `docs/archive/curated-edition-implementation-plan-2026-11.md`

## Context

The editor's `rarity` signal states a source's publishing interval. That interval is a fact about the edition's source pool, not about any one candidate item. The paper's longer memory may supply a better interval and takes precedence; when neither memory nor the pool can state a real interval, the signal stays silent rather than inventing one.

A gate run with a large synthetic pool exposed a design problem: the pool was re-derived during repeated scoring across several phases of one edit. The cost therefore grew with both the number of sources and the number of times candidates were scored. The long test exposed this, but the test itself is not the requirement. The requirement is that the design should not degrade into repeated whole-pool work when ordinary scoring needs one measured fact.

Scale is a design constraint to be handled by the architecture. A standing repository test that recreates a very large pool on every local gate is expensive and does not prove a correctness property that smaller adversarial cases cannot prove. The ordinary suite should prove invariants: every item is placed exactly once, shared sources remain distinct items, caps keep their remainder, reasons remain truthful, and no state leaks between cases. A redesign that changes the scaling model owns fresh scale evidence.

## Decision

**We will treat source cadence as a derived fact of one edit, not a derived fact of each score.**

- Compute the pool's cadence table once for an edit and make that table available to every scoring path in that edit.
- The derived table lives only for that edit. Do not persist it between edits, tests, processes, or editions.
- Do not add it to a contract schema or mutate the edition to store it. Pass it explicitly through the code paths that need it.
- Keep the existing precedence: paper memory first, then the pool-derived table, then silence.
- Keep the same reason kind, code, parameters, points, and ordering behavior. This is a performance and ownership change, not a change in editorial meaning.
- Treat the edit pool as fixed for the duration of the computation. Any future design that mutates the pool mid-edit must explicitly invalidate or recompute the table and must reopen this decision.
- Do not introduce a global cache, a background worker, or a new dependency. A cache without an explicit lifetime would recreate the cross-test and cross-edition state this decision avoids.

**We will replace the large standing load test with ordinary-size correctness coverage.**

- The replacement must include enough sources to exercise the desk cap and remainder path, at least two items sharing a source, and exact accounting of all input items.
- It must fail for a dropped item, a duplicated item, a lost remainder row, or a changed cap contract.
- Existing ordinary-size exact-once, desk-room, story, and reason tests remain in force. The load test is not their substitute.
- Scale evidence belongs in a separate harness or in the redesign that changes the scaling assumptions.

## Acceptance criteria

The change is accepted only when all of the following hold:

1. One edit performs one pool-cadence derivation, demonstrated by a red-first falsifier that fails on the old design and passes on the new one.
2. Representative corpus cuts keep the same placement partition, reason codes, reason parameters, and ordering behavior as the pre-change revision.
3. Ordinary-size tests prove exact-once placement, shared-source handling, cap remainder, and copy-on-read isolation.
4. Mutation checks show that dropping or duplicating an item fails the replacement test.
5. Native JUnit counts and observer summaries agree for scoped before/after runs under fixed command, worker, core-load, and selection conditions.
6. No new test is skipped, converted to expected failure, or weakened; no cap, threshold, or assertion is relaxed to make the suite faster.
7. A final `make verify-fast` gate passes only after the manager and owner accept the reduced suite shape.

## Consequences

### Positive

- Cadence cost becomes proportional to the pool once per edit, not once per candidate score.
- The derived fact has an explicit owner and lifetime.
- The ordinary test suite becomes faster without losing the correctness invariants.
- Future scaling work has a clear boundary: redesign the derivation, then prove scale separately.

### Negative

- Scoring paths must receive the derived table explicitly, adding narrow plumbing.
- Future features that need other pool-wide derived facts should follow the same pattern rather than reintroducing per-score scans.
- A redesign that invalidates the "pool is fixed during an edit" assumption needs a new decision and evidence.

### Neutral

- No schema version, reason code, output shape, public API, setting, dependency, CI job, or product configuration changes.
- The older product-document line naming a large standing test remains historical until a separate product-document decision supersedes it.

## Rollback

Revert the cadence derivation, scoring plumbing, and test replacement as one unit. Do not restore the large standing load test without also restoring the old design; that would reintroduce a slow test without the defect it was meant to expose. If only part of the change must be reverted, keep the side that preserves correctness and re-evaluate the other in a new task.

## Redesign triggers

Reopen this ADR if any of the following changes:

- how a source is identified or how its publication dates are interpreted;
- how paper memory overrides pool facts;
- when a pool may change during one edit;
- when and where candidates are scored;
- the meaning of the `rarity` signal or its reason;
- introduction of persistent caches, background computation, or a new derived pool fact.

A reopened decision must state how scale remains safe and what evidence proves it.

## Alternatives considered

- **Keep and shrink the large load test:** rejected; it preserves an expensive ritual and still hides the design defect.
- **Remove the load test without fixing cadence:** rejected; it removes the detector while leaving the O(N²) behavior.
- **Persist cadence in the edition contract:** rejected; derived data does not belong in a stored editorial contract without a separate schema decision.
- **Memoise cadence globally:** rejected; implicit lifetime creates stale cross-edition and cross-test state.
- **Move the load test to CI:** rejected; local `verify-fast` should be efficient, and CI is not the sole evidence source.
- **Compute cadence once per scoring phase:** rejected as weaker than once per edit; multiple phases would still repeat the same pool derivation.

## References

- Baseline observer run `20261128T010833-c56c6bb4f1`.
- Slow-case, timing-attribution, boundary, and requirement audits in `harness-local/agent-workflow/evidence/optimization/baseline-20261128T010833/`.
- Owner rulings in `harness-local/agent-workflow/TESTING-VISIBILITY-DECISIONS.md` §§59–63.
