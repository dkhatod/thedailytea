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
| 12 | **label outranks evidence** | a shape, prefix, label or boundary that *locates* something is used as authority to **delete** or **promote** it | feed the rule inputs from other domains that share the shape; assert each is handled, not absorbed |

Two rules for using the list:

- Name the relevant classes and test shape in the plan or review. If none fits, describe the gap;
  add a class only when it changes how a future failure would be found.
- Record each material claim with its probe, result and limits. Follow the host project's evidence
  format when it has one; do not assume a particular task tracker or command exists.

## Why a reviewer finds the root cause first, and the five-minute sweep that closes the gap

A reviewer wins for one structural reason: **it generates inputs from other domains; we generate them from the domain of
our own rule.** A rule written for newsletter prompts is probed by us with newsletter prompts, and by a reviewer with
datelines, captions, verse lines, sports results, bylines and price lists. It also has no stake in the story we already
told. Both advantages are reproducible; do them before the review, not after.

**1 · The shape-swap ledger.** For any rule that classifies, keeps or removes, list the shapes it matches and then fill
every shape with **three owners**: platform chrome (must go), editorial text (must stay), structural furniture (ambiguous
by default). A shape with only one owner filled is untested.

| shape | chrome | editorial | structural |
|---|---|---|---|
| three short parts, `|` or `·` | `YouTube | Apple | Spotify` | `Paris · France · 1944` · `The sea | The sky | The shore` | a nav row with no links |
| starts with a verb | `Subscribe now` | `Share prices fell 12%` | — |
| whole block is a link | `…is here.` | a cited source line | a caption credit `In her natural habitat | Getty` |
| a numbered paragraph | — | `1 — Sacred margins` | `1. The council approved the budget…` |
| a picture | — | the item's own image | a divider |

Every row above was a real defect or a real false positive in one session. The left column passes; the middle column is
where deletion happens.

**2 · A destructive decision needs a second, independent fact.** Removal, promotion to a heading, or treating a block as
furniture is destructive. One fact — a prefix, a shape, a label, a separator count — is never enough; require a second
fact that does not share the first's source (the target of every part, an audited name list, the source element kind).
A constructive decision (print it, keep it) needs one fact.

**3 · Attribute every number to the stage that produced it.** A pipeline that fills, cuts, folds and re-measures produces
numbers from different stages. Before explaining a number, trace the stages and say which one each came from; a break
record from stage *a* and a page use from stage *b* can contradict each other innocently. Name the formula too:
`content − used` and `content − used − reserve` are different quantities, and mixing them is a silent error.

**4 · Refute before you claim.** Before writing a claim to the owner, name what would make it false and run the cheapest
probe that would show it. Five minutes here beats a review round. In one session, five confident claims were refuted by
measurement — "no banker is the cause", "a section always opens a page", "the device lookup causes the air", a mixed
subtraction, and a test that proved itself.

**5 · Audit the review too, including your own.** State what the probe does not establish: which revision, which pass,
which inputs, which path. A counterexample proves a loss exists; it does not prove how often, nor that the production
path is affected.
