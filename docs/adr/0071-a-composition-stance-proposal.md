# ADR-0071: a composition stance — a proposal, not a template

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

> **Renumbered.** This ADR was drafted as "0070", which collides with
> [ADR-0070](0070-a-body-prints-only-when-it-is-whole.md) — accepted: *a body prints only
> when the paper can prove it is the whole post*. Any earlier reference to "ADR-0070"
> means **that** decision; this document is **ADR-0071**, the composition stance
> proposal. Both numbers now exist and mean different things.

> **Amended by [amendment 01](0071-amendment-01-the-ambition-stands-the-prescription-becomes-experiments.md).**
> The ambition stands — one edition-wide voice, a job for every page, material honesty, frozen decisions, and a real proof
> loop. **The prescription does not:** gesture budgets, required roles, exact type sizes, the banker's ordering and the
> critic's negative labels are **candidate techniques and experiments**, not obligations the paper must satisfy. Read the
> amendment before implementing anything from this document.

**Status:** **accepted by the owner, as amended** (2026-11-11). **Date:** January 2027. **Owner:** Dhruv.
**Supersedes:** nothing. **Constrains:** the composition engine that replaces
`app/composition/` (the legacy solver) — not the reader's views, which stay.

**Read the artistic direction first:** [`docs/paper-north-star.md`](../archive/paper-north-star.md)
records the promise, the six beats of an edition, the experience principles and the
creative acceptance criteria. This ADR is the *decision*; the north star is the *feel*.
Where they disagree on a number, the north star's reading floor wins, and anything marked
"proposal" below may be challenged.

## Context

The current engine is honest and complete: every block printed once, every page
measured, every hold named, a ledger and a hash. It is also uniformly dull. Measured
against a reader, the failures are not correctness failures:

1. Every page has the same shape — a headline, two or three columns of 13px text, a
   rule. The composer fits material; it does not *decide* what a page is for.
2. The page has no second voice, no statistic, no pull quote, no margin. Nothing on
   it invites a second glance.
3. There is no type scale worth the name: three sizes, so every page argues at the
   same volume.
4. Text is set small (13.5px), justified in narrow columns, without hanging
   punctuation or a baseline grid. It reads like a web article with a serif.
5. A page that runs out of material prints air, and a page that runs out of rows
   clips. Neither is a decision.
6. The look is one look. There is no way to say "today's paper is severe" or "today
   is for pictures", and no way for a reader to choose.

Five art directions were built as studies from the same material (Broadside, Ledger,
Signal, Field Notes, Spread). They proved that the *grammar* is what makes a paper
feel curated — not the palette. This ADR records the grammar, the craft rules, and
what the engine must gain to produce it procedurally.

## Decision

**A paper is an edition-wide stance plus a sequence of named pages.** The composer
chooses the stance from the material, earns each page from the material, spends a
gesture budget, and proves the result. Presentation is data; nothing lives in a
template.

### 1. Stances

A **stance** is a small, human-authored grammar: the type scale, the permitted page
archetypes, the colour, the crop ratios, the air budget, and which devices may
appear. Five exist as studies and are the initial set:

| stance | personality lives in | signature devices |
|---|---|---|
| **Broadside** | the type | 104px display, reversed band, placard index, no photographs |
| **Ledger** | the count | tables, tabular figures, dot leaders, fill chart |
| **Signal** | scale and the mark | near-black, 98px, generated issue mark, one idea a page |
| **Field Notes** | the margin | vertical running head, italic title, margin notes, vignettes |
| **Spread** | the picture | plate across the measure, three columns, index foot |

A stance is chosen **per edition** and frozen with it, so an archived paper keeps its
voice. A reader may re-roll the stance before printing; the choice is recorded. One
edition-wide voice is the default (the owner's earlier decision); per-section stances
are a later setting, not a first build.

### 2. Page archetypes

Seven, each with required furniture and a refusal (see `docs/paper-pages.md`):
`front`, `feature`, `reading`, `catch-up`, `briefs`, `department`, `close`, plus the
`turn` (one per edition) and the `photo essay` (one per edition, when the text is
reliant on the pictures). Each page records the role it earned and the reason.

### 3. The gesture budget

A gesture is a page that spends attention instead of carrying it. Budget by length:
2 gestures up to 6 pages, 3 up to 16, 4 beyond; never adjacent; earned by the
material; frozen with the edition. Scarcity is what makes a gesture mean something.

### 4. Blocks and the leftover

A block is a promise the reader makes: the section, the items, the presentation. The
space a block does not spend is the composer's, and must be filled or explained
(`short-for-material`). Every forced choice is recorded as `pinned-by-owner`. A
conflict refuses the later block and names both.

### 5. The craft layer (this is the ADR's centre of gravity)

The engine must produce these, not merely permit them:

- **Type scale, ten steps:** 15px body/1.5, 13.5 brief, 18 deck, 24 second story,
  30 section, 46 page title, 68 feature, 104 display, 112 turn, 10.5 caption floor.
- **Measure:** justify only above 2.4in; below that ragged right. 52–62 characters.
  `word-spacing: -0.01em` with hyphenation; never letterspace lowercase body.
- **Baseline grid:** every rule, picture edge, caption and column sits on the grid.
- **Hanging punctuation** at the column edge; a hanging quotation mark on a pull
  quote.
- **Pictures:** whole columns only; role-fixed crops (plate 3:2, cover 1:1, video
  16:9, portrait 4:5, band 21:9); top and bottom on baselines; caption inside the
  picture's block with the credit right-aligned; no upscale below 300px; no picture
  between a headline and its deck; one picture per page except the photo essay.
- **The spacing banker:** before composing a page, the composer chooses what it will
  spend to end it cleanly — a pull quote whose removal balances the columns, a
  margin note (4–6 lines), a statistic (3 lines), a subhead with clearance (2 lines),
  or air with a reason. It reaches for these *before* it stretches a column or
  prints a gap.
- **Pull quotes** are verbatim sentences from the story, one per page, set at 1.6×
  body, spanning the measure, used for balance.
- **Statistics** are numbers the story or the edition already has, lifted to 44–120px
  with their clause and a source line. Never derived for drama.
- **Column ends stagger** by 3–6 lines; no widow (a page or column ending on one
  word); no two adjacent columns ending within two lines.

### 6. Curation stays procedural

The aim is a paper that looks good **every time**, not a paper that needs a designer
each morning. Procedural here means: material profile → stance → archetype sequence →
page composition with a banker → fit pass → proof. Nothing is placed by hand; the
hand is in the stance file, the scorecard and the critic, all of which are data.

The proof loop already exists and is the contract:

- **judge** (`experimental/judge.py`): coverage, structure, headings,
  continuations, sequence, hierarchy, cells, gaps, fallbacks.
- **critic** (`experimental/critique.py`): faults with pages and sentences —
  `unled`, `hollow`, `crowded`, `orphaned`, `monotone`, `shouted`, `flat`, `unended`
  — plus earned strengths.
- **new terms this ADR requires, each defined precisely so they cannot contradict:**
  - `widow` — a page or a column ends on one word;
  - `level-columns` — two adjacent columns end within two lines of each other, so the
    column block reads as a wall. (Staggered ends by 3–6 lines is the goal; the term is
    named for the defect, not the goal. The earlier name `even-columns` read as praise
    and is retired.)
  - `float-drift` — a picture whose top or bottom is not on a baseline;
  - `statless` — a page with no number where the material states one;
  - `banal` — a page whose only device is a heading.
- **goldens:** 4–6 frozen editions (dense, image-heavy, media, sparse, long read,
  one after a quiet week) with their stance, archetype sequence and critic score. A
  change that lowers a golden must say why in a commit or an ADR.

### 7. What must never be procedural

No invented caption, deck, statistic, quote or reason. No LLM choosing a layout. No
invented personalisation ("we thought you'd like this because…"). Every strange
thing on a page has a `{kind, code, params}` reason the reader can open.

**Read this with** [`docs/paper-stance-build.md`](../archive/paper-stance-build.md): the build
specification records the six passes, the stance file shape, the banker's catalogue
and costs, the traps, and the acceptance criteria for the first milestone.

## What we need to build

| # | thing | where | why |
|---|---|---|---|
| 1 | `stance` type + loader (tokens, archetypes, devices, crops, air budget) | `backend/app/composition/stance.py` | stances are data; five to start |
| 2 | ten-step type tokens + baseline grid | `backend/app/composition/typography.py` | the scale is the design |
| 3 | page archetypes with earn/refuse + furniture | `backend/app/composition/pages.py` | decides what a page is |
| 4 | the spacing banker | `backend/app/composition/banker.py` | ends pages cleanly |
| 5 | statistic, pull quote, margin note, figure as *devices* | `backend/app/composition/devices/` | the second glance |
| 6 | fit pass (measure → rebalance → re-measure) | `backend/app/composition/fit.py` | no clip, no air |
| 7 | critic terms + goldens | `scripts/composition_workbench/experimental/` | the loop |
| 8 | block model + leftover rule + `pinned-by-owner` | `backend/app/composition/blocks.py` | reader control |
| 9 | stance per edition, frozen; re-roll before print | `models/editions.py`, API | archive keeps its voice |

Steps 1–4 and 6 are the minimum for a paper that looks designed. 5 is what makes it
worth a second glance. 7 is what keeps it from regressing.

## Consequences

- The legacy solver can keep publishing while this is built behind a stance flag; a
  dual-run compares sequences, not pixels.
- The reader does not change: it draws measured pages. It gains pages worth drawing.
- The page contract's geometry stays authoritative until the new model is ported with
  its own ADR; this ADR does not touch `docs/page-contract.md`.
- An edition's stance is frozen, so a change to a stance file affects future
  editions only. That is the cost of keeping archives honest.
- The risk is a paper that looks designed and reads worse. The invariants above
  (measure, minimum sizes, no invented content, the critic) exist to make that
  visible in the loop rather than in a reader's complaint.
