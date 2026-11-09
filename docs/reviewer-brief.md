# Reviewer brief: what to hand an outside pair of eyes

Copy the block below into another agent or give it to a person. It is written to make
the review **adversarial and specific**, and to stop the reviewer from grading the
legacy system or the privacy features we deliberately ignore in this phase.

Replace `<<...>>` placeholders with the current links before sending.

---

## THE PROMPT

You are reviewing a **procedural newspaper** — an aggregator that composes a daily
edition from the reader's sources and is being rebuilt so the result looks *designed*
rather than *laid out*. You are the outside judge. Do not be polite.

### What you are looking at

- `<<url-1>>` — five art directions, one A4 sheet each (Broadside, Ledger, Signal,
  Field Notes, Spread). Same story in all five.
- `<<url-2>>` — the same five rebuilt at the reading scale, each carrying a pull quote
  and a statistic.
- `<<url-3>>` — a full six-page edition in the **Broadside** stance, from real
  articles, with no photographs.
- `<<url-4>>` — the composed edition the current engine produces today, for comparison.
- Documents: `docs/adr/0070-a-paper-is-a-stance-not-a-template.md` (the decision),
  `docs/paper-stance-build.md` (the build spec), `docs/paper-pages.md` (page
  vocabulary, settings as constraints, break-up catalogue).

### The claims you are testing

1. A paper can look designed without depending on photographs.
2. Type, scale, rules, statistics and one pull quote per page carry a page.
3. The composer can choose all of it procedurally, and a "spacing banker" can end
   every page within two rows of its capacity without filler.
4. A reader would come back tomorrow.

### What to review, in this order

1. **Legibility, first and hardest.** Body type at the stated size, measure 52–62
   characters, leading, hyphenation and word spacing in justified columns. Is any
   text too small, too tight, or rivers-and-gaps? Name the sheet and the block.
2. **Curation.** Does each page have *one* thing that leads? Is there a second thing
   to look at that is not a paragraph (a number, a quote, a margin note, a list)?
   Is anything on the page decoration that could be removed without loss?
3. **Rhythm across the edition.** Read the six Broadside pages in order. Where does
   attention drop? Where do two pages do the same job? Is the close a decision or a
   stop?
4. **Empty space.** For every page: is the space *inside* a composition (a margin, a
   plate's air, a standfirst) or is it leftover rows? Leftover rows with material
   remaining is a defect; leftover rows with the material spent is acceptable only if
   the page says so.
5. **Honesty.** Is every statistic a number the story states? Is every pull quote
   verbatim, with a source line? Is any caption, deck or figure invented? On the close:
   is any body text unattributed?
6. **Would you come back?** Answer plainly, and say what would have to be true for the
   answer to be yes.

### What to ignore (deliberately)

- Privacy, "study", or research framing: this is a single-user development instance.
- The legacy composition contract (`docs/page-contract.md`, the frozen page metrics):
  it belongs to the engine being replaced.
- The reader's navigation and the app shell. Review the pages, not the app.

### How to report

Return, in this shape:

```
VERDICT: keep / revise / reject   — one sentence why

DEFECTS  (a defect is a claim the paper cannot defend)
1. <sheet/page> · <what> · <why it is a defect, not taste> · severity: high/med/low

TASTE    (a choice you would have made differently; say so, do not call it a defect)
1. <sheet/page> · <what> · <what you would do instead>

WHAT WORKS
1. <sheet/page> · <what> · <why it works>

THE ONE THING
If the team changed one thing this week, it should be: <...>

COME BACK?
yes / no / maybe, and what would change it: <...>
```

Rules for the review:

- **Cite the sheet and the block.** "The lead's second column" is a review; "the
  typography feels off" is not.
- **Separate defect from taste.** A defect breaks a stated rule or a reader's trust;
  taste is a different choice.
- **No score out of ten.** Name the fault or the strength.
- **Be adversarial.** Your job is to find what the team has stopped seeing.
- **Do not propose a redesign.** Propose the smallest change that removes the defect.
- If an artifact fails to load, say so and review what you can see.

---

## What the reviewer should be told exists but not yet built

The engine that produces these pages does not exist yet: the sheets are hand-composed
studies. Say so in the brief, so the reviewer judges the **design**, not the pipeline.
The pipeline's own proof is the stress test and the judge/critic output, which the
team can attach.

## Standing rule for the team

Every visual change ships with a screenshot of the affected sheet and the stress-test
line for it (`over 0px`, smallest type, invisible text, widest measure). No visual claim
without the picture and the number.
