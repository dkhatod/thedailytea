# T3 · Try the smallest targeted change

**Before you start:** read `AGENTS.md`, `docs/e2-probe.md`, and the composer modules the
top limitation touches. Read the callers of every symbol you intend to change.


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

If a small change to the existing composer reaches the designed page, we avoid carrying two
engines. This task gives option A a fair chance before any new architecture is funded.

## The outcome beyond the task

A defensible answer to "can the paper we have become the paper we want, with a change we can
review in an afternoon?" — either yes, with evidence, or no, with the reason.

## What you do

1. Take the highest-ranked limitation from `docs/e2-probe.md`.
2. Change the least code that could remove it. Local, small, reviewable.
3. Capture before and after on the same frozen snapshot, both widths.
4. Write a one-page verdict: **removed** · **partially removed** · **cannot be removed within
   the current page model**, with the reason and the cost.

## Acceptance (the outside judge)

- The change is minimal and near the limitation, not a refactor in disguise.
- `make verify-fast` passes; the captures show the before and the after on the same material.
- The verdict names the cost in three currencies: complexity added, contract pressure, and
  reader-visible change.
- If the change would breach a hard invariant (clipping, invented content, paywall), stop
  and report that instead — that refusal is a result.

## Out of scope

New modules. New storage. A second strategy. Anything the verdict does not need.

## Questions you should ask (and only these)

- If two limitations could be removed by the same change (recommend: fix one, and say the
  other is affected).
- If removing the limitation requires touching a reserved seam (recommend: stop; the seam
  needs an ADR before code — name it and hand back).
- If the "smallest change" is not small (recommend: say what it actually costs before doing
  it; the owner may prefer option B/C).

## Visual gate

Anything you draw is reviewed by the owner, not by you. When the artifact renders, produce
the packet described in [`visual-review.md`](visual-review.md): full-page captures at 1440 and
390, the stress line verbatim with the command that produced it, a provenance header, one
falsifiable claim per line, and what the change costs. Say "ready for visual review" and stop.
Do not say it looks good.

## How to know you are done

A branch-sized diff, before/after captures on one snapshot, and a verdict that a reviewer can
accept without re-running anything.
