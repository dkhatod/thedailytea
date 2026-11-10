# T0 · Capture the production baseline (artifact A)

**Before you start:** read `AGENTS.md`, then `docs/baseline-provenance.md`, then
`docs/paper-north-star.md` (the "Experience" and "creative acceptance" sections). Read
`.agents/skills/be-ambitious/SKILL.md` and answer its questions for this task in your Plan.


> **Inline this in the brief.** A subagent may not load the repo's skills.
> The protocol is [in this folder's README](README.md#the-ambition-protocol-inline-it-in-every-brief):
> the four ambitious questions (Altitude, Depth, Range, the outside judge), three lines of
> abstract thinking (abstraction, invariant, what would falsify it), a six-bullet plan, and
> the blank-page method for anything visual. Browser: headless first; headful only when the
> task needs it, with the reason in the report.

## Why this task exists

Every argument about "what the composer cannot express" has so far been made from studies,
prototypes and opinion. Twice we labelled a workbench render as the shipped composer. This
task produces the one thing that ends that: **the paper as a real reader sees it today**,
captured, labelled and replayable.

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

## The outcome beyond the task, as you should state it

A reference that a future agent can open in six months and trust: this is what the product
rendered on this date, from this code, at these widths — and here is exactly which stages
ran. Everything we later claim about improvement is measured against it.

## What you produce

1. `harness-local/baseline/A/<edition-id>/` — full-page captures at **1440 wide** and
   **390 wide**, one file per page, named `page-01-a4.png`, `page-01-phone.png`, and so on.
2. `harness-local/baseline/A/<edition-id>/record.yaml` — the provenance block defined in
   `docs/baseline-provenance.md`:
   ```yaml
   artifact: A
   edition: <uuid>
   code_revision: <git sha> (+ dirty: yes|no)
   selection_ran: no
   ranking_ran: no
   layout_ran: <what actually drew it>
   reader_route: <route used>
   viewport: 1440x900@1 and 390x844@2
   result: rendered | refused: {code, params}
   partial: yes|no
   ```
3. `docs/studies/baseline-a.md` — a short report: which edition, what rendered, what did
   not, the single most surprising thing, and (if relevant) what the refusal means.

## Acceptance (the outside judge)

- The record validates against the template and names the artifact, edition, revision,
  route, viewports, `selection_ran: no`.
- **Every page of the edition is either captured or named as missing with a reason.**
  A sweep that silently skips pages fails.
- The captures show the real reader: navigation chrome included, at the stated widths.
- If the reader refuses the edition, the refusal is the result — recorded with its code.

## Out of scope

Fixing anything. Re-composing. Touching the workbench. Judging the design.

## Questions you should ask (and only these)

Ask the owner up to three, each with a recommendation, if:
- no published edition is reachable with the credentials you have (recommend: the most
  recent edition with the most items; name it and proceed);
- a reader route requires a session you cannot establish (recommend: capture what renders
  without it and record `partial: yes` with the reason);
- an edition renders differently at the two widths in a way that changes *content* rather
  than layout (recommend: capture both and say so in the report).

Do not ask about tooling that is already documented.

## Visual gate

Anything you draw is reviewed by the owner, not by you. When the artifact renders, produce
the packet described in [`visual-review.md`](visual-review.md): full-page captures at 1440 and
390, the stress line verbatim with the command that produced it, a provenance header, one
falsifiable claim per line, and what the change costs. Say "ready for visual review" and stop.
Do not say it looks good.

## How to know you are done

`record.yaml` exists and is honest; both width sets exist or their absence is explained; the
report names what rendered and what did not; nothing in production code changed.
