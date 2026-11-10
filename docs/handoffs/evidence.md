# Claims, evidence and falsification

> **The skill is canonical:** [`.agents/skills/evidence-discipline/SKILL.md`](../../.agents/skills/evidence-discipline/SKILL.md).
> This file is the composition-specific elaboration of it. If the two disagree, the skill wins
> and this file gets fixed.

Three standing rules. They exist because a reviewer had to catch, repeatedly, that a report
claimed more than its check proved. Instructions alone did not stop it; these rules are meant
to make the wrong conclusion awkward to write.

## 1 · Prove output, not declarations

A check that reads the plan proves the plan. It does not prove the paper.

- **The reader's result is the claim, so it must be the evidence.** For composition work,
  reconcile what the renderer **emitted**, in reading order, against the frozen source: each
  source block's full text, each image by **occurrence** (not URL), each continuation, each
  authorised omission.
- **The oracle must be independent.** It may not read the plan's own "printed" ranges as truth.
  A broken or malicious plan must be able to fail it.
- The failure this rule exists for: a plan declared blocks 0–64 printed; the renderer replaced
  two whole paragraphs with single-sentence devices; a range-counting checker returned `[]`.

## 2 · State the evidence boundary

Every substantive claim is written in this shape:

```
Claim:        The reader displays the full lead.
Evidence:     Emitted text of the rendered page reconciled against the frozen source; 64/64
              blocks present in full, 12/12 images by occurrence.
Not proved:   Image load on an offline client; behaviour for block types the fixture lacks.
Viewed:       page 1 at 1440 (review crop); page 2 not visually judged.
```

Four labels, and never a stronger summary than the evidence supports:

| label | means |
|---|---|
| **measured** | a machine compared output with a source of truth |
| **viewed** | a human (or the owner) looked at the artifact at a stated size |
| **inferred** | a conclusion from adjacent evidence, with the inference named |
| **not tested** | the boundary — say it out loud |

If the check compared declared ranges, write *"declared ranges cover the source"*, never *"the
reader received the full source"*. If nobody looked at the page, write *"the DOM and measurements
say X; I have not visually judged it"* — never *"it invites"*.

## 3 · Try to falsify the fix

Before declaring a fix done, answer and test one question:

> **What is the closest realistic case in which my claimed invariant is false?**

The cases this codebase has already produced, each of which a neighbouring test would have caught:

- two stories share a block, and one has no item identity;
- a contents pointer appears *after* its target page;
- the index row overflows even after the optional token is removed;
- an emphasis device claims a multi-sentence paragraph and prints one clause;
- the same image URL appears twice as two occurrences;
- the output has correct metadata and missing visible text.

A fix without a falsifying neighbour is a fix for the example, not for the rule.

## The decision record

Each milestone keeps one durable line in [`docs/decisions-log.md`](../decisions-log.md):
what was decided, what was hypothesised, the artifact and revision that evidenced it, what that
artifact does **not** prove, and the next test that would falsify the hypothesis. Handoffs point
at it; a stale handoff is retired rather than reinterpreted.

## Independent review at seams

For a composer milestone, the implementer hands a reviewer: the exact revision, the claim and its
evidence, the commands to reproduce, the known limitations, and one or two ways the
implementation might be wrong. The reviewer inspects the artifact and the source, not the
summary. A second agent is not automatically right, but it is not defending the first solution.
