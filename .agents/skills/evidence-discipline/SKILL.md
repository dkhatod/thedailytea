---
name: evidence-discipline
description: Expose weak assumptions and design independent, falsifiable evidence for non-trivial implementation, bug fixes, refactors, integrations, verification claims, or reviews. Scale the effort to the risk and the real consumer.
---

# Evidence discipline

Define what the real consumer must receive, not just what an intermediate component promises. Use the smallest evidence that can distinguish success from a plausible failure. For code changes, use this alongside TDD; for reviews, apply it without changing the system.

1. **Scope the behavior.** Trace a real input through each transformation to its consumer. Identify decision owners, boundary contracts and callers that can bypass them. State the expected outcome and an independent oracle, including identity, order, omissions, duplication, permissions and fallbacks where relevant.
2. **Design falsifiers.** Pick the nearest realistic failure and neighbouring cases it could hide: absent versus unknown inputs, mixed inputs, partial results, duplicates or stale evidence. Test the consuming path, not only a helper. Include a defect that must fail and a legitimate case that must pass.
3. **Check handoffs.** When one component decides and another acts, connect them in the evidence. Bind the decision to the actual entity and output the consumer receives. A plan, record, static scan or stored explanation does not by itself prove execution, consumption or user-visible behavior.
4. **Report the boundary of proof.** For a red-before claim, run the same falsifier against the actual base and final revisions, or label a mutation as a mutation. State the probe, revision and relevant environment, including concurrent edits, skipped tests and unrun suites. Say what remains unknown; do not call a proxy the outcome.

**Check the real goal separately from correctness.** A consistent record, passing test or valid output does not prove the result is useful, understandable, accessible or suitable for its audience. Use the actual consuming surface and an appropriate independent judge. For visual claims, inspect the rendered result; if you cannot, say so.

**Test the test.** For a gate or audit, show that a known defect fails and a valid case passes. Exercise absent, stale, malformed and ambiguous evidence, and interrupted execution; a failed check must not leave a misleading success artifact. State what a scan or sample cannot see. A reference, test-only use or exception is not proof of a real caller. When evidence cannot support a binary decision, report unknown rather than infer absence.

## The failure classes

Name the classes at risk **before** you write a test. A brief that says "write a falsifying test"
gets a test for the instance; a brief that names the class gets a test for the class. Reuse this
list; add a class only when a real defect fits none of them.

| # | class | fails when | the test that fails for it |
|---|---|---|---|
| 1 | **two authors** | two components can decide the same fact independently and disagree | supply conflicting inputs at the boundary; assert the documented authority wins consistently |
| 2 | **unbound claim** | a reported result can disagree with the artifact or input it claims to describe | change each side independently and assert the disagreement is detected |
| 3 | **plan not output** | a check inspects a plan or intermediate record rather than the actual result | remove the emitted result while preserving the plan; assert the consumer-level check fails |
| 4 | **witness writes intent** | a purported independent check derives its evidence from the claim it verifies | inject a wrong claim or measurement and check it against an independent source; permit explicit, tested feedback loops |
| 5 | **early stop** | processing ends while eligible work remains and no legitimate constraint explains it | assert the next eligible unit is handled or the real constraint is named; do not impose a universal completion or fill target |
| 6 | **boundary off-by-one** | a fact, decision or resource is attributed to the wrong entity or scope | exercise both sides of a boundary and assert each result belongs to the correct owner |
| 7 | **duplication** | the same rule exists in multiple places and can drift | change or remove one copy and verify all real consumers still agree |
| 8 | **stale record** | a record is presented as valid for different inputs, configuration or revision | change one binding at a time and assert the old evidence is refused or marked stale |
| 9 | **silent omission** | an expected input or result disappears without the required accounting | remove an item and assert the consumer or audit names what is missing and why |
| 10 | **broken association (orphan or widow)** | related information becomes detached, leaving a misleading or unusable fragment | split or move the related parts across a boundary; assert the relationship survives or is explicitly accounted for |
| 11 | **order and continuity** | all units exist, but their required order or continuity changes | cross a processing boundary with a continuing unit followed by another; assert the required sequence is preserved |

Two rules for using the list:

- Name the relevant classes and test shape in the plan or review. If none fits, describe the gap;
  add a class only when it changes how a future failure would be found.
- Record each material claim with its probe, result and limits. Follow the host project's evidence
  format when it has one; do not assume a particular task tracker or command exists.
