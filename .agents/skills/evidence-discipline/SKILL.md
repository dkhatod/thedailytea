---
name: evidence-discipline
description: Scope observable behavior and independent evidence before implementation. Use alongside TDD, before writing tests or code, when building or fixing code that transforms, selects, renders, or reports data.
---

# Evidence discipline

Before writing tests or code, define what the consumer must receive, not only what the plan should say. Keep this proportional to the change and use TDD for the red-green-refactor cycle.

1. **Scope the behavior.** Trace real input through each transformation to the consuming surface. Define the expected output, its independent oracle, and any order, omission, duplication, or repetition rules.
2. **Design a falsifying test.** Before implementation, choose the nearest realistic failure: missing identity, shared ownership, empty or duplicate input, a partial transformation, or metadata present while output is absent. Write a failing test at the relevant consuming surface; do not count declared ranges as emitted content.
3. **Implement and report.** Follow TDD, then say what was tested or viewed, on which path and revision, and what remains unknown. A preview, prototype, screenshot, or helper test proves only what it exercised. Do not call a proxy the outcome.

For composition, reconcile source text and image occurrences against rendered output. A pull quote or statistic must not silently consume the rest of a paragraph. For visual claims, inspect the rendered page; if you cannot, say so.
