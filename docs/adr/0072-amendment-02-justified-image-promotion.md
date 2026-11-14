# ADR-0072 amendment 02: a justified image promotion

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner.** This decision is not proof of implementation; the
  changes and rendered evidence below remain required before the capability is claimed.
- **Date:** 2026-11-11.
- **Amends:** [amendment 01](0072-amendment-01-vocabulary.md) §1a item 4 — "a move is recorded with a
  direction that may only be later". It **narrows** that invariant for one case and leaves the rest
  standing. It does not amend ADR-0072 itself.
- **Related:** ADR-0073 (the printed page is the witness), ADR-0075 / Q33 (a picture prints once per
  article), ADR-0072 §6a F3 (the banker's editorial negotiation), `docs/studies/slice-state.md` §1
  and §3. Every module named below exists today.

## Context

Amendment 01 made "moves go later" an adopted invariant with one enforcement point:
`ledger._compare_source_order` raises `ledger.order-across-pages` when a block prints after a
higher-numbered block. It allows two exceptions, both for pictures: the front page's reader's start
(`deferred_from_page == 1`), and a picture that prints behind a continued paragraph's tail. Everything
else is refused.

The invariant also has a cost. The only photograph in a story may sit at block 40, so the story's
opening page is text, and `slice-state.md` §3 records the result — "*choosing an appropriate lead
image* is unsolved". The owner has approved promoting that photograph to the story's opening. Left
silent, the promotion is a defect dressed as a design decision: a picture could print twice, or leave
its source position empty with nothing saying so, or illustrate a passage it does not belong to.

## Decision

A picture that is **real content of one story** may print **ahead of its source position, at that
story's opening**, when all of the following hold.

1. **Same story, real content.** The block's owner is the story the destination page opens
   (`segmentation.owner`), and the block is neither an exclusion (`separator.divider`,
   `excluded.sponsor-copy`) nor a suppressed repeat (Q33). An advertisement never climbs.
2. **At most one promotion per story, and the destination is that story's own opening.** Not a page
   before the story starts, not another story's page. This is an **upper bound, not a target**: a
   multi-story edition may promote in several stories, because each story's opening can earn an image,
   and the composer may promote **none**. An edition-wide gesture budget may prove useful; it should
   follow evidence from complete editions, not be fixed here.
3. **It prints once.** The promotion adds no occurrence and renumbers none: `emission_ledger` numbers
   pictures in a source walk, so the occurrence number stays the source's. `_compare_pictures` refuses
   `picture-duplicated`, `picture-extra` and `picture-missing`.
4. **The source position is accounted for, not lost.** `printed + excluded = source` is unchanged,
   the block still counts as printed, and the move is a record. A picture ahead of its source position
   **without** a record keeps failing `ledger.order-across-pages`. The ledger is told, never asked to
   infer.
5. **The move is recorded** in the shape every other reason uses —
   `{kind: "pagination", code: "picture-promoted", params}` — emitted by the module that already
   places and defers pictures, `backend/app/composition/intent/pagination.py`. Params carry numbers
   and one closed-set word, never prose (amendment 01 §3 replaced `params.why`): `block`, `item`,
   `story_block` (the segment the block belongs to), `from_position` (the block the picture was going
   to follow), `opening_block` (the block it now precedes), `to_page`, `cause: "opening"`.
6. **It must not interrupt a paragraph.** `ledger.drawn.continued-interrupted` already refuses a
   picture between two halves of a continued paragraph; a promotion inherits that refusal.
7. **It must not print above the story's own title.** A picture above the opener illustrates the
   material before it. The destination is inside the opening region, after the title.
8. **It moves a picture, never prose.** The ordered list of non-image blocks is identical with and
   without the promotion. Text may not be pulled earlier, and a picture may not be promoted out of
   another story to open this one ("no moving a picture from one scene to another").

## What this does not authorise

Arbitrary rearrangement. Moving text forward. Moving a picture from another story, or from a position
that illustrates a later passage, to open an earlier one. Printing the same picture twice. Promoting
an excluded picture: that is an exclusion, not a promotion. A general "the editor may reorder
blocks" permission — this is one bounded move, on one class of block, with one destination.

**Why the narrowing is bounded.** The invariant exists so a block cannot print out of source order by
accident. The exemption is keyed, not permissive: the *record* must exist, the *block* must be an
image, the *owner* must be the destination story, and the *destination* is that story's opening. Each
is checkable, and each is checked by a test below. Nothing else in `_compare_source_order` changes.

## The two claims, and the tests that prove them

Both claims are required. Either one alone lets the promotion break the paper.

| # | claim | test | enforces |
|---|---|---|---|
| 1 | a promotion prints the picture once and the accounting still balances | `test_a_promoted_picture_prints_once_and_the_accounting_balances` (`backend/tests/test_composition_pictures.py`) | clauses 3, 4 |
| 2 | an unrecorded picture ahead of its source position is refused | `test_a_picture_ahead_of_its_source_position_without_a_record_is_refused` (`test_composition_source_order.py`) | clause 4, and that the exemption is keyed |
| 3 | a promotion may not open another story | `test_a_promotion_may_not_open_another_story` | clauses 1, 2, 8 |
| 4 | a promotion does not interrupt a continued paragraph | `test_a_promotion_does_not_interrupt_a_continued_paragraph` | clause 6 |
| 5 | **visual:** the opening that carries a promoted picture still carries the reader's start — `MIN_FRONT_LINES` (8) readable lines, the paginator's existing floor | `test_the_opening_that_carries_a_promoted_picture_still_carries_the_reader_start` (`test_composition_pagination.py`) | clause 2, as a budget |
| 6 | **visual, measured:** a captured page whose plan names a promotion, bound by `manifest.py` (ADR-0073) — a claim about the reader, not the planner | one measured round, recorded in the task | both claims |

Test 5 is a floor, not a verdict: eight lines is the paper's existing definition of "a reader can
start here". A promotion that pushes the front below it is refused, and the refusal names the floor.

## What this needs (code, not in this task)

1. A **third exemption** in `ledger._compare_source_order`, keyed on the promotion record — today's
   two are the front's start and a continued paragraph's tail.
2. A **row field** so `_compare_reading` steps around the promoted block on both sides, as
   `_deferred()` does for `pagination.picture-deferred`: removed from expected and drawn alike, or
   every later block pairs against the wrong position. `intent/plan.py` writes that field from the
   finding, as it does for `deferred_from_page`.
3. **The paginator decides and the plan states it**, never the renderer: ADR-0073 rule 4 — a witness
   may refuse a plan, never author one.
4. `pagination.picture-promoted` must be declared in `report.RECORDED_CODES`; the register test
   amendment 01 §5 asks for (emitted ⊆ declared) is what keeps it declared.

Each is small; together they reach `pagination.py`, `plan.py` and `ledger.py`, so this draft stops at
the rule.

## What would make this amendment wrong

- A real edition where the promoted picture reads as if it illustrates a passage it does not, and a
  reader says so. That is the failure clause 7 guesses at and no test measures.
- The exemption widening in practice: a text block moving earlier through the same key, or a second
  promotion in one story, while every test above still passes. Then the key is too loose.
- The promotion winning the opening and losing the reader: a front at the readable-line floor with a
  picture above it is not an opening. Test 5 is the falsifier.
- A banker that promotes pictures it should have withheld. ADR-0072 §6a F3 wants negotiation with the
  choice recorded, not a mechanism for always having a photograph up front.

## Alternatives considered

- **Change amendment 01's wording to "moves are later-only except when recorded".** Rejected: an
  invariant with an exception in its sentence stops being a check. This amendment names the one case
  the invariant does not cover, and every other earlier move stays refused.
- **Let the picture print twice.** Rejected: Q33 suppresses a second occurrence of one picture, and a
  picture printed twice also breaks exactly-once accounting.
- **No promotion; choose the opening picture at the source.** Rejected: the source order is the
  publisher's, and `slice-state.md` §3 records no mechanism that makes the first picture the right
  one.
