# ADR-0120 — A desk states its page cap; the print frame decides the words

> **Numbering.** First numbered 0118 on 2026-12-01. Renumbered 0120 the same night:
> ADR-0118 is connected accounts and the Spotify plugin, which reached `main` first.

**Status:** accepted (owner rulings D128, D131, D134, D138; 1–2 December 2026).
**Amends:** ADR-0088 (the curated engine's contracts) — no shape changed; one typed field that
already existed is now read. **Touches:** `docs/curated-edition-design.md` §13.

## Context

The owner ruled that a News article prints on at most two pages ("3 becomes too much"), that
the editor cuts it at a paragraph or section boundary on its second page, that it ends in a
chapter close, and that More states the cut. The engine had no page rule at all: `max_pages`
lived only inside a score term whose branch was dead (`contracts/main_opener.py:47` clamps it
to 2, so `pages <= 2` was always true), the body was sliced by a fill-chosen `end_block`
(`flow/feature_sections.py:432-434`, `flow/printed_body.py:36-37`), and the only hard page
bound was the whole edition's `PAGES_ALLOWANCE` (`flow/pour/pour.py:144`). Measured before the
change, over five real nights and both frames: eight reading bodies, five of them longer than
two pages, the worst six pages of the same story on the phone.

At the same time the owner retired the separate Long reads section: with it off, every article
routes to News. The two rulings only agree if a desk states how long its stories may run.

## Decision

1. **The desk owns the cap, in data.** `DeskRecord.page_cap` — a typed field that already
   existed and was read nowhere — states the pages one of that desk's reading pieces may print.
   `styles/magazine/desks.json` sets `news: 2`; the Long reads desk states none. No Python line
   names a desk, so a new desk or a reader's choice is a row.
2. **The cap is measured on the printed paper, never estimated.** `flow/compose_settle.py`
   counts the pages a body's own paragraphs print on and, while the body exceeds its desk's cap,
   moves its end to the next earlier ending the editor stated (`cut_trace.lower_caps`), then
   recomposes. It lands on a paragraph or section boundary, never mid-paragraph. The plan states
   `layout.page_cap {item, desk, cap, pages, from_break, to_break, over_cap}` once, on the paper
   the reader gets.
3. **The reading floor outranks the cap.** `lower_caps` can only reach the editor's legal
   endings, so a cap no legal ending fits leaves the body as it printed and states `over_cap: 1`.
   A story is never shortened below `min_printed_words` / `min_printed_paragraphs`.
4. **The print frame decides the words; every later frame lays them out.** `flow.book.compose`
   takes `cut_ends` (the print frame's `printed_cut_ends`), the settle seeds its caps with them,
   and a frame that received them re-decides nothing — no cap, no fill ladder. The service's
   frame loop and the station's `bundle_of` compose the first frame first (the style's own
   order; its first frame is the one the edition counts its pages on) and hand its ends on. The
   same story prints the same words on paper and on the phone, over as many pages as they take.
5. **A cut story closes like a chapter.** Among the endings that print inside the cap, the
   deepest SECTION end (the author's divider, a change of subject, the lines before a subhead —
   `contracts/breaks.py`) wins over the deepest mid-section paragraph.
6. **More states the continuation, once.** `flow/more_cuts.py` names each cut story whose body
   the paper poured, with the minutes printed and the minutes in full read from the ledger keys
   `item.<id>.cut.<cut_id>.printed/.total`; `flow/more_row.py` states the reason
   `article.cut {item, desk, printed_min, total_min}`. The story's own last line reads
   "Printed {printed} of {total} min · continues in More" (`words.json`).

## ADR-0117 (an item prints once), and the continuation row

A cut item **is** printed: its first pages are on the paper. Its More row is the *same item's
continuation*, not a second print:

- the row carries the item's own id and no second copy of its words;
- `printed_ids` still answers "did this item print?" (once — the paper's pages carry it), and
  the pool/ledger paths still skip every printed id, so nothing is added twice;
- the row is counted once, on the back page's own counts (`more.items`, `more.desk.<id>`), which
  is what a front's "+N more" already counts;
- a story that printed as a brief row was never cut: it is not named, so it can never appear
  twice.

The invariant is pinned by `backend/tests/test_curated_more_cuts.py`.

## Consequences

- The paper's reading pages obey the owner's rule on every frame, and the reason is on the plan.
- The phone prints the sheet's words; its page count may differ, and a body's phone page count
  is no longer a fit question the composer decides.
- A desk that wants a different length states a different `page_cap`; a desk that keeps long
  reads states none.
- `flow/critic/rules/cuts.py` still reads `max_continuations` for the judge's own page rule; with
  `lead_max_continuations: 1` in `rules.json` the judge and the composer state the same number.
- The editor's `desk_plan` print rule ("only a lead or a feature desk sets the article's body")
  is mirrored, deliberately and with a comment, in `flow/more_cuts.BODY_FORMATS`; the two must
  move together, and the test above fails if they drift.
