> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# The north star: what an edition should feel like

> **Status:** artistic direction, January 2027. Owner-aligned; supersedes the tone
> sections of `docs/paper-pages.md` and the visual claims in ADR-0071 where they
> disagree. This document is **not** a specification. It exists so an agent that has
> implemented every rule can still ask "does this feel like our paper?" and answer it.

## The promise

> Each edition should feel like someone looked at the day's material, made meaningful
> choices, and composed a coherent paper for this reader. It should reward exploration
> and stay easy to read.

The failure we are correcting is not "the pages are wrong". Every page the old engine
made was correct. The failure is that an edition had **no author in it**: nothing led,
nothing was surprising, nothing was quiet on purpose, and nothing was worth keeping.

## The journey: six beats, as lenses rather than quotas

A paper is experienced in time, not in pages. These are the beats a reader should be able
to feel across an edition. They are **lenses for review, not a checklist the composer must
hit**: a one-page paper can invite, orient and conclude on one sheet, and a long read can
hold one beat for four pages. A page that serves none of them across a whole edition is
worth questioning; a page that serves none by design is not automatically filler.

| beat | the reader should feel | what earns it | what kills it |
|---|---|---|---|
| **1 · Invitation** | "this was made for me today" | a cover that states today in one sentence, a mark, one statistic or one line that could only be today's | a bare list of headlines; a uniform grid of cards |
| **2 · Orientation** | "I know what is here and where to go" | an index of the edition — what leads, what is inside, what was held — in less than a page | repeating the navigation three times; no sense of extent |
| **3 · Immersion** | "I am inside something" | a measure kept across pages, a plate that belongs to the story, a quote at the right moment | a jump head as loud as the opener; furniture interrupting every third paragraph |
| **4 · Surprise** | "I did not expect that" | the one turn, the one field, the one sentence at 56px, the photograph given a page | surprise on every page, which is the same as none |
| **5 · Rest** | "I can breathe" | a quiet page: one column, a wide margin, a vignette, a caption doing the reading | air the page does not explain. **A short page whose material is spent is legal** (ADR-0060) and is not a failure of rest |
| **6 · Return** | "I know how to come back" | a close that says what the edition did, what it held, what it will do tomorrow, and links into the archive | a page that simply stops |

The beats are the actual design brief. Archetypes, gesture budgets and bankers are how
we hit them; an implementation that satisfies every rule and misses the beats has failed.

## Seven experience principles

Review these, not the CSS.

1. **Invitation before information.** The opening gives a reason to enter before it
   gives a syllabus.
2. **Orientation is a page, not a menu.** The reader should be able to see the edition's
   shape — what leads, what is inside, what was held — without leaving the paper.
3. **Hierarchy is unmistakable in half a second.** One thing leads on every page. If two
   things argue, nothing leads.
4. **Rhythm is composed in waves.** Loud, quiet, loud; a turn with quiet neighbours; a
   long read that breathes. Variation by page type, never by random styling.
5. **Material honesty.** The treatment grows from what the source actually contains. A
   weak image is small or absent; a directory is a list; a photo essay is allowed to be
   pictures because the text depends on them. Nothing claims more than the material has.
6. **Daily character without losing identity.** Two editions should look like the same
   paper on different days — not the same page with different articles. The mark, the
   masthead and the craft stay; the stance may change.
7. **Reading comfort is non-negotiable.** No ambition may cost a reader a line: no clip,
   no type below the floor, no justified column under the measure, no invented text.

## What varies from day to day, and what never does

| varies | never varies |
|---|---|
| stance (Broadside / Ledger / Signal / Field Notes / Spread) | the masthead and the issue mark's grammar |
| which pages appear, and in what order | the page has an edge, a folio, a caption |
| the gesture spend (2/3/4 by length) | one gesture per page, never adjacent |
| measure (2–4 columns) | the reading floor: body large enough to read comfortably, leading that does not crowd, measure that does not tire the eye |
| the amount of picture | nothing invented: caption, deck, figure, quote |
| the close's tone | the close states what the edition did and held |

## Decisions, experiments and open questions

An agent must know which is which. Getting this wrong turns an experiment into a law.

| status | what it covers | examples |
|---|---|---|
| **Product requirement** | correctness the paper cannot ship without | no clipping; every block accounted for; paywall respected; nothing invented; archived editions re-render |
| **Artistic direction** | the felt quality we are aiming at | curated, varied, coherent; the six beats; one thing leads per page |
| **Current experiment** | what we are trying this month | Broadside without photographs; a numbers page; the close as a letter |
| **Open design choice** | deliberately undecided, to be settled by evidence | how a stance is chosen; whether stances vary by day; whether the field is one per edition or one per section; whether a photo essay may run on a text-led paper |
| **Proposed implementation** | one way to build it, not the goal | the banker, beam search, the frozen composition artifact, the replacement seam |

If a number appears in a proposed implementation and is not in the reading floor above,
it is a proposal and may be challenged.

## Creative acceptance, separate from correctness

Every slice, PR and review answers **two** questions. Passing the first never implies the
second.

**Correctness** — mechanical, gates the merge:

- every source block printed once, or named as held/omitted with a reason;
- nothing invented, nothing unattributed;
- no clipping, no page over the foot, no horizontal scroll at phone width;
- navigation and keyboard order follow the reading order;
- an archived edition re-renders from its frozen composition.

**Experience** — human, gates the *direction*, reported in the same review:

- does page one invite? name the sentence or image that does it;
- can you tell, in half a second, what leads?
- is there one moment you would screenshot, and one page you would have cut?
- does the edition change pace in proportion to its length (a one-page edition cannot and need not), and is any quiet page quiet on purpose?
- does a dense day look different from a sparse day **without** looking worse?
- would you open tomorrow's?

A change may pass every gate and still be refused on the experience questions. That is
the correct outcome, and it is a design decision, not a test failure.

## The visual reference index

`docs/studies/index.html` — the tracked, labelled set, which **begins with the
owner-aligned direction** (`docs/editorial-direction.md` and the seven studies it links)
and marks the newer five directions as exploratory. `docs/archive/workbench-reuse.md` lists what
the workbench already proved and what must not be copied. Each entry says what it is, what it
proves, what it does not, and whether it is chosen, exploratory or rejected; and whether
it is hand-composed or procedural. **A study is evidence about a look, never about a
composer.** The index is the starting point and the curated record, not an exclusion list:
if a useful earlier study is missing from it, add it rather than dismissing it.

## What this document supersedes

- The "committed look" table in `docs/paper-pages.md` (13.5px body, 9px captions, 86px
  display) was too small to read comfortably and is superseded. The replacement is
  **guidance, not law**: 15px body at 1.5 on the A4 study, never below 10.5px for anything
  a reader reads, and a display size chosen for the page. **104px and 52–62 characters are
  one study's measurements** — they must be tested at the actual viewport and the reader's
  own text settings, not treated as universal requirements.
- "One pull quote per page" is a proposal, not a principle. The principle is: **a page
  may carry one device, and it must earn it.** A quiet page with no device is legal and
  sometimes right.
- The single "house direction" question stays open. Broadside is the current experiment
  because it is the hardest case (no photographs), not because the paper is decided to be
  type-led for ever.
- Anything in the ADR or build spec that reads as settled design is a proposal until an
  edition ships under it and survives a week.
