# ADR-0141: Contents must describe the settled paper

- **Status:** Draft
- **Date:** 2026-12-06
- **Related:** ADR-0121, ADR-0138, `backend/app/curated/flow/book.py`

## Context

The editor plans the sections before the page negotiates their final fit. The contents and cover
are drawn from that plan. More is cut later, from the material the other pages did not take. A desk
can therefore be quiet in the plan but receive material after the pour.

A real reader saw both “17 in More” and “More is quiet today” in the same edition. The quiet
sentence described the earlier plan, not the paper. An earlier change that suppressed quiet desks
also removed More from contents and changed the fit decision. That is not a fix: it hides the
contradiction without making the contents an account of what printed.

## Required outcome

The contents and cover must agree with the material the settled edition prints. When More contains
items, the paper must not say More is quiet. The contents must account for More without inventing a
page number or count. When More contains nothing, the style and the reader's choices still govern
whether a quiet line appears. These rules apply separately to each frame.

The contents participates in layout. A new row or a changed line can change its fit and page count,
which can change subsequent page numbers and overflow. The implementation must include this feedback
in the measured page negotiation. It must not patch text after fit, silently cut a row, or increase a
budget to make an example pass. Structured fit and placement reasons remain the authority.

## Evidence before acceptance

1. A failing real-consumer test starts with an editor plan whose More desk is quiet, but whose settled
   paper sends at least one item to More. Both phone and A4 contents identify the printed result and
   do not call it quiet. A genuinely empty More retains the style's quiet behavior.
2. A constrained contents page negotiates its actual rows and records its fit decision. The proof
   checks page references and the final More items, not only text in a mocked plan.
3. A second style or source changes data only and reaches the same rule. No source name or fixed
   item count is special-cased.
4. Review the final edition in the real reader at 100 percent. Run the appropriate focused tests
   and the repository gate before review.

## Alternatives

- **Mute More whenever it is quiet in the editor plan.** Rejected: overflow may make it active, and
  suppressing its name makes the contents incomplete.
- **Rewrite the sentence after layout.** Rejected: a changed line or row must be measured with the
  rest of the contents, and late rewriting can make page references or fit reasons untrue.
- **Treat the pre-layout editor plan as the printed result.** Rejected: the page negotiates with
  material and may send content elsewhere.
