> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# What to grade, now

A scope note for the owner and any reviewer, so a review judges what this milestone
actually claims. Written 2026-11-10, at S2 accepted / S3–S4 ahead.

## Where the product is

| | state |
|---|---|
| input | **three real snapshots** (`long-read`, `image-heavy`, `sparse`) + one synthetic fixture, frozen |
| output | **one composed lead story per snapshot**, paginated for A4 and reflowed for a 390px phone |
| surface | `scripts/slice/surface` — an **intermediate** renderer, not the product reader |
| edition | **not composed**: other selected stories are held on a "rest of the paper" page |
| engines | the legacy composer still runs the product; this runs beside it (ADR-0072, choice C) |

So the honest description is: **one story, faithfully printed, twice**. Not an edition, and not the
reader anyone will use.

## Grade these four, because they are the claims we make

1. **Source fidelity** — nothing invented, nothing lost, nothing printed twice, and a paragraph may
   continue across a page but never be interrupted by another block. This is the strongest claim and
   the one most worth attacking.
2. **Reading order and identity** — does each page name the story its own words belong to; does a
   transition read as a sequence (old story ends under its name, new section starts under its own);
   does a cue name a page that actually continues the same story.
3. **Page economy and fit** — no page taller than its box, no page that stops at 44% while material
   remains, no heading stranded at a foot, no paragraph split for one line.
4. **Legibility** — 18px/1.5 with a 72-character measure at A4; 17px/1.5, 43 characters on the phone.
   Readable at the stated size, no text clipped, no measure so wide the eye loses the line.

A defect in any of these four is **blocking**, and it should be reported as one.

## Form an opinion, but do not grade yet

- **The opening's composition** — inviting or not. It is one page from one story, and the
  photograph/text trade on the phone changed twice this week.
- **The section opener and continuation cues as designed objects** — they are correct; whether they
  are beautiful is a later question.
- **Whitespace and rhythm** — a page that prints 6 of 8 lines is a budget fact we have not settled.

## Do not grade yet, because the material does not exist

- **Curation and edition-level variety** — no multi-story edition has been composed. There is nothing
  to judge about what leads against what follows, because nothing follows.
- **Art direction and aesthetics** — the surface is intermediate: placeholder paper name, placeholder
  labels, one type family, no designed grid vocabulary. Judging taste here grades the scaffolding.
- **Directory-day handling** — the hard case named in the frozen inputs is not in the snapshot set.
- **The production reader** — its chrome, its navigation, its paywall treatment. Nothing here has
  touched it.
- **Performance, accessibility, resilience** — out of scope for this slice.

## How to grade a page, in three questions

1. **Does it lie?** (fidelity, identity, cues) — if yes, blocking.
2. **Does it fit, and does it use the page?** (box, fill, orphans) — if no, blocking.
3. **Would a reader mind?** — an opinion, recorded, not blocking yet.

Terms to use, so a verdict is data: `blocking` (one of the four above), `decision needed` (a trade
only the owner can make), `accepted for this milestone`, `beyond scope`.

## What is already known — do not re-report

- phone front: photograph and a whole lead paragraph do not both fit; text first, picture after the
  paragraph (decided, in progress);
- A4 p6 prints no out-cue although the second story continues on p7 (decided, in progress);
- `I.` prints as its own line, probably a section marker (classification in progress);
- the front reserve is long on all eight records (safe direction, a budget question);
- the fragment rule as written does not catch `I.` (decided, in progress);
- the ledger's old exemption that let a picture print between a paragraph's halves (being removed).

## What counts as evidence

Bound artifacts only: the manifest with `current` records, the captured pages, the named tests. A
manager's summary, an agent's report, and a green test suite are **claims about** evidence, not
evidence — four reviews in a row found a defect behind a green run.
