# T4 · Decision ADR: A, B, C or D

**Before you start:** read `AGENTS.md`, `docs/composer-replacement-plan.md`,
`docs/e2-probe.md`, the T3 verdict, `docs/baseline-provenance.md`, and ADR-0071.


> **Inline this in the brief.** A subagent may not load the repo's skills.
> The protocol is [in this folder's README](README.md#the-ambition-protocol-inline-it-in-every-brief):
> the four ambitious questions (Altitude, Depth, Range, the outside judge), three lines of
> abstract thinking (abstraction, invariant, what would falsify it), a six-bullet plan, and
> the blank-page method for anything visual. Browser: headless first; headful only when the
> task needs it, with the reason in the report.

## Required opening of your Plan (do this before any code)

Two skills are not optional here.

**`.agents/skills/be-ambitious/SKILL.md`** — read it, then answer its questions in writing
at the top of your Plan, for *this* task:

- **Altitude — the outcome beyond the task.** Not "capture pages" but "a reference a future
  agent can trust and measure against". Write the sentence you would want them to read.
- **Depth — what the best person in this field would do that nobody asked for.** Name one
  such thing; if it is cheap, do it; if it is not, say why you left it.
- **Range — which other field's method applies.** For evidence work: forensics (chain of
  custody), or archival science (provenance, immutable records). Name the method you borrow,
  not the vocabulary.
- **The outside judge.** What will decide whether you succeeded — a test, a measurement, a
  capture, a run — and why you cannot grade it yourself.

**Abstract thinking** — write three lines before the code:

1. the abstraction you are working at (what this task is really about);
2. the invariant that abstraction implies (what must stay true);
3. one observation that would falsify your abstraction.

Then map each deliverable to the abstraction in one clause. If a deliverable does not fit,
either the abstraction is too small or the deliverable does not belong in this task.

**For any visual work, also read `.agents/skills/blank-page/SKILL.md`**: references and
numbered beats with a turn, never adjectives.


## Why this task exists

The architecture decision must cite evidence, not momentum. Three drafts of this plan have
already assumed the answer; this ADR is where the answer is earned.

## The four options

| option | meaning |
|---|---|
| **A · evolve** | extend the current composer where it blocks the design |
| **B · replace the core** | keep selection, accounting, publishing; change how pages are planned |
| **C · new path beside it** | new planning model and renderer, dual-run |
| **D · hybrid** | different treatments by material: composed front, navigable reference section, photo essay |

## What you produce

`docs/adr/0072-composition-architecture-decision.md`:

- the decision, in one sentence;
- the evidence, page by page, citing T0–T3 artifacts;
- the cost of the chosen option (complexity, migration, archive support, reader change);
- what would reverse the decision;
- which tasks it unlocks or cancels (name the foundation tasks explicitly);
- an update to ADR-0071 recording the outcome: accepted, amended, or withdrawn.

## Acceptance (the outside judge)

- Every claim cites a document, a capture or a test — no claim rests on the design studies.
- If A is enough, the ADR says so and cancels the foundation tasks. That is a success, not a
  retreat.
- Deleting working code is not scheduled here; it is a later decision with its own evidence.
- The ADR states what would change the decision, in terms someone could actually observe.

## Out of scope

Starting the foundation. Rewriting the plan. Judging the visual direction.

## Questions you should ask (and only these)

- If the evidence supports two options equally (recommend: choose the one whose failure is
  cheaper to reverse, and say so).
- If a limitation turns out to be the page *contract* rather than the strategy (recommend:
  name a contract ADR as a fifth option and let the owner decide).
- If T3 removed the top limitation but the paper still feels wrong (recommend: separate the
  architecture question from the taste question; the ADR answers the first).

## How to know you are done

An ADR a sceptical reviewer can follow from evidence to decision; ADR-0071 updated; the
ladder above T4 either unlocked or explicitly cancelled.
