> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# Build spec: procedural stances, pages and the spacing banker

> **Status:** build specification, January 2027. Companion to
> [ADR-0071](../adr/0071-a-composition-stance-proposal.md). This document is written
> for the agent who builds the engine, not for the reader. It records the design
> so the reasoning survives the hand-over: what we tried, what failed, why the
> grammar is the thing, and exactly what to write.

## The revelation, in one page

We spent weeks making a composer that was *correct*: every block printed once, every
page measured, every hold named, a ledger and a hash. It produced a paper nobody
wanted to read, and the reason was not a bug. Correctness was never the missing
property.

Five studies built by hand showed the missing property: **a page has to be a designed
decision, and the design lives in a grammar — not in a template and not in a
picture.** Broadside proves it most sharply: no photographs at all, and it still reads
as a paper, because type, scale, rules, statistics and one pull quote carry the page.

Three further discoveries, each of which cost a failed attempt:

1. **A packer cannot make a page.** Judged by fill, a packer succeeds on a page that
   is full of nothing. The page needs a job (`front`, `reading`, `department`,
   `close`) before the packing begins.
2. **A score cannot be argued with; a sentence can.** The judge returns pass/fail;
   the critic (`experimental/critique.py`) returns claims with page numbers and
   sentences. The critic is what turned design into a loop with a gradient.
3. **Air is the enemy, and air is also the material.** A page that ends at 60% with
   material left is a defect; a page that ends at 60% because the material is spent
   is a decision — and the fix is not filler, it is a **banker**: a pull quote, a
   statistic, a margin note, a subhead, or a wider measure. Which banker, and in what
   order, is the composer's craft decision.

## What "procedural" means here

Six passes. Every pass has a typed input, a typed output, a rule set, and a way to
refuse. Nothing is random; nothing is hand-placed; the whole run is deterministic
from (material, stance, settings).

```
material ──► 1 profile ──► 2 stance ──► 3 sequence ──► 4 compose ──► 5 fit ──► 6 proof
                                        (pages)        (+ banker)    (rows)    (judge+critic)
```

### 1. Profile the material

For each item: blocks, word count, pictures and their aspects, captions present or
not, deck present or not, the kind (article/video/album/podcast/image), the shape
(single subject vs digest vs directory), and a **quotable sentence** if one exists
(90–190 characters, complete, not the first sentence), and **figures** the item
states (a number with its clause). Output: `MaterialProfile`, no layout.

Refusal: an item with no text and no picture cannot enter a page; it goes to the
archive with `{kind: item, code: unmet, params: {why}}`.

### 2. Resolve the stance

Choose one stance from the profile:

| stance | chosen when |
|---|---|
| Broadside | text-heavy day, no strong pictures; or the reader asked for it |
| Ledger | the day is a digest/directory, or counts are the story |
| Signal | a thin day (≤ 5 items) or one dominant item — scarcity becomes style |
| Field Notes | several long reads with strong sentences |
| Spread | three or more strong pictures with usable aspects |

The stance is frozen onto the edition row (`editions.stance`), so an archived paper
keeps its voice. A reader may re-roll before printing; the choice is recorded with a
reason. Output: `Stance` (see the file shape below).

### 3. Plan the sequence

Assign every item a page role and order the pages. This is a **bounded beam search**,
not a greedy pass:

- state: items left, pages left, gesture budget left, roles used so far;
- a move: open the next page with role `R` and the first 1–3 items that fit it;
- score with the critic's terms plus the stance's preferences (see §6);
- keep the best `k` states (k = 8), max depth = pages available;
- forbid: two gestures adjacent, the same role twice in a row unless one story
  continues, a `turn` before page 2 or after the second-to-last page.

Output: `Sequence` — a list of `{degree, role, items, gesture?}`. It is a plan, not a
layout; no rows yet.

### 4. Compose each page (with the banker)

For one page: take the role's required furniture, place the first unit of each item,
then **run the banker** to decide how the page ends.

The banker is the heart of the "always looks good" claim. It is a small solver:

```
bankers = [pull_quote, statistic, margin_note, subhead, wider_measure, shorter_page, air_with_reason]
for each candidate in bankers, in editorial order:
    rows_after = estimate_rows(page_with(candidate))
    if rows_after lands in [capacity - 2, capacity]:     → accept
score remaining candidates by (fit, editorial value)
```

Rules:

- **A pull quote** costs its own rows and absorbs the sentence's rows from the body;
  it is the only banker that both adds and removes text. Choose the quote whose
  removal makes the columns end level (within 2 lines) *and* which is the strongest
  sentence in the story.
- **A statistic** adds 3–4 rows and is legal only when the item states the number.
- **A margin note** adds 4–6 rows and is legal when the stance has a margin.
- **A subhead** adds 2 rows and is legal when the item has a heading block nearby.
- **A wider measure** changes the measure (e.g. 3 → 2 columns) and removes rows: this
  is how a page *shortens its shape* instead of printing air.
- **A shorter page** is legal only at the end of a section or the edition, and it
  records `short-for-material` with the rows it left free.
- **Air** is legal only with a reason. Never silently.

The banker is deterministic and its decision is recorded:

```json
{"kind": "page", "code": "banked", "params": {
  "page": 1, "chosen": "pull_quote", "rows_free_before": 14, "rows_free_after": 1,
  "rejected": [{"banker": "statistic", "why": "no figure in the item"}]}}
```

### 5. Fit

Measure the drawn page (the renderer, not the model), compare to the reservation, and:

- if any element crosses its cell → rebalance the page (move the last block to the
  next page, or drop a banker), never clip;
- if the foot is short by more than 2 rows and material remains → rerun the banker;
- if the measure changed, recompute line counts before re-drawing.

The fit pass is the only place allowed to change a composed page, and it may only
change it in ways the banker allows.

### 6. Proof

Run `judge` and `critic` on the finished edition. Ship only when:

- coverage: every source block printed once, in order (`judge`);
- structure/headings/continuations/hierarchy/cells/gaps (`judge`);
- critic: no `shouted`, `monotone`, `flat`, `unended`, `crowded`, `unled`, `orphaned`,
  `hollow`, `widow`, `level-columns` (adjacent columns ending within two lines), `float-drift`.
  A short page whose material is spent is legal (ADR-0060) and is not `hollow`; the fault
  is unexplained air **while material remains**;
- every banker decision is recorded; every `short-for-material` names its rows;
- the type scale and the measure are inside their bounds (see §7).

## The stance file (data)

`stances/broadside.toml` — the whole design is here, not in code:

```toml
name = "broadside"
label = "Broadside"
thesis = "type is the picture"
ink = "#12100d"
paper = "#f7f2e5"
accent = "#8c2a1c"

[type]
# sizes only: leading is derived by `typography.py`, snapped to the 2.5px grid
caption_px = 10.5     # the floor: nothing a reader reads is smaller
brief_px = 13.5
body_px = 15.0
deck_px = 18.0
second_px = 24.0
section_px = 30.0
title_px = 46.0
feature_px = 58.0     # every direction sheet sets the statistic at 58 (directions-scale.html:30)
display_px = 104.0
turn_px = 112.0
title_italic = false  # a face, not a size: Field Notes sets its head italic (sheet 4:86)

[measure]
justify_floor_in = 2.4
columns_body = [2, 3, 4]
characters = [52, 62]
justify = true        # a voice may refuse justification at every width (Field Notes, sheet 4:87)

[pages]
allowed = ["front", "reading", "briefs", "close"]
# no "feature" and no "department" with pictures: this stance has no photographs
refuses = ["plate", "photo_essay", "cover_rack"]

[devices]
band = true            # the reversed band that carries one sentence
placard_index = true
pull_quote = true
statistic = true
margin_note = false
picture = false

[air]
gestures_up_to_6_pages = 2
gestures_up_to_16 = 3
```

The engine reads stances as data; adding a stance is a file, not a code path.

## What to build, in order

| # | module | responsibility | acceptance test |
|---|---|---|---|
| 1 | `typography.py` | ten-step scale, baseline grid, measure bounds | a page's every size is in the scale; nothing under 10.5px for reader text |
| 2 | `stances.py` | load/validate a stance file; freeze onto the edition | an archived edition re-renders with its frozen stance |
| 3 | `profile.py` | material profile incl. quotable sentence and figures | a figure only appears when the item states it |
| 4 | `sequence.py` | bounded beam search over roles and items | deterministic for the same input; respects the gesture budget |
| 5 | `banker.py` | the fill-to-foot solver above | every non-final page ends within 2 rows of capacity, or records why |
| 6 | `pages.py` | archetypes, required furniture, refusals | a page that cannot fill its role is refused with a reason |
| 7 | `fit.py` | measure → rebalance → re-measure | no clipping in the browser proof; no clip regression |
| 8 | `proof.py` | judge + critic wiring, goldens | a golden edition that loses points fails the build |
| 9 | `blocks.py` | reader blocks, leftovers, `pinned-by-owner` | a block conflict refuses the later block and names both |

Modules 1, 5 and 6 are the ones that decide whether the paper looks designed. Build
them first, and build the banker with tests that use real composed pages, not
fixtures.

## The banker's catalogue, with costs

| banker | rows | legal when | editorial value |
|---|---|---|---|
| pull quote | +5..+9 (adds) − rows absorbed | a quotable sentence exists; not used on this page yet | highest |
| statistic | +3..+4 | the item states a figure | high |
| margin note | +4..+6 | the stance has a margin | high |
| subhead | +2 | a heading exists within the next 8 blocks | medium |
| wider measure | −rows | the page has ≥ 6 rows free and ≥ 2 columns | medium |
| shorter page | −rows | last page of a section/edition | low, must be recorded |
| air | 0 | never without a reason | refused otherwise |

Selection: exact fit first, then editorial value, then the smallest change. A page
may take **one** artistic banker (pull quote or statistic) and any number of
structural ones (subhead, measure).

## Do not copy from the workbench without reading `docs/archive/workbench-reuse.md`

Two examples of code that passes a check and worsens the paper: `cleaning.py` removes
every repeated image identity by default (repetition is not proof of decoration), and
`plan_fit.py` can densify a block to 80%, which trades legibility for a geometric pass.
Reuse the tests and the discipline; question the weights and the defaults.

## The traps (each one was a real failure)

1. **The template trap.** A page type with fixed slots looks designed for one story
   and wrong for the next. Roles + banker instead.
2. **The filler trap.** Filling a gap with whatever is available is how a paper gets
   air-that-isn't-air. A banker must be *earned* by the material.
3. **The pretty-picture trap.** A full-bleed photograph with one sentence is a
   poster. If a picture takes more than half the sheet, the page must carry reading.
4. **The score trap.** Optimising fill produces cramped pages. The critic's terms
   (banded fill, no two equal column ends, staggered) exist because fill alone lies.
5. **The decoration trap.** Anything that cannot justify itself in a
   `{kind, code, params}` reason does not print.
6. **The monolith trap.** The previous engine grew to ~700 lines per module. Split by
   responsibility: profile, stance, sequence, banker, pages, fit, proof.

## Beats, recorded but never required

The six beats from [`paper-north-star.md`](paper-north-star.md) — invitation,
orientation, immersion, surprise, rest, return — are **review lenses**. The sequence may
*record* a beat for a page when one is clear:

```json
{"kind": "page", "code": "beat", "params": {"page": 1, "beat": "invitation"}, "confidence": "clear"}
```

Recording is optional and the label is never a gate. A page without a beat label is not
refused, and an edition without all six is not a failure: a one-page paper can invite,
orient and conclude on one sheet, and four continuation pages of one long read are a
measure kept, not a missing surprise. The beats exist so a reviewer can ask *what this
page does for the reader*, not so a composer can tick them off.

## Acceptance for the first milestone

One command produces a full edition from real material in the Broadside stance:

```
uv run python -m app.composition.build --profile <id> --stance broadside --out /tmp/edition
```

and it must satisfy:

- ≥ 6 pages, every page within 2 rows of its capacity or recording why;
- every source block printed once, in order;
- one pull quote and one statistic per page at most, both quoted verbatim;
- the browser proof: no clipping, no page over the foot, every picture on a baseline;
- the critic returns no faults, or only faults the build log explains;
- a golden edition's score does not fall.

When that command exists, the paper looks designed on a Tuesday when nobody is
watching — which is the whole point of building it.
