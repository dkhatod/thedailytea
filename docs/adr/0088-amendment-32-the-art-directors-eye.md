# ADR-0088 amendment 32: the art director's eye is the judge

- **Status:** proposed — drafted by the judge lane (J1), 1 December 2026; needs a human to accept it
- **Date:** 2026-12-01
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference amendment 11
  (art direction), amendment 16 (one judge of the edition's shape) and amendment 31 (the faces)
- **Related:** `docs/art-direction.md` §1–§10, `docs/curated-edition-design.md` §13, ORDER.md
  Layer 2 (J1) and C2, EXTENSIBILITY-GAPS G13

## Context

`docs/art-direction.md` states eleven measurable checks and, for most of them, the number:
the ghost test (§1), colour lineage (§2), readable type on the ground under every glyph (§2,
§8), planned air (§6), the numeral's ration (§3), one native title (§8), one dominant (§6), a
title that fits (§8), a subject never hidden (§5), a still that shows its subject whole (§8),
and movements that do not interleave (§4). The law's §10 table named where each should live
and what would judge it. The code held part of one: `critic/rules/space.py` judged a foot,
a hole and two bands by page-kit numbers, and `critic/contrast.py` measured type on a flat
palette ground. No rule read a picture's palette, a subject mask or a movement's stock.

The 1 December 2026 paper showed what that cost: pages 7, 8, 12 and 14 came out mostly empty,
the Watching run broke into cream continuation pages at 10 and 11, and a title printed with an
ellipsis. Every one of those is a sentence in the law. None of them was a finding.

ORDER.md Layer 2 puts the judge **before** the poster rung and the photo essay, so those
shapes are built against the law instead of being retrofitted to it.

## Decision

1. **The law is one package: `backend/app/curated/critic/art/`.** Eleven rules in the law's
   own order, one module each: `ghost`, `lineage`, `legible`, `ma`, `numeral`, `native`,
   `dominant`, `fitted`, `hidden`, `stills`, `movements`. A rule reads the critic's `Context`
   (the plan, the edition, the facts, the style) and returns `RuleRow`s, so the report, the
   badness tally and the review page read them without knowing art.
2. **A finding reports; it does not refuse.** Every reason carries
   `params.severity ∈ {error, warn, info}`, read from `styles/magazine/art.json`. ORDER.md
   Layer 2 says the judge reports first; the set that makes a finding a refusal flips one word
   in that row. Nothing in this amendment blocks a composition.
3. **The numbers are style rows, not code.** `contracts/art.py` holds `ArtRules` — the two
   contrast floors and the display size, the ghost tolerance, the air share, the dominance
   ratio and the pageful share, the numeral and native rations, and the two subject shares —
   and `styles/magazine/art.json` states them. A style without the row keeps the law's own
   defaults, so an older style document still loads.
4. **The readable-type sampler moves to the contracts layer.**
   `flow/type_ground.py` → `contracts/type_ground.py`, unchanged in behaviour, because the
   critic may import the contracts and never the flow (`pyproject.toml`, "The curated critic
   reads only the contracts, never the flow"). The composer and the judge now measure the same
   ground with the same function: ORDER.md P2 says one sampler, and a second one would let a
   box pass one and fail the other. `flow/shape_layout.py` and `flow/pick_and_crop.py` import
   the new module; no other flow line changes.
5. **Every finding rides the one carrier (C2).** `critic.checks.Judge` gains three optional
   documents — `style`, `editorial`, `facts`. A judge handed them adds the art findings to
   `axis_findings`, which `flow/book.py` already writes onto the plan's `findings`. So the
   review page (`dev/review.py`) and the colophon read the judge's findings the way they read
   the composer's, and the judge touches no flow line to do it. A judge built with axes alone
   states the checks and no art finding: it has no facts, so it would report every picture as
   unmeasured. The two product call sites pass the documents
   (`services/curated_compose.py`, `scripts/edition_reel/compose_days.py`).
6. **A face role is measured like a type role (closes G13).**
   `contracts/rules.py:check_style_fonts` read only `style.types`, so a cut that printed
   through `faces.roles[scope][role]` — a movement's display or numeral face — shipped with no
   metrics table and nothing refused it. The rule now reads both rows. The empty cut id
   (`faces.roles.house.native`) means "no face ships, the stack's tail sets it", and owes no
   table.
7. **The reader can read every code.** `words.json` states a `reason_text` row for each new
   code, and a `colophon.reason*` label pair for the codes that name an item, so the back page
   can count them the way it counts the editor's reasons ("printed here, not hidden").

## The findings, and what each one reads

| code | the law | read |
|---|---|---|
| `ghost.moved` | §1, "Tolerance: zero" | the head's words, the head's rule and the folio's row, against the edition's modal skeleton |
| `ghost.face_changed` | §1 | the size and the cut of each piece, against the modal |
| `ghost.absent` | §4, "a thin running head after" | one finding per run of pages with no running head; a page that states a flag (`masthead`) is an opener and owes none |
| `ghost.hand_changed` | §1, §8 | the modal furniture cut against `faces.roles.house.furniture`; one edition-level finding, because the cause is one row |
| `lineage.untraceable` | §2 | every stated hex on a primitive (`FormMarks`) and every colour of a page's own palette, against the house tokens, the Looks and the palettes of the pictures that page prints |
| `lineage.unmeasured` | §2 | one count of the pages whose palette could not be traced because their pictures carry none |
| `legible.below_floor` | §2, §8 | the run under its glyphs, through `contracts/type_ground`, with the scrim the plan states |
| `legible.unmeasured` | §2 | one count of the runs on a picture with no measured cells |
| `ma.unplanned` | §6, design §13 | the largest empty rectangle of the page's content box, over the stated share, on a page that declares no air |
| `numeral.over_ration` | §3 | numerals per spread |
| `numeral.unstated` | §3 | a numeral with no number and no item |
| `native.over_ration` | §8 | primitives cut in a `native` face, per page |
| `dominant.split` | §6 | the two largest still-bearing pieces of one kind on a page |
| `fitted.ellipsis` | §8 | a title ending in an ellipsis |
| `hidden.over_subject` | §5, §8 | a type or numeral box over a measured subject the page does not mask |
| `stills.subject_cut` | §8 | a still's crop that leaves out part of the measured subject |
| `movements.stock_breaks` | §4 | the pages that print one flag, against the ground the movement's opener set |
| `movements.interrupted` | §4 | a flag's pages with another movement's page between them |

## Consequences

- **`ma.unplanned` states 20 %, not the law's 25 %.** The law's 25 % is the ceiling on a
  page's *total* emptiness (design §13). One contiguous void at a fifth of the page is already
  waste on a page an art director would publish; at 25 % the rule missed page 8 of 1 December,
  which the morning review called an empty half page. The number is a row: it moves back
  without a code change.
- **The judge costs about 20 ms on the 15-page 1 December plan**, once per composed candidate,
  because the carrier is written inside the composition walk. That number is measured on the
  real day; the count of candidates per edition is not measured here (see the exit).
- **Two flow files import the sampler from the contracts.** This is a move, not a rewrite:
  `contracts/type_ground.py` is `flow/type_ground.py` with its docstring's first paragraph
  rewritten, and no behaviour changes.
- **The subject rules need a fact the plan does not always state.** `hidden` refuses only when
  the picture states no mask, because "the type behind the figure" is a layer the plan does not
  name; a page that draws the mask in front is out of this rule's reach until the plan states
  the layer. The judge says so with `legible.unmeasured`'s sibling counts and in the exit, not
  by guessing.
- **The house hand and the folio disagree today.** `faces.roles.house.furniture` is
  `newsreader-400-opsz16`; the folio's type role sets `fraunces-600-opsz44`. The judge states
  it once as `ghost.hand_changed`. Which row is right is a ruling for the faces' owner
  (foundations), not for this lane; nothing else in the paper changes either way.

## Not built

- The plan states no *layer* for a run that sits behind a subject ("the figure in front"), so
  `hidden` cannot accept a masked poster's numeral by reading the plan; it accepts it only by
  the picture's own mask. A typed layer field on `Primitive` is the next step.
- A page's flag is read from what prints (`head:*`, `masthead`), not from the plan's section
  rows: `Page.section` is empty on the 1 December continuation pages (10, 11), which is why
  the flag had to come from the words. C5 (desk character as data) is what closes that.
- No rule refuses a paper yet, by decision 2.
