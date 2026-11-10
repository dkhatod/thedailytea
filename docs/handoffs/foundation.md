# SUPERSEDED — foundation tasks F1–F6

> **Do not start from this file.** ADR-0072 accepted the overhaul, and the plan now goes
> **S0 → S1 → S2** ([`S1-slice.md`](S1-slice.md)): one rendered, source-faithful slice first,
> then decide the vocabulary from what it proved. This file is kept only for the acceptance
> tests it lists, which S2 may re-use.


**Do not start until ADR-0072 chooses B or C.** This file exists so the work is ready, not so
it can begin. If you were handed this file and no decision ADR exists, stop and say so.

**Before you start:** read `AGENTS.md`, `docs/paper-north-star.md`,
`docs/paper-stance-build.md` (the six passes and the banker catalogue),
`docs/workbench-reuse.md` (the do-not-copy list), and ADR-0071 + ADR-0072.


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


## The six modules and their first acceptance test

| # | module | responsibility | first acceptance test |
|---|---|---|---|
| **F1** | `typography.py` + `stances.py` | the ten-step scale, baseline grid, measure bounds; load, validate and freeze a stance onto an edition | a stance round-trips; every size is in the scale; an archived edition keeps its frozen stance |
| **F2** | `pages.py` + `blocks.py` | archetypes with earned roles, required furniture and refusals; reader blocks with pins, conflicts and the leftover rule | a page that cannot fill its role is refused with a reason; a block conflict refuses the later block and names both |
| **F3** | `banker.py` + `fit.py` | the fill-to-foot solver: editorial justification first, fit last; measure → rebalance → re-measure | no page trades type size for fit; every non-final page ends within its budget or records `short-for-material`; the close prints no unheadlined text |
| **F4** | `sequence.py` + critic terms | bounded beam search over roles and beats-as-lenses; `widow`, `level-columns`, `float-drift`, `statless`, `banal` | deterministic; respects the gesture budget and section page limits; the critic finds no fault on the frozen goldens |
| **F5** | renderer surfaces | band, placard, pull quote, statistic, margin note, figure band, page shell | drawn pages match the plan at both widths; no clip; every picture on a baseline |
| **F6** | shadow gate | one frozen input, two strategies, hard invariants vs editorial differences | hard invariants equal; differences reported with reasons; a failed run cannot touch the published edition |

## Rules specific to the foundation

- **One responsibility per module.** If F3 starts handling sequencing, stop and split.
- **No speculative abstraction.** The boundary is extracted from what F1–F5 actually need;
  do not design a plugin framework.
- **The banker is not a filler machine.** A device must be justified by the material; if no
  candidate earns its place, the page ends honestly and says so.
- **Legibility is never traded for fit.** Overflow becomes a continuation, another format, or
  a refusal.
- **Do not copy the workbench wholesale**: `docs/workbench-reuse.md` lists the two concrete
  hazards (repeated-image dedupe by default; 80% densification).

## Questions you should ask (and only these)

- If a stance file needs a device the renderer cannot draw (recommend: refuse the stance with
  a reason rather than draw it badly).
- If the banker and the sequence disagree about who owns the page's ending (recommend: the
  banker owns the ending, the sequence owns the order).
- If a rule in the build spec contradicts the north star (recommend: the north star wins, and
  say which line is wrong so the doc can be fixed).

## Visual gate

Anything you draw is reviewed by the owner, not by you. When the artifact renders, produce
the packet described in [`visual-review.md`](visual-review.md): full-page captures at 1440 and
390, the stress line verbatim with the command that produced it, a provenance header, one
falsifiable claim per line, and what the change costs. Say "ready for visual review" and stop.
Do not say it looks good.

## How to know you are done

Each module has its acceptance test green, its callers documented, and no rule written twice.
A composed edition passes the hard invariants and the critic — and someone can read it and
say whether it invites.
