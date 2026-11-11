---
name: evidence-discipline
description: Scope observable behavior and independent evidence before implementation. Use alongside TDD, before writing tests or code, when building or fixing code that transforms, selects, renders, or reports data.
---

# Evidence discipline

Before writing tests or code, define what the consumer must receive, not only what the plan should say. Keep this proportional to the change and use TDD for the red-green-refactor cycle.

1. **Scope the behavior.** Trace real input through each transformation to the consuming surface. Define the expected output, its independent oracle, and any order, omission, duplication, or repetition rules. Practice abstract thinking at all times.
2. **Design a falsifying test.** Before implementation, choose the nearest realistic failure: missing identity, shared ownership, empty or duplicate input, a partial transformation, or metadata present while output is absent. Write a failing test at the relevant consuming surface; do not count declared ranges as emitted content.
3. **Implement and report.** Follow TDD, then say what was tested or viewed, on which path and revision, and what remains unknown. A preview, prototype, screenshot, or helper test proves only what it exercised. Do not call a proxy the outcome.

For composition, reconcile source text and image occurrences against rendered output. A pull quote or statistic must not silently consume the rest of a paragraph. For visual claims, inspect the rendered page; if you cannot, say so.

## The failure classes

Name the classes at risk **before** you write a test. A brief that says "write a falsifying test"
gets a test for the instance; a brief that names the class gets a test for the class. Reuse this
list; add a class only when a real defect fits none of them.

| # | class | fails when | the test that fails for it |
|---|---|---|---|
| 1 | **two authors** | one fact is written in two places (a field on the page and on its region; a deck and a note; a caption and a measurement) | write the fact on one side only and assert the reader still gets it; then write it on both and assert the renderer picks one |
| 2 | **unbound claim** | a number, caption or sidecar can disagree with the artifact and nothing compares them | change the artifact, assert the claim refuses; change the claim, assert it refuses |
| 3 | **plan not output** | the check reads the plan, the ranges, or the accounting instead of what was printed | delete the emitted text but keep the declared intent, and assert the check still fails |
| 4 | **witness writes intent** | a measurement feeds the thing it measures, so the next check compares the plan to itself | feed a wrong measurement in and assert the plan does not move |
| 5 | **early stop** | a page, list or story ends at 44% because the loop stopped, not because the material ran out | assert fill ≥ 90% while material remains, and that the last block placed is the last that fits |
| 6 | **boundary off-by-one** | a fact is attributed to the neighbour: the page before or after, the block before or after | place the boundary at the first and last position and assert identity both sides |
| 7 | **duplication** | the same rule, constant or field exists twice, so the next change fixes one copy | change the rule in one place and assert the other copy moves with it, or delete the copy and assert all callers still pass |
| 8 | **stale record** | a saved record speaks for a revision it was not taken under | change the plan or surface, assert the record is refused, not reused |
| 9 | **silent omission** | something disappears without a structured reason in the ledger | remove an item and assert the ledger names it, its amount and why |
| 10 | **orphan and widow** | a heading is separated from its material, or material is separated from its heading, so a reader meets a title with nothing under it (found on p6: "Following" alone at the foot, its section on p7) | place the heading last on a page and its material on the next, and assert the page either moves the heading or names the orphan |

Two rules for using the list:

- **Write the class into the Plan**: "classes at risk: 2, 6" and the test shape you chose. If you
  cannot name a class for a defect you are fixing, say so — that is a new class, and it is worth
  a note.
- **A claim record must carry its own falsifier.** `harness/tasks/TEMPLATE.md` shows the shape: a
  claim, its probe, the result, and what is not proved. `make audit-tasks` checks it.
