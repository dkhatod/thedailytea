# ADR-0109: The flatplan is one scored ledger

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (owner accepted the rule, 2026-11-29; human merges this text)
- **Date:** 2026-11-30
- **Deciders:** Dhruv Khatod (owner), the Score lane
- **Related:** TASK-DK0503, ADR-0088 amendments 10, 11, 15 and 16 draft, ADR-0101 §5,
  `docs/curated-edition-design.md` §§5, 7, 14 and 15,
  `harness-local/agent-workflow/evidence/score-flatplan/DESIGN.md`

## Context

The engine composes pages one at a time. The reader's desk order is fixed by data
(design §14.5), but nothing plans the edition: which item takes the tokonoma alcove, where
the loud pages sit, how sections turn, and why the paper has this shape. The owner approved
one judge (amendment 16) and a closing page that explains the paper from structured reasons
(amendment 10). A second planner with its own rank would choose a different alcove and
judge a proxy it could not measure.

The owner's accepted rule, verbatim from the review sheet: "The edition carries a stored
score (shape + reasons) ... where the one showstopper sits, at most two loud peaks, a colour
arc from the leads, designed turns between sections, More as the coda. It is stored with the
paper, so you can see why the edition is shaped the way it is. Your 3 blind cover picks are
its outside test." A later ruling changes the peak sentence: peaks are earned, not capped;
adjacency is the only hard contour rule; the budget derives from material and the reader's
time budget, not a constant.

## Decision

We will store one `EditionScore` on each composed `PagePlan`. The record binds the
editor's alcove choice, the reader's desk order, the style-declared turns, the predicted
desk-block contour, the candidate's J5 identity and the measured spread contour. One owner
owns each fact: the editor picks the alcove item using worth × honest art capacity; art
owns the treatment and the day hue; the reader's data owns section order; style data owns
turns and numbers; the one judge owns the winner; `critic.sequence` alone writes the
measured reading.

We will not reorder composed pages; one numbering stays one numbering (ADR-0101 §5). The
Score candidate uses the existing sequence key at slot 10 and the J5 candidate budget, so it
adds no rank, no second judge and no new dependency. A stale binding or two adjacent loud
spreads is a structured refusal, never a printed old record; extra peaks and repeated
spreads are contour costs because peaks are earned.
The lead score reads picture affordance as an input fact; a missing measurement is named,
never scored as zero. A new section joins through reader desk data and one style turn row.

The style declares `candidate_cap`, `peak_budget` as a ceiling, `minutes_per_peak`,
`alpha`, `mass_words`, `desk_options` and `turns`. The ledger derives the day's peak
budget from its material and printed minutes; that budget prices extra peaks, it never
forbids them. The shared schema string rises from 9 to 11 in this landing because the
picture-facts landing takes 10 at the batch tip; the increment is written against that tip
and the base gap is recorded in the lane's evidence.

## Consequences

### Positive

- The stored paper explains its own shape; the Numbers page needs no side registry.
- Frozen days keep their page bytes outside the new score field and new Score reasons.
- A fourth desk arrives as data; flow and critic contain no desk-name branches.

### Negative

- `PagePlan` gains one defaulted field and the shared schema string rises once.
- A score trial adds bounded compositions inside the existing +10 % allowance.
- The predicted and measured readings use different resolutions; they are not compared
  numerically.

### Neutral

- Reason sentences for the new codes live in the style, as every other reason does.

## Alternatives considered

- **A second flatplan judge before composition:** rejected. It would rank a proxy, can name
  a different alcove, and would need the real judge after the pour anyway.
- **Reorder composed pages:** rejected. It breaks the single numbering rule.
- **A Score palette authority:** rejected. Art direction owns the hue; two colour authors
  would disagree.
- **Optimisation library now:** parked. The owner ruled no new dependency; the beam and
  one judge are measured before any solver is considered.

## References

- `docs/curated-edition-design.md` §§5, 7, 14.5, 15.
- `docs/adr/0088-amendment-10-the-edited-paper.md`, amendment 11 (ArtDirection),
  amendment 16 draft (one judge), ADR-0101 §5.
- `harness-local/agent-workflow/evidence/owner-review/ADR-REVIEW-2026-11-29.md` §3.
- `harness-local/agent-workflow/evidence/score-flatplan/DESIGN.md` and `RULING-DESIGN.md`.
