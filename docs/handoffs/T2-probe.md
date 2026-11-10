# T2 · Probe what the current system can express

**Before you start:** read `AGENTS.md`, `docs/paper-north-star.md`,
`docs/baseline-provenance.md`, `docs/workbench-reuse.md`, and T0 and T1's outputs.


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

The design argument has been made from studies and opinion. This task produces the evidence
that decides whether the composer must be replaced: a page-referenced inventory of what the
paper already does well and exactly where it stops.

## The outcome beyond the task

A document the architecture decision rests on — specific enough that a reader can point at
a page and say "there, that is the limit", and honest enough to list what already works.

## What you produce

`docs/e2-probe.md`, per snapshot:

- **E2.1 what already works** — name the pages and say why they work.
- **E2.2 what cannot be expressed** — name the page, the desired result, and the reason.
- **E2.3 classification** — each limitation is **contract** (the page model forbids it) or
  **composition** (the strategy chooses badly). This distinction is the whole point.
- **E2.4 the three that matter most** to a reader, ranked, with one sentence each.

Artifacts per snapshot: the production-path result (or its refusal), and one **A′ workbench
render** clearly labelled as a prototype, captured at both widths.

## Acceptance (the outside judge)

- Every claim cites a page and a reason; no claim about a composer is made from a screenshot.
- Every A′ render is labelled A′ and says which stages ran (selection, ranking, layout).
- The classification is defensible: a reviewer could disagree, but not be confused.
- Refusals are recorded as results.

## Out of scope

Fixing anything. Proposing an architecture. Judging the visual direction.

## Questions you should ask (and only these)

- If the production path refuses a snapshot (recommend: record the refusal as E2.2 evidence
  and continue with A′ for the composition question, clearly labelled).
- If a limitation looks like a *reader* limitation rather than a composer one (recommend:
  separate it into a third category and name it; it changes who owns the fix).
- If the same limitation appears on every snapshot (recommend: treat it as structural and
  say so once).

## Visual gate

Anything you draw is reviewed by the owner, not by you. When the artifact renders, produce
the packet described in [`visual-review.md`](visual-review.md): full-page captures at 1440 and
390, the stress line verbatim with the command that produced it, a provenance header, one
falsifiable claim per line, and what the change costs. Say "ready for visual review" and stop.
Do not say it looks good.

## How to know you are done

`docs/e2-probe.md` exists; every limitation has a page, a reason and a class; the three
ranked limitations are the ones a reader would feel; the report says which stages ran for
every artifact.
