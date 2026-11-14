# ADR-0072 amendment 03: non-consuming devices

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner.** This decision is not proof of implementation; the
  changes and rendered evidence below remain required before the capability is claimed.
- **Date:** 2026-11-11.
- **Amends:** [amendment 01](0072-amendment-01-vocabulary.md) §1a item 5 — "nothing is printed twice
  and nothing silently disappears". It **narrows** that invariant: a source block consumes its
  position once, and a labelled device that repeats it consumes nothing. Everything the invariant
  says about source blocks stands. It does not amend ADR-0072 itself.
- **Related:** [ADR-0065](0065-summary-placements-are-pointers.md) — **proposed, not approved:
  guidance, not behaviour.** ADR-0045 (a contents block points at later sections), ADR-0075 / Q33
  (an image repeat is suppressed), ADR-0073 (the printed page is the witness), `docs/studies/slice-state.md`.
- **The word "device" is already taken twice.** ADR-0067 means a page shape with measured rows;
  `stance/stances.py` means a closed set of page treatments that already includes `pull_quote` and
  `statistic`. This draft means **the class of `Repeat` records** only — the existing code name.

## Context

A device exists: `ledger.Repeat{item, block, device, text, value}`. `pull_quote` and `figure` carry
it; `intent/plan.py` draws it as a region above the reading flow, and `_compare_drawn_repeats` reads
its label back from the page. The intermediate surface (`scripts/slice/surface`) prints it labelled:
"repeated from the text".

Three things are unsettled. A pull quote is not a printing of its paragraph — but nothing states
that as a rule, and the refusal for a repeat whose paragraph never printed exists with **no test
exercising it** (amendment 01 §5 already lists `repeat-missing` among the ledger falsifiers with no
test). A teaser or front-page invitation has no emitter in `intent/`; ADR-0065 describes it and is
**proposed**.

## Decision

1. **A source block consumes its source position once.** `emission_ledger` walks the source in
   order; `_compare_reading` requires each block once, in order, with its full text
   (`missing`, `count`, `order`, `duplicated`, `text-truncated` all refuse).
2. **A device consumes nothing.** It is not a block: it appears in no page `ranges`, adds no row to
   `ledger.reading`, and therefore cannot stand where a block should. It is drawn *on top of* the
   flow, and the page pays its rows — a display repeat is a placed block, not furniture.
3. **A device's text is verbatim and attributable.** It is a contiguous substring of the text the
   cited block prints (`ledger.repeat-not-in-source`), and it names that block and the item it came
   from. The cited block prints **in full** — a clipped printing is already
   `ledger.text-truncated`, so the device inherits a condition the ledger holds.
4. **A reader must be able to tell a device from a separate story.** That is the requirement. **How it
   is said is not fixed here.** Typography, quotation marks, attribution and a clear link can each
   carry it, and different devices may say it differently; a literal label on every pull quote is
   diagnostic machinery on a page that should feel editorial. The exact treatment is decided in the
   rendered design experiment and its review, not in this amendment.
   **What exists today:** the intermediate surface prints a label (`REPEAT_LABEL`, checked by
   `ledger.drawn.repeat-unlabelled` / `-mismatch` / `-extra`); the product reader draws no marker, so
   ADR-0065's negative consequence still holds. The clause's test is therefore *"can a reader tell
   them apart"*, judged on a rendered page — not *"is the string present"*.
5. **A device may not replace the passage it quotes.** If the cited position does not print, the
   device is refused: `ledger.repeat-not-in-source` with `why: "no-source-block"`
   (`_source_text` reads `ledger.reading`, which holds only printed blocks). A device standing in
   for a passage that did not print is a loss dressed as an ornament, and the ledger refuses it.
   The rule exists today; **no test proves it**.
6. **A device never inflates source coverage and is never counted as a printed source block.**
   `Segmentation.accounting` walks segments and their block indices; a device is not among them, so
   `source`, `printed` and `excluded` are identical with the device on and off — structural, which is
   what makes clause 2 checkable rather than a promise.
7. **A teaser or invitation points at something that does print, and names a destination the reader
   reaches.** Both mechanical:
   - the named material prints in this edition (a held story is not a destination) — clause 5's
     refusal, reused;
   - the stated destination is the page where that material prints. A cue already resolves its
     destination from the continuing block (`plan.jump_out`, `jump_out_block`) and refuses a drawn
     page without it (`page.jump-missing`) or with a different one (`page.jump-mismatch`). A pointer
     device reuses that shape: two codes, `page.pointer-missing` and `page.pointer-mismatch`, in the
     existing family, read from the drawn page in `intent/report.py`. **Tentative examples, not
     vocabulary:** no emitter exists, so neither code is registered, and neither is adopted. When a
     real pointer is implemented, write the counterexamples first, decide which module owns the
     validation, and name the codes from the actual failure and enforcement point.

## What this does not authorise

A device as a substitute for a printing. A device for material the edition held. Trimming in the
middle of a sentence and calling it a quotation. A second, unlabelled voice: a device quotes, so it
is attributable, and one that cannot name its source is prose the composer wrote. A picture treated
as a device — Q33 suppresses a repeated picture, and this amendment does not reopen it: an image
consumes, a text device does not.

**Why the narrowing is bounded.** "Nothing prints twice" exists so a reader is not given the same
words twice as if they were two things. A device does not claim two things: it is recognizably a
device, cites the block it came from, its passage prints in full in the same edition, and the counts
do not move. The reader-visible treatment is not required to use a literal label. Remove any of these
conditions and the device is no longer justified by this exception.

## The claims, and the tests that prove them

| # | claim | test | state |
|---|---|---|---|
| 1 | a device's text repeats its paragraph and the paragraph prints in full | `test_a_multi_sentence_paragraph_prints_in_full_and_the_quote_repeats_it`, `test_a_figure_repeats_its_clause_and_the_paragraph_still_prints_in_full` (`test_composition_intent.py`) | exists |
| 2 | a device is labelled on the drawn page | `test_composition_ledger_boundaries.py` `ledger.drawn.repeat-unlabelled` | exists |
| 3 | **negative:** a device whose passage is not printed is refused | `test_a_device_whose_passage_is_not_printed_is_refused` — assert `ledger.repeat-not-in-source` with `why: "no-source-block"` | **not proved by any test today** |
| 4 | a device adds nothing to the accounting, and nothing to `reading` | `test_a_device_adds_nothing_to_the_accounting` — the same contract with the device on and off, and the two `accounting` maps compared | new |
| 5 | a device that prints is not counted as a source block | `test_a_device_is_never_a_printed_source_block` — `ledger.reading` byte-identical with the device on and off | new |
| 6 | a teaser whose target is held is refused | `test_a_teaser_whose_target_is_held_is_refused` | after an emitter exists |
| 7 | a teaser names the page its target prints on | `test_a_teaser_names_the_page_its_target_prints_on` (drawn page) | after an emitter exists |

Tests 3–5 need no new rule, only an assertion about behaviour already written. Tests 6–7 wait on an
emitter.

## What this needs (and cannot state as true today)

1. **The product reader draws no label.** Clause 4 is true on the intermediate surface and false in
   the product. Either the reader gains a marker, or the clause is limited to the surface — a
   reader-visible change belongs in its own ADR, not here.
2. **A teaser has no emitter.** `intent/` has devices for emphasis, none for pointing: ADR-0065
   gives the semantics and stays proposed. The production contents and brief blocks (ADR-0045) exist
   and print nothing when their only permitted target has nothing (ADR-0072 §5b).
3. if a pointer is implemented, its codes are named then from the failure and the enforcement point -
   today `page.pointer-missing` / `-mismatch` are examples, and deliberately not in `RECORDED_CODES`;
   amendment 01 §5's register test (emitted ⊆ declared) is what keeps them declared.

## What would make this amendment wrong

- A device printing while its passage does not, on any artifact. Clause 5 then was decorative.
- A device that the accounting counts, or that appears in `reading`: clause 6 was assumed, not held.
- A reader who takes a labelled pull quote for a second story, or a teaser for a short one. That is
  a judgement about the label's adequacy, and no test here measures it.
- A teaser naming a page number on a phone, where the paper has no page numbers a reader can turn to:
  clause 7 satisfied mechanically and false to a reader.

## Alternatives considered

- **Let the device be its own placement kind (ADR-0065's summary placement).** Rejected here: that
  is page placement with a row charge; this amendment is about accounting, not layout.
- **Exempt repeats by count ("at most two devices per page").** Rejected: a cap makes a duplicate
  legal twice instead of never, and would let a device replace a passage in the same edition.
- **Treat a device as an exclusion, like a repeated picture.** Rejected: an exclusion is a picture a
  reader did not get (Q33). A device is text a reader gets twice on purpose, labelled — the opposite
  of a loss, which is why it carries the four conditions above.
