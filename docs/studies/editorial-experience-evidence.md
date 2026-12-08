# What the editorial-design research adds, and what we already had

> **Status:** a reading of the research the owner commissioned (magazine and newspaper layout practice: SND, Poynter,
> MagCulture, AGI, Reuters Institute 2026, plus the curiosity/transportation psychology). It is **evidence about craft**, not a
> specification. `docs/paper-north-star.md` remains the direction; where this document and the north star disagree, the north
> star wins, and this document says why it agreed.

## The one sentence worth keeping from it

> **Design a reading journey, not a pile of articles.** A good publication reduces uncertainty about *where to look, what
> matters, what to read next, and when the experience is complete.*

That is the same claim as the north star's six beats — invitation, orientation, immersion, surprise, rest, return — stated in
design-practice terms. It is confirmation, not news. **The news is in the parts our paper does not have at all.**

## What it confirms, with the number that settles it

| the research says | our state tonight |
|---|---|
| hierarchy: something must be first, something enormous, something quiet | the front opens with the story at **100% fill**; roles are `front · reading · close` |
| do not make every story shout — contrast needs quiet around it | every page is **the same shape**: two columns of one story (0 pages hold more than one item) |
| whitespace is a pacing tool | a short page is legal (ADR-0060) and is now **stated**, not accidental |
| material honesty: photography for specificity, illustration for interpretation | no invented caption, quote or figure; a picture's credit is being restored (`DK0329`) |
| the ethics test: never disguise ads as journalism, never bury what the reader came for | **validated tonight**: a sponsor's banner and a publisher's promo are excluded *with a record* (`DK0327`, `DK0331`) |
| no infinite feed; completion is part of the product | editions are **bounded** (4–16 pages) and the close page exists — but it does not yet *say* the reader is done |

## The three things it adds that we lack

### 1 · Pacing is a **sequence** objective, not a page property

The research's attention curve — alternate demanding and easy, long and short, text and visual, heavy and light — cannot be
satisfied page by page, because no single page knows its neighbours. Our composer fills each page greedily and measures fill; it
never asks whether three pages in a row are the same density. **That is why the paper feels long instead of paced**, and it is
the single most honest diagnosis of "a copy-paste of articles" we have.

### 2 · A page answers **seven** questions, and ours answers three

| layer | the reader's question | ours |
|---|---|---|
| brand | where am I? | ✓ masthead, running heads, folios |
| importance | what matters most? | ✓ one thing leads |
| story identity | what is this about? | ✓ head, deck, byline |
| entry | can I start quickly? | ✓ opening paragraph; a pull quote is unbuilt |
| **navigation** | **where else can I go?** | **✗ no index in the ordinary case** — the briefs page exists only when something is held |
| depth | is this worth staying for? | ✓ body type, measure, plates |
| **closure** | **what now?** | **✗ the close page prints counts, not a completion** — no "you are caught up", no forward door |

### 3 · Curiosity is not withholding

> *"I understand enough to care, but not enough to feel finished."* — versus clickbait, *"I am withholding the basic fact you came
> for."*

We print the source's own head and deck, so we cannot invent a tease — but we **choose which story leads and what the front
states**. That choice carries this test.

## What to ignore, and why

- **Recommendation engines, personalised feeds, notification cadence.** The research is clear that personalisation solves
  *relevance* and not *ritual*, and its own example is damning: more than half of `myFT` users visited the feed **once in 90
  days**, while email digests did the work. We are not building a feed; we are building a paper that arrives. The pin is the
  relevant control, and it exists.
- **Exact figures from studies** (104px, 52–62 characters). The north star already demotes them to one study's measurements.
- **"Print is better than digital" claims.** The research itself hedges; what transfers is *bounded packages, visible progress,
  stopping cues*, not the medium.

## What we adopt, concretely

1. **The edition is an attention curve** — a sequence-level check that flags three consecutive pages of the same density or the
   same shape, and a plan that can *choose* a quiet page rather than run out of material. (`DK0340`)
2. **The index page in the ordinary case** — what leads, what is inside, what was held, in less than a page. This is the
   navigation layer, and it is the cheapest thing on this list. (`DK0340`)
3. **The close says the reader is done** — what the edition did, what it held, and one way back. Completion is a feature, not a
   formality. (`DK0340`)
4. **A serendipity slot** — one item the editor's judgement puts in front of the reader because it is *worth their time*, not
   because it matches a click. It is the pin's quiet sibling.
5. **The seven-layer page as a review checklist**, used by the editorial report in the reader harness (`DK0322`) — never as a
   gate, because a page can answer all seven and still be dull.

---

## The paper as showcase or as read: the owner's question, and the ruling we hold

The owner asked the question this document's research cannot answer on its own: **should the newspaper carry long articles at
all, given the reader mode exists — and does that break the promise of a paper you can pick up and finish offline?**

**The ruling: two layers, one edition, and the layer that changes is *which stories*, never *how much of one*.**
This is not a new mechanism. The rule already in force says **a story prints whole, or it is held** (ADR-0060/`DK0300`), and the
edition already has a **page budget of 4–16** and **doors** for what it could not fit. So:

- a **showcase** edition prints **fewer stories, whole**, plus briefs, plus doors — never a truncated story, never a teaser
  invented to stand in for one;
- a **reading** edition raises how many whole stories the budget carries;
- **neither prints half a story**, so neither breaks the print promise: what is on the paper can be finished without a device.

### What the reviewer got right, and we adopt

1. **Two layers with different jobs** — the paper answers *"what matters today"*; the full read answers *"I want to spend time
   with this"*. They are not competing definitions.
2. **Length alone may not decide.** A long investigation may be the reason the reader wanted a paper that morning.
3. **A door means something different per medium** — digital: the saved article in reader mode; print: a human-readable source
   plus a link, as a convenience, never a disguise for text that was never there.
4. **No fake summaries.** Already our rule: a source with no deck states *"the source states no summary"* and invents nothing.
5. **The pin has two jobs, not one** — *"lead with this"* and *"include the full read"*. Two flags on one record; the second is
   only honoured when the full text is actually present, and otherwise the edition says what it has.

### Where I would sharpen it

- **"Compact" is not a new product; it is a smaller number of whole stories.** The moment a compact edition starts truncating,
  it breaks the print promise and the whole/held rule at once. So the setting, when it exists, is *how many whole stories the
  budget spends*, and nothing else.
- **Default: the showcase that carries one or two full reads** — the reviewer's "hybrid", which is also our current rule with the
  page budget honoured. It is the only one that answers both questions at once: *understand the day in a few minutes*, and
  *finish the story you care about without a screen*.
- **No edition-style setting until the three forms have been tried on one real morning** — full, compact, hybrid — printed as
  well as opened. A setting that has never been compared in the hand is a knob we cannot explain in one sentence.

### What this changes in the queue

The showcase does not need a new composer. It needs what the queue already holds: **a page that can hold more than one thing**
(`DK0341`), **an index** and **a close that completes** (`DK0340`), and **doors with honest per-medium states** (`DK0336`).
The showcase *is* those three, on a page budget that spends fewer whole stories.
