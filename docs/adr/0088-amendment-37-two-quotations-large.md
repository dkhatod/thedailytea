# ADR-0088 amendment 37 — two quotations large, the rest read in the measure

| | |
|---|---|
| **Status** | Proposed (drafted with the code; a human accepts it) |
| **Date** | 14 December 2026 |
| **Amends** | ADR-0088 (the curated engine), ADR-0113 §2 (the page's one accent rule) |
| **Owns** | How many of one story's own quote blocks print as display quotes: `contracts.editorial.QUOTE_DISPLAY_SHOWN`, `contracts.style.Style.quotes_displayed`, `editor.quotes`, `Feature.quotes`, `critic.rules.membership.quotes` |

## The finding (measured on the 14 December sheet)

`harness-local/evidence/edition-reel/latest/day-2026-12-01-a4.png` (a4, 41 pages, engine
`05a42ac2`) prints **eleven** display quotes for one story, `ae884000…` ("Everything is Awesome",
a Substack testimony), across pages 24 to 29: 3 + 3 + 2 + 2 + 1. Every one of the source's
eleven `<blockquote>`s was promoted: `flow/column_items.py` prints a `quote` body block through the
style's `quote-block` (rule, 22 px text, rule), and the pour had no rule about how many.

Each display quote carries 24 px above and 12 px below and may not break, so a quote-dense story
compounds air and fragments its columns. On that sheet the page 26 that started the lane leaves
**363 px** of the page empty beside two of them, and the sheet's own slack is **2 668 px over 41
pages** (worst page 637 px, five pages over 200 px); the sibling night is worse (3 461 px).

The count was already measured and carried nowhere: `LongRead.quotes` counted the blocks
(`editor/longread.py`) and `grep -rn '\.quotes\b'` found no consumer.

## The decision

**A reader sees at most `quotes_displayed` of a story's own quotations set large.** We will:

1. State the number once, as `QUOTE_DISPLAY_SHOWN = 2` in `contracts/editorial.py`, and carry it on
   the style row `Style.quotes_displayed` (default 2, `ge=0`). The editor falls back to the
   constant when it cuts without a style, so a hand-built plan and a real paper agree.
2. Decide it in the editor, per story: `editor.quotes.quote_display` takes the first
   `quotes_displayed` quote blocks in reading order and states `art.quotes_displayed` with
   `{quotes_displayed, quotes}` — `quotes_displayed: 2 of 11`. The decision travels in the plan on
   `Feature.quotes` (`contracts.quote_display.QuoteDisplay`), whose one accounting rule is
   `shown + len(inline) == quotes`: every quote block prints large or inline, once.
3. Print the rest **inline**: the same words, the body's block, a paragraph's gap, no rule, and no
   attribution the source did not state.
4. Let the **pull quote keep a slot**. A 12-36 word quote block IS the pull quote where the author
   set it (ADR-0088 amendment 11 / owner decision 23), so it takes one of the display slots and the
   last non-pull block gives way. The knob is a page limit; an exemption for the pull quote would
   make it not one. `pull_slot` in the reason names the block, so the colophon can say why the
   second large quote is not the second in reading order.
5. Judge it: `critic.rules.membership.quotes` fails a page that shows more than
   `Style.quotes_displayed` for one story (`quotes.over_cap`, naming `shown` and `cap`), with
   weight 40 in `critic.badness`. A style that allows three is judged by three.

The scope is every feature body the flow pours (`mode == "full"`), not only paced long reads: on
the measured sheet the offending story is refused pacing (`art.long_read_unprinted`) while the flow
still printed its body over six pages, so a cap wired to `LongRead` alone would have changed
nothing there.

## Consequences

### Positive

- A quote-dense story stops fragmenting its columns; the sheet's slack falls where the eleven large
  quotes were, which is the measurement this amendment is judged by (`scripts/edition_reel/pages.py`
  before and after, same day, same frame).
- The number is data: a paper may print one or three, and a designer sees the row.
- The decision is in the plan with its reason, so the colophon can explain it and a critic can fail
  it. Before this amendment the treatment was an accident of the source's markup.

### Negative

- On a story whose in-place pull quote is late, the second large quote is not the second in reading
  order. That is the price of the knob being a page limit, and `pull_slot` records it.
- The critic finds a display quote by the rule its group prints. A style whose `quote-block` prints
  no rule is invisible to the rule, and the page kit says so.
- A style that sets `quotes_displayed` very high restores the old density deliberately; nothing
  stops it, because the row is the paper's.

### Neutral

- `LongRead.quotes` keeps its meaning and now reads `editor.quotes.quote_blocks`, so the paced read
  and the cap can never disagree about how many quotations a story holds.
- `flow/page_primitives.py` stamps a box item's `kind` and `block_index` on its text primitive, as a line run
  already did. The plan grows in truth, not in shape: no new field, and the reader ignores both.

## Alternatives considered

- **Cap in the flow, no plan field:** ten lines and no contract. Rejected: the critic could judge
  only typography (a pour that ignores the style would look the same as a style that allows three),
  the decision would have no reason channel, and curation would sit in the procedure.
- **`Primitive.quote_display: bool`:** the most direct signal for the judge, but it grows the
  page-plan contract and the frontend type for one rule's benefit.
- **Count display quotes by type size:** no plan change, and false positives for a style that sets
  its quote block at the body size.
- **Exempt the pull quote from the cap:** rejected as above — it turns a page limit into a habit.

## What this amendment does not cover

`prints_full` (`editor/longread.py`) called seven of that day's sixteen features "prints as a row"
while the flow printed their bodies; the offending story is one of them and lost its pull-quote with
that reason. That is a pacing defect with its own consequences (pull-quotes, page count, the truth
of the reason) and it is not fixed here.

## References

- `harness-local/agent-workflow/briefs/quote-cap.md` — the manager's brief.
- `harness-local/agent-workflow/evidence/quote-cap/DESIGN.md` — the design packet and the
  before/after plan.
- [Page kit §7.3a](../curated-edition-page-kit.md#73a-how-many-of-a-storys-quotations-print-large) —
  the rule, its number and how to check it.
- [Art direction](../art-direction.md) §"News is a calm reading experience" — why two.
