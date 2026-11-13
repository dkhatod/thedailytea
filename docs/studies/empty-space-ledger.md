# The empty-space ledger: what each page got, what it drew, and why it stopped

A page with a large blank region is not a failure by itself. `docs/paper-north-star.md`
beat 5 says so: *"air the page does not explain. A short page whose material is spent is
legal (ADR-0060) and is not a failure of rest."* The blank is a finding only once it is
classified, and there are three honest answers:

| class | the claim | the test |
|---|---|---|
| **geometry defect** | the accounting disagrees with the drawing about how much room the page has, or the drawing overruns what it was given | the two numbers differ by more than 10% |
| **placement opportunity** | eligible material existed, the room existed, and the composer did not take it | the room measured in the browser is at least the measured price of the next material |
| **justified ending** | the material is spent, or a named rule in force says the page ends here | the rule is named and the spent material is shown |

A page that cannot be measured is reported as **unclassified**. No class is guessed from
the plan alone.

## What this measures, and against what

| | |
|---|---|
| route | `http://127.0.0.1:5199/workbench/plan?snapshot=<snapshot>&shape=a4&chrome=0` |
| viewport | 1440 × 1200, deviceScaleFactor 1 |
| measured | 2026-11-11T20:38:16Z, 14 pages of `mixed-day` and 16 pages of `long-read` |
| `mixed-day` plan | `dc466bcf72cdcce…` — **byte-identical to the reader-review baseline** (`facts.json`) |
| `mixed-day` material | `149912e4baf529e1…` — identical to the baseline |
| `long-read` plan | `b5b062cecb1c6bda…` |
| HEAD when measured | `b649f3fa` |
| reader drawn | `frontend/src/lib/layout/fromPlan.ts` `0225fb77…`, `page.ts` `94e03422…`, `frontend/src/lib/reader/PlacedSheet.svelte` `8bc0e3b5…` |
| ledger | `docs/studies/empty-space-ledger.json`, sha256 `de60bb13f5a4fa7c…` |

**The tree moved during this work, and that is part of the record.** HEAD went
`691dacf7` (the baseline, and where this session started) → `a0376730` → `d77b9979` →
`38ee91a0` → `b649f3fa` while the placement contract in `frontend/src/lib/**` was being
repaired by another owner. The numbers below describe the *drawn* page at the three reader
hashes above. The **plan** was never touched, so every plan-side number here is directly
comparable to the reviewer's note.

What the drift changed, on the page the review called out:

| `mixed-day` A4, `item-01:4` | allocated | needed | `scrollHeight` |
|---|---|---|---|
| baseline (`691dacf7`, `facts.json`) | 67.5 px | 144 px | 144 |
| this measurement | 112.5 px | 78.5 px | 113 |

The overrun the review's P0 described is gone from that placement. The blank region is not:
the plan's own free room on A4 is **419.5 px** in the baseline and **419.5 px** here,
because the plan file is the same file. **The repair fixed the collision and left the empty
space.**

The drift also moved the overrun elsewhere rather than removing it. Measured at three
revisions of the same session, the pages whose placement needs more than it was given were
`mixed-day` A6 (67.5 given, 78.5 needed) and `long-read` A9; at this revision they are six
pages: `mixed-day` A2 and `long-read` A2, A4, A7, A13 and A14. A live repair is exactly the
wrong time to quote a single page as fixed.

## How a page is read

`scripts/slice/page-ledger.mjs` reads the drawn reader through CDP twice: once as the
reader left it, and once with `content-visibility` lifted. The reader mounts every sheet
with `content-visibility: auto` and wakes only the sheets near the reading position, which
is also what `@media print` overrides. A skipped sheet keeps its printed box but its
descendants are not laid out, so it cannot be measured.

Two units appear below and they are not interchangeable:

- **layout px** — CSS px before the sheet's camera scale. `clientHeight`, `scrollHeight`
  and the plan's `geometry` are all in this unit, so an allocation and a need are compared
  in it. Every number below is layout px.
- **rendered px** — what `getBoundingClientRect()` returns. The camera drew `mixed-day` at
  0.818 and `long-read` at 0.709 in one run and 0.818 in the next, so screen pixels are not
  comparable even between two runs of the same snapshot.

**The need is the ink, not `scrollHeight`.** A grid item that the grid stretches reports
`scrollHeight == clientHeight` whether it is full or empty, so the box alone cannot tell a
short page from a long one: on the 24 pages here where every placement fits, the two are
equal to the pixel. They differ by more than 2 px on seven placements in 30: the six that
overrun, and 3 px on `long-read` A16.
`scrollHeight` therefore proves an overrun when it fires, and proves nothing when it does
not. The need recorded below is the union of the placement's text-run and picture
rectangles, measured in the browser; it agrees with `scrollHeight` on every overrun.

## The representative pages

`mixed-day` A1, A4 and A6 are the pages the review named. The `long-read` continuation is
A6: the analogue of `mixed-day` A4 — a continuation that also carries the next story's
opening, ending `break.source-exhausted`. A11 and A12 are added because they are the two
kinds of justified ending the edition actually contains.

| page | usable body area | ink / occupied | region heights (alloc / need) | furniture reserved → drawn | final source block | next material | break | class |
|---|---|---|---|---|---|---|---|---|
| `mixed-day` A1 front | 577.6 px, 51.5% of the sheet; drawn body box 881.4 px | ink ends 776.2 px in; **105.2 px blank**, 11.9% of the box | `item-00:0` 562.5 / 475.4 — 87.1 px, 15% of the allocation, never drawn | front 303.4 → 180 — 123.4 px longer than drawn | `item-00` block 2 of 20, split (`lines_here` 5, `lines_next` 2) | `item-00` block 2, on A2 — **eligible**, printed | `break.paragraph-continued` `{block 2, lines_here 5, lines_next 2}` | **geometry defect — accounting overstates** |
| `mixed-day` A4 reading, showcase | 750.7 px, 66.9%; drawn body box 881.4 px | ink ends 497.3 px in; **384.1 px blank**, 43.6% | `item-01:4` 112.5 / 78.5; `item-02:5` 247.5 / 219 | reading 130.3 → 18 (one section label) | `item-02` block 1 of 3 | `item-02` block 2, on A5 — **eligible**, drew in 78.5 px | `break.source-exhausted` `{blocks 2}`; composer code `page.paced-short` | **placement opportunity** |
| `mixed-day` A6 reading, showcase | 750.7 px, 66.9%; drawn body box 881.4 px | ink ends 452.3 px in; **429.1 px blank**, 48.7% | `item-03:8` 90 / 78.5; `item-04:9` 225 / 196.5 | reading 130.3 → 18 | `item-04` block 0 of 2 | `item-04` block 1 (a picture), on A7 — **eligible**, drew in 123 px; the picture floor is 210.4 px | `break.source-exhausted` `{blocks 2}`; `page.paced-short` | **placement opportunity** |
| `long-read` A6 reading, showcase | 750.7 px, 66.9%; drawn body box 881.4 px | ink ends 645.8 px in; **235.6 px blank**, 26.7% | `item-00:5` 337.5 / 194.5 (blocks 40–43 and 46–50, two declared ranges); `item-09:6` 180 / 142.5 | reading 130.3 → 18 | `item-09` block 1 of 16 | `item-09` block 6, on A7 — **eligible**; the composer prices an opening here at 146.7 px | `break.source-exhausted` `{blocks 7}`; `page.paced-short` | **placement opportunity** |
| `mixed-day` A11 reading, deeper | 750.7 px, 66.9% | ink ends 879.2 px in; **2.2 px blank**, 0.2% | `item-08:16` 787.5 / 758.5 | reading 130.3 → 0 | `item-08` block 11 of 16 | `item-08` block 12, on A12 — printed after; an opening costs 101.7 px | `break.capacity` `{next 12, needed_px 101.7, room_px 4.1}` | **justified ending — the capacity rule**: the page had 4.1 px, the opening was priced at 101.7 px |
| `mixed-day` A12 reading, showcase | 750.7 px, 66.9% | ink ends 319.3 px in; **562.1 px blank**, 63.8% | `item-08:17` 225 / 198.5 | reading 130.3 → 0 | `item-08` block 15 of 16 — **the item is spent**, and 54 of 54 source blocks are printed | none: nothing follows | `break.source-exhausted` `{blocks 4}` | **justified ending — ADR-0060**: the material is spent. The rule permits the air |

### The classification, with its reason

**`mixed-day` A1 — geometry defect, `accounting-overstates`.** The plan spends 565 px of a
577.6 px body and records **12.6 px left** (2%). The drawing leaves **105.2 px** (11.9% of
the body box). The placement itself is the wrong number: `item-00:0` was given **562.5 px**
and its ink needs **475.4 px** — 87.1 px, 15% of the allocation, is never drawn; and the
front's own reserve is 123.4 px longer than the furniture the reader draws. A page whose
accounting says "full" and whose drawing says "105 px spare" is a geometry defect on the
reviewer's own definition (a), before anything is said about what could have filled it. The
same page is *also* a placement opportunity, and the record says so: `item-00` continues on
A2. A page can be both; the class names the one that breaks the drawing.

**`mixed-day` A4 — placement opportunity.** The composer's own arithmetic: 331.2 px used of
750.7 px, **419.5 px free**. The drawing agrees to within the reserve: 384.1 px of the body
box is unused. The page's own item `item-01` *is* spent at block 1, and
`break.source-exhausted` is true of it — but the page already carries a second placement,
`item-02`'s opening, and that story has a third block. `item-02` block 2 printed on A5 and
drew in **78.5 px**. There was room for it almost five times over. No rule forbids it:
ADR-0087 rule 5 asks a showcase page to *say why* it carries no second placement, and this
page carries one, so nothing was declared. The `page.paced-short` label is not a rule; it is
`placement.py:_step_code` returning step 4 for every page whose break is `source-exhausted`,
whatever follows.

**`mixed-day` A6 — placement opportunity.** Same shape, more room: 429.1 px blank against
`item-04`'s second block at 123 px. `item-04` block 1 is the story's picture, so the honest
price is the picture floor (`picture_floor_px` 210.4) rather than the 123 px it drew at on
A7 — still less than half the room.

**`long-read` A6 — placement opportunity.** A continuation that hands over to a second story
and then stops: the page has **235.6 px** left and the composer prices the next opening at
**146.7 px** (the price the plan itself records on the pages that broke on capacity). The
two blocks the continuation does not print (44, 45) are *not* a defect: the region declares
two ranges, 40–43 and 46–50.

**`mixed-day` A11 — justified ending by the capacity rule.** The drawing ends 2.2 px above
the body box's bottom, and the plan's break carries the arithmetic: `room_px 4.1`,
`needed_px 101.7`. There was no room. The rule is named, and the material that could not fit
is named with it.

**`mixed-day` A12 — justified ending by ADR-0060.** Every one of the 54 source blocks is
printed, `item-08` ends at its last block, and nothing follows. The rule is *"a short page
whose material is spent is legal"*. 562.1 px of air is legal here, and this study does not
ask for it to be filled.

## Summary of causes

| snapshot | pages | geometry defect | placement opportunity | justified ending |
|---|---|---|---|---|
| `mixed-day` | 14 | 3 | 7 | 4 |
| `long-read` | 16 | 6 | 2 | 8 |
| **both** | **30** | **9** | **9** | **12** |

The 9 geometry defects split three ways, and each row carries the two numbers that do not
agree:

| page | sub-class | the number that is wrong |
|---|---|---|
| `mixed-day` A1 | accounting overstates | allocated **562.5** vs needed **475.4** (87.1 px, 15%); plan claims 12.6 px left, drawing leaves 105.2 px |
| `mixed-day` A2 | body overruns | `item-00:1` given **675 px**, needs **859.9 px** — 184.9 px, 27% over; the ink ends at 980.7 px of an 881.4 px body box |
| `mixed-day` A3 | accounting overstates | plan claims **−118.7 px** left; drawing leaves **114.1 px**; placements 405 / 366 and 247.5 / 196.5 |
| `long-read` A2 | body overruns | given **720 px**, needs **985.5 px** — 265.5 px, 37% over; ink ends at 1106.3 px of 881.4 |
| `long-read` A4 | body overruns | given **720 px**, needs **856.8 px**; ink ends at 977.6 px of 881.4 |
| `long-read` A7 | body overruns | given **495 px**, needs **863 px** — 368 px, 74% over; ink ends at 983.8 px of 881.4 |
| `long-read` A9 | accounting exceeds the body | the plan accounts **1490.4 px** into a 880.96 px content box and still records `fits: true`; drawing leaves 171.1 px |
| `long-read` A13 | body overruns | given **720 px**, needs **852.5 px**; ink ends at 973.3 px of 881.4 |
| `long-read` A14 | placement overruns | given **157.5 px**, needs **485.8 px** — 328.3 px, **208% over**, the worst ratio in either edition |

Three numbers explain the blank space in both editions.

1. **The reserve is 112.3 px longer than the furniture on every reading page that draws
   one, and 130.3 px longer where it draws none.** The plan reserves `furniture_reading`
   **130.3 px**; the reader draws **18 px** — one section label — or nothing. The rest of the
   furniture the reserve pays for — the story's own kicker, head, deck, byline and jump, the
   elements `scripts/slice/probe-dom.mjs` counts as `chrome_px` — the reader draws *inside*
   the placement, where `fromPlan.ts`'s `headRows` charges for the title a second time.
   Across `mixed-day`'s 11 reading pages that is **1,325 px** — 1.5 A4 body boxes — withheld
   from the paginator and never printed; across `long-read`'s 13 it is **1,676 px**. A fix
   that fills only the plan's `free_px` still leaves a fifth of every reading page
   unaccounted for. The furniture audit already names the symptom
   (`page.furniture-reserve-long`) and calls it the design cost of one authored number
   covering the tallest front; the measurement says it costs more than a page per edition.
2. **Nine pages had eligible material and room for it.** The room was 235.6–682.1 px; the
   price of the next material was 78.5–196.5 px, or 101.7 / 146.7 px for an opening. In
   **six of the nine the next material belongs to a story the page already carries**, so no
   new model is needed to take it: the composer opened a story on the page and left its
   remaining block on the next one. The other three are a new story's opening.
3. **The plan's `used_px` cannot be used to judge fullness.** It exceeds the content box on
   **2 `mixed-day` and 10 `long-read` pages**, by up to 198% of the body room, while `fits`
   reads `true` on every one. This study therefore classifies from the drawn slack and
   reports `used_px` only as the composer's claim. Until `used_px`, `fits` and `overflow_px`
   agree with each other, `page.short-for-material`'s `free_px` is not evidence.

`long-read` carries a material fact that no page class expresses, and it is the one place
where the composer is ahead of the reviewer's worry. **102 of its 144 source blocks print,
and all 42 that do not are accounted for by name**: 14 are held (`item-26`,
`held.needs-block`, *"the story does not fit whole in the pages the edition has left"*) and
28 are excluded, each with a structured code and a written reason — the publisher's promo
run, the platform's closing prompt, a repeated picture, a paid placement and its repeat, and
three divider images. Printed + held + excluded is 144. Nothing is silently dropped, so
`long-read` has **no unexplained material**: its holes are pagination, not lost text.
`mixed-day` prints all 54 of its blocks. Any future claim of "missing material" in either
edition is now a claim against these lists, not against the absence of the words.

## What this does not prove

- **The numbers move.** The reader was being repaired while this ran. Two runs reproduced all
  30 pages exactly at these source hashes, but earlier revisions of the same
  session gave different numbers: `mixed-day` A4's second placement measured 247.5 px
  allocated in one run and 225 px in another, `long-read` A9's need measured 589.5 px and
  then 959.4 px. Re-run before quoting; the JSON records the reader hashes that produced
  these.
- The camera drew `mixed-day` at 0.818 and `long-read` at 0.709 in one run and 0.818 in the
  next. Layout px are comparable; screen px are not.
- A class is a statement about *this* drawing, not about the visual quality of the page.
  That is the owner's call (`docs/paper-north-star.md`, "Creative acceptance, separate from
  correctness").
- `phone` was not measured. Nothing here says anything about the 390 px furniture.
- The `page.*` codes are not in the plan. The plan states `break.*`; `page.*` is derived by
  `backend/app/composition/intent/placement.py:_step_code`, and the ledger records the
  derivation it would produce (`page.paced-short` for a `source-exhausted` break) so the
  label can be argued with.

## Reproduce

```
# dev server on 5199, headless Chrome on 9341
node scripts/slice/page-ledger.mjs --target mixed-day:a4 --target long-read:a4
# one snapshot, and just the pages that were quoted
node scripts/slice/page-ledger.mjs --target mixed-day:a4 --pages A1,A4,A6,A11,A12
```

The browser plumbing is `scripts/slice/cdp.mjs` — open Chrome, disable the cache, set the
viewport, navigate, settle, wake the pictures, evaluate one expression, close — so a probe in
this directory is only the expression it asks.

The script writes `docs/studies/empty-space-ledger.json`: every page of every named snapshot
and shape, with the plan's account, the drawn geometry, the source inventory, the held and
unprinted blocks, and the class with the numbers that decided it. It composes nothing and
changes no renderer.
