# Pictures and the masthead in the real reader
**Status:** evidence for step 4 of the 2026-11-11 reader review
(`harness-local/agent-workflow/handoffs/2026-11-11-reader-curation-diagnosis.md`).
Read-only: nothing was composed, fetched into the store, or written. Every number below was read
out of the live reader's own DOM, not out of the plan. Probe: `scripts/slice/probe-images.mjs`.

**§7 was added after the five fixes landed (TASK-DK0345).** Sections 1–6 are the measurement of
the defects and are unchanged; §7 is the same probe, same route, same viewport, run again on the
fixed tree, with before → after for each finding.

## Provenance
```yaml
code: 691dacf74ab82d5abfecf6ac5a63ea8fec5e1135
dirty_at_measurement:
  - frontend/src/lib/reader/PlacedSheet.svelte      # another agent editing; re-measured after
  - frontend/src/lib/layout/fromPlan.ts
  - frontend/scripts/reader-gap-*.mjs
  - backend/app/services/compose_intent.py, scripts/composition_workbench/*   # not read by the reader
route: http://127.0.0.1:5199/workbench/plan?snapshot=<snapshot>&shape=a4&chrome=0
viewport: 1440x1200, deviceScaleFactor 1, cache disabled (headless Chrome 152, CDP 9341)
camera: Fit pressed before measuring; sheet drawn 649.1x918.0 CSS px
plan_px: 793.7 x 1122.52, so 1 plan px = 0.818 CSS px (facts.json's 649x918 sheet / 0.818 confirmed)
line: 22.5 plan px; body 15 px; measure 657.64; front column 465.0 (one column)
picture_floor: 210.44 plan px  (geometry.picture_floor_px = max(200, 0.32 x 657.64))
plans: long-read b5b062cecb1c, image-heavy 6a8a178ec0aa, mixed-day dc466bcf72cd (= facts.json)  [sha256, first 12]
served_modules: PlacedSheet fdbe24c409f7, Masthead e827b1a0a411, Blocks 04bbc150f09e,
  Media 0c7c146ee2ed, page.ts 69cd963285e5, fromPlan.ts a4a428340efa  [sha256 of the served text, first 12]
```

## Which snapshot is which
| snapshot | pictures in plan | what the reader draws |
|---|---|---|
| `long-read` | 11 image blocks, `https://substackcdn.com/…` and `https://storage.ghost.io/…` | **9 `<img>`, 9 loaded**, 0 placeholders |
| `image-heavy` | 12 image blocks, same two real CDNs | **10 `<img>`, 10 loaded**, 0 placeholders |
| `mixed-day` | 4 image blocks, all `data:image/svg+xml;utf8,<svg …>` invented banners | **0 `<img>`, 4 placeholders** reading `PICTURE UNAVAILABLE` |

The fixture is not evidence of a media failure, and a media failure is not evidence about the
fixture. `mixed-day`'s four pictures cannot render at all: `safeHref`
(`frontend/src/lib/layout/format.ts:63`) returns a URL only for `http:`/`https:`, so `Media.svelte`
takes the `{:else}` branch and draws its hatched `[role=img]` with the label
`{image.alt || 'Picture unavailable'}`. The plan states no `alt`, so all four print
`PICTURE UNAVAILABLE` — **all four, not one**, and by construction, on every load.

## Method, and the one trap that fakes a failure
Every sheet is in the DOM on one desk; a sheet the camera is not over has lazy (`loading="lazy"`,
`Media.svelte:40`) pictures that report `naturalWidth 0`, `complete false`, box `0x0`. Read at that
moment, a good photograph looks broken. A sheet is a fair subject only after its pictures are eager.
Verified both ways on `long-read` A7: off camera the `<img>` is `0x0 / not complete`; after moving
the camera to A7, the same element is `1456x1930, complete` and draws `105.6x132` plan px. The probe
therefore sets `loading="eager"` on every `<img>`, awaits every load/error, and only then measures.

## The trace
`declared` is the plan's own box for the block (`height_px x width_px`); `drawn` is the box the
reader paints; `painted` is the picture's ink inside that box under `object-fit: contain`. All in
plan px.

| snapshot · page · block | input | selected | declared | rendered element | drawn box | painted |
|---|---|---|---|---|---|---|
| long-read A4 · p4 · block 31 | `substackcdn…/k9Mv!…png` | body picture, region `continuation`, item-00; page states **no** `picture_boxes` | 328.8 x 286.8 | `<img>` **loaded**, natural 1456x1270 | **105.6 x 132.0** (86.4x107.9 CSS), `aspect-[4/5]`, float 33.333% of the 316.8 px column | 105.6 x 92.1 — 32% of the declared height |
| image-heavy A4 · p4 · blocks 18, 23 | `substackcdn…/jH7m!…` (1456x144 divider), `…/5eBT!…` (1456x1294) | body pictures, region `continuation`; no `picture_boxes` | 657.6 x 65.0 and 545.2 x 484.5 | 2 `<img>`, **both loaded** | both **105.6 x 132.0** | 105.6 x 10.4 and 105.6 x 93.9 — 16% and 19% of declared |
| long-read A9 · p9 · block 1 | `storage.ghost.io/…` | first picture of a part-1 story on a 2-column page, so `plateAndCuts` lifts it as the **plate**; no `picture_boxes` | 657.6 x 438.3 | `<img>` **loaded**, natural 2000x1333 | **657.5 x 369.8** (537.8x302.5 CSS), `aspect-video` (16:9), `contain` | 554.8 x 369.8 — 84% of declared height, 84% of the box width (51 px of white, each side) |
| image-heavy A9 · p9 · block 4 | `substackcdn…/S0un!…` | same: the **plate** of a part-1 story | **358.7 x 484.5** (a portrait) | `<img>` **loaded**, natural 1456x1967 | **657.5 x 369.8**, 16:9 landscape | 273.7 x 369.8 — a portrait drawn in a landscape box; **58% of the box is empty** |
| mixed-day A1 · p1 · block 0 | `data:image/svg+xml;utf8,<svg …>wide banner: the harbour wall…` | `plate: true` in the plan; the reader draws **no plate** (front grid has 1 column, `plateAndCuts` requires ≥ 2) and falls back to the body picture | **350.8 x 350.8** (the SVG is 1600x420) | **placeholder** `[role=img]`, label `Picture unavailable`, aria `""` | **154.9 x 193.6** (126.7x158.4 CSS), `aspect-[4/5]`, float 33.333% of 465 | none — a hatched box |

One rule explains most of the column: **only a part-1 story on a page of two or more columns gets a
plate**; every other picture is a "cut" — `float: left; width: 33.333%` plus `aspect-[4/5]`
(`Blocks.svelte` `.cut` and the `Media` ratio at `Blocks.svelte:99`). `fromPlan` sets no `contract`,
so `plateAspectFor(edition)` is `null` and every picture takes that pre-contract path: drawn boxes
are 33.3% of a column wide whatever the plan charged. The plan's `height_px`/`width_px` are not read
by the reader at all.

## 1. Does a real photograph render? Yes, on both real snapshots
`long-read` A4 draws a photograph: natural 1456x1270, `complete`, 105.6 x 132.0 plan px
(86.4 x 107.9 CSS px at Fit), visible in the right column of the A3–A4 spread. `image-heavy` A4 draws
two: natural 1456x144 and 1456x1294, both `complete`, both 105.6x132.0. The plate case is bigger and
legible: `long-read` A9 draws the OpenAI sign at 657.5x369.8 with 554.8x369.8 of ink; `image-heavy`
A9 draws a portrait at 273.7x369.8.

The fault the numbers show is scale, not delivery: a picture the plan charges at 286.8, 438.3 or
484.5 px tall prints at 132.0 px (body cut) — **63% of the 210.44 px picture floor** the composer
refuses to go below (`backend/app/composition/intent/picture_sizes.py`).

## 2. The no-image case draws nothing
`long-read` A1: `figures: []`, `[role=img]: 0`, no `<img>`. Where the picture would be, the reader
meets the nameplate, the motto, the dateline bar, the `INSIDE` line, then
`BLACKBIRD SPYPLANE` / `On having zero motion` / `Our interviews with Adam Sandler…` straight into
the body — attribution top 304.8, headline 323.8–417.4, first body line 417.4. Ten of `mixed-day`'s
fourteen sheets have neither `<img>` nor `[role=img]` nor any `<figure>`. No placeholder is invented
for an item that has no art; the page simply carries none.

## 3. The front plate's box: nothing declares it, so CSS does
The plan states **no** `picture_boxes` for the front — and none for any page that is not a shared
page: `picture_boxes` appear only on `placements`, and `long-read` p6 and `image-heavy` p6 are the
only pages that carry one (`image-heavy` p6: `[[6, 484.5, 587.9]]`). The front page has no
`placements` key at all.

So the reader draws from three fallbacks, in this order:
1. `plateAspectFor(edition)` → `null`: the plan states no `contract`, so no frozen plate aspect.
2. `plateAndCuts(partBlocks(item), columns, part === 1)` → `plate: null`: the front's grid is
   `columns: 1` and a plate needs ≥ 2.
3. `Blocks.svelte` then draws the block as a body picture: `.cut` float of `33.333%` of the 465 px
   front column = **154.9 px** wide, in a `aspect-[4/5]` box → **154.9 x 193.6 plan px**.

That is **below the picture floor** on both axes: 74% of the 210.44 px floor wide, **92% tall**. The
plan charged 350.8 x 350.8 for the same block, so the drawn box is 44% of the charged width and 55%
of the charged height; the reserved height the composer paid for is not drawn, and the page shows the
difference as white space under the story.

## 4. The date is a constant in the adapter
`mixed-day`'s dateline reads `THURSDAY, JANUARY 1, 1970` because
`frontend/src/lib/layout/fromPlan.ts:650` states it:

```ts
localDate: new Date(0).toISOString().slice(0, 10),   // "1970-01-01"
```

It is **not** the fixture's date and **not** a fallback for a stated-but-missing date: no plan
carries a date field at all (no `date`/`issue`/`weekday`/`published` key in `long-read`,
`image-heavy` or `mixed-day`, top level or per page; the only `2026-` strings in a plan are inside
image filenames). `Masthead.svelte:33` prints `formatLongDate(localDate)` and the
CSS uppercases it. `number: 1` is fixed two lines above, for the same reason. The same constant also
reaches the running head on every inside sheet (`PlacedSheet.svelte:222`,
`The Daily Tea · {formatLongDate(edition.localDate)}`) and the foot rule (`No. 1`). This is the
workbench adapter, not the product path: a stored edition passes its own `localDate`.

## The masthead, at real text size
Measured on A1 of all three snapshots (identical: the same plan geometry and the same reader).

| what | value |
|---|---|
| band the sheet reserves | **6 rows = 135.0 plan px**, although the plan states `masthead_rows: 8` (180 px) |
| masthead drawn height | **102.3 plan px** (83.7 CSS px), from margin top 120.8 to 223.1 |
| nameplate type size | **16.0 plan px**, blackletter (UnifrakturMaguntia), line box 20.8 px |
| motto | 13 px italic; dateline **10 px** uppercase, `THURSDAY, JANUARY 1, 1970` |
| clearance, masthead → first furniture | 32.7 px to the `INSIDE` line (top 255.8, 2 rows tall) |
| clearance, masthead → first content line | **100.7 px** to the headline (top 323.8); **194.3 px** to the first body line (417.4) |
| body | 15 px on a 22.5 px line |

**It reads as furniture, and smaller than a nameplate should.** The nameplate is 1.07x the body size
and **0.71x the body leading**. The lead's own headline is 45 px on a 57.2 px line
(plan `head_px: 45.0`), 2.8x the paper's own name.

Two code facts, both measured:
- **The band is cut to 6 rows.** `page.ts:468` draws `Math.min(contract.mastheadRows, headRows)`;
  `headRows` is the plan's 8, but `edition.geometry.contract` is absent, so the legacy default
  `CONTRACT.mastheadRows = 6` (`page.ts:44`) wins and 2 rows (45 px) of the composer's furniture
  reservation are never drawn.
- **The nameplate fell back to the browser's 16 px.** `Masthead.svelte:20` asks for
  `font-size: calc(var(--reader-leading, 22.5px) * 2)`, but `--reader-leading` is a *unitless
  multiplier* — `22.5/15 = 1.5` (`state.svelte.ts:135,139`, `--reader-leading: 1.5; --reader-size:
  15px`) — so the declaration computes to `calc(1.5 * 2) = 3`, invalid as a length, and is dropped;
  the `<h1>` inherits 16 px. The intended 45 px is what the same component draws on the **index
  sheet**, which sits outside `.reader-surface` and so takes the `22.5px` fallback: the edition
  prints two mastheads, one at 45 px and one at 16 px. The index sheet's own deck
  (`IndexList.svelte:23`, `calc(--reader-leading * 0.6)`) is 16 px for the same reason (13.5 px
  intended).

## What this does not establish
- Nothing about the phone shape, a stored edition reopened from the product route, or a plan that
  states a `contract`: no snapshot on disk does, so every picture here takes the pre-contract path.
  A contract plan would draw plates at `plateAspect` with `cover` instead of `contain`.
- Nothing about pictures whose sheet the camera never visits beyond forcing `loading="eager"` (the
  URL and decode were proved; the lazy-load timing was not).
- `make check-sizes` fails on the tree at measurement time: `PlacedSheet.svelte` 893 lines against a
  888 budget — a concurrent edit, not this evidence.

## Falsifiers
- Every picture above names its snapshot, sheet, plan block, loaded state and drawn box in plan px;
  one real photograph (long-read A4, 1456x1270, 105.6x132.0) and one deliberate placeholder
  (mixed-day A1, `data:`, 154.9x193.6) are separated by measurement, not by belief.
- The front's height is traced to `.cut { float: left; width: 33.333% }` plus `aspect-[4/5]`, and
  shown below the 210.44 px floor by 8% of height and 26% of width.
- The 1970 is traced to one line of TypeScript, and the absence of a date in the plan that feeds it.

## 7. The five fixes, measured again (TASK-DK0345)

Same route, same viewport, same probe, same Fit camera, run a second time after the fixes:

```yaml
before: served PlacedSheet fdbe24c409f7, Masthead e827b1a0a411, Blocks 04bbc150f09e,
        page.ts 69cd963285e5, fromPlan.ts a4a428340efa        # identical to the provenance above
after:  served PlacedSheet 8474d0b390e9, Masthead 96f97822d92b, Blocks d5c6dd39d635,
        page.ts 516d64418dc2, fromPlan.ts e96e2e1d53c5
plans:  unchanged (b5b062cecb1c, 6a8a178ec0aa, dc466bcf72cd)
route:  http://127.0.0.1:5199/workbench/plan?snapshot=<snapshot>&shape=a4&chrome=0
viewport: 1440x1200, deviceScaleFactor 1, cache disabled; camera Fit
re-run: a second run at the end of the task reproduced every box below within 0.2 plan px.
        Its served Media.svelte differed (`0cfdaccd3336`), because another agent was editing
        that file during the work: the renderer shas name this code, the boxes name the drawing.
```

The probe gained three readings for this pass, all in plan px: the grid **band** the nameplate sits
in (the `grid-area` the sheet gives it), the **inside line** and its entry count, and the **ink** a
picture paints inside its box (`object-fit: contain` geometry from `naturalWidth`/`naturalHeight`).
The before run was re-measured with the same probe, which is the only reason the two columns are
comparable.

### 7.1 The front plate draws at the measure

`plateAndCuts` now reads the plan's own verdict: a block the row marks `plate: true` is the plate on
any column count. On `mixed-day` A1 the row states `plate: true` for a **one-column** grid, so a
rule about columns had refused it and the body-image float took it. A `.cut` is a body image; a
front plate is not.

| sheet | before | after | the plan charged |
|---|---|---|---|
| mixed-day A1 · block 0 | **154.9 x 193.6** (below the 210.44 floor on both axes) | **464.9 x 199.3** at the first fix, **350.7 x 350.7** after §8 | 350.8 x 350.8 |

It draws the A9 mechanism — lifted by the plan's own `plate: true`, so a one-column front owns a
plate — and the *box* it fills is §8's question, not this one. The first fix drew it at the story's
measure with the role's ratio (`aspect-[21/9]` for a lead); §8 replaced that rule with the box the
plan charged, which for this block is the square the composer derived from an unmeasured aspect. The
two rules agree wherever the charge is the measure wide (every landscape plate) and disagree for a
portrait, which is why §8 wins: **the box suits the picture.**

**Its ink cannot be measured, and that is a limitation, not a pass.** The only front plate on disk
is `mixed-day`'s, and its URL is `data:image/svg+xml;…` — see §7.6. Its placeholder fills the box
and paints no ink. Ink on a plate is measured at §8 on two real photographs.

### 7.2 A body picture draws the box the plan charged

The box is the picture row's own `height_px`/`width_px` — the number every picture row states, on
every snapshot (`picture_boxes` is serialized only inside `placements[]`, and only on page 6 of two
snapshots, so it cannot be the author for the blocks the reader draws). The reader drew 33.333% of a
column in a 4:5 box whatever the plan charged; it now draws the charged box, and a plan row that
states none keeps the old float rather than inventing a height.

| sheet · block | the plan charged | before | after | ink (of that box) |
|---|---|---|---|---|
| long-read A4 · 31 | 328.8 x 286.8 | 105.6 x 131.9 | **328.7 x 286.7** | 328.6 x 286.7 — 100% x 100% |
| image-heavy A4 · 18 | 657.6 x 65.0 | 105.6 x 132.0 | **657.5 x 65.0** | 657.5 x 65.0 — 100% x 100% |
| image-heavy A4 · 23 | 545.2 x 484.5 | 105.6 x 132.0 | **545.1 x 484.4** | 545.0 x 484.4 — 100% x 100% |
| long-read A3 · 19 | 657.6 x 28.5 | 105.6 x 131.9 | **657.5 x 28.5** | 657.5 x 28.5 — 100% x 100% |
| long-read A13 · 55, 57 | 657.6 x 158.3, 657.6 x 160.7 | 105.6 x 131.9 each | **657.5 x 158.3, 657.5 x 160.6** | 100% x 100% each |

Nine of nine pictures on `long-read` and ten of ten on `image-heavy` now draw their charged box
within 0.2 px, and every one of them fills it: the composer derives the box from the picture's own
aspect, so `contain` is the whole picture. `image-heavy` A9 is the exception and it is the plate,
not a body picture: a 1456x1967 portrait in the plate's 16:9 box, ink 42% of the width, unchanged by
this work (it is the pre-contract plate ratio the trace above already records).

### 7.3 The nameplate is twice the leading

`--reader-leading` is a line-height **multiplier** (`1.5`), so `calc(var(--reader-leading, 22.5px)
* 2)` computed to `calc(1.5 * 2)` — an invalid length, dropped, and the browser's 16px won. The
declaration now multiplies the multiplier by the body size, and its fallback is the same length:

| A1 of all three | before | after |
|---|---|---|
| nameplate `font-size` | **16.0** px (1.07x the body, 0.71x the leading) | **45.0** px = 2 x 22.5 |
| nameplate line box | 20.8 | 42.0 |
| nameplate `height` (the furniture the sheet draws) | 102.3 | 117.7 (mixed-day 132.8: a longer motto wrap) |

The index sheet, outside `.reader-surface`, took the `22.5px` fallback and already printed 45 px;
the edition printed two mastheads, one at 45 and one at 16. Both now print 45, from one declaration.

### 7.4 The band is the rows the plan states

`page.ts` took `Math.min(contract.mastheadRows, headRows)`: the plan stated 8 rows and the legacy
constant cut it to 6. The plan now states the band; a legacy edition that states none keeps 6.

| A1 of all three | before | after |
|---|---|---|
| band (the grid item, `grid-area … / span N`) | 135.0 px, `span 6` | **180.0 px, `span 8`** = 8 rows x 22.5 |
| drawn nameplate | 102.3 | 117.7 |
| first content line (plan px from the sheet's top) | 323.8 | 323.8 (`mixed-day` 436.3 → 323.8) |

The content line did not move, and the reason is worth stating: the 2 rows the nameplate did not
take were being spent by the reader's own `INSIDE` line, which is derived from the reader's section
map and not from the plan — `index: null` on all three plans. Before, the front paid 6 rows of
nameplate + 2 of index (3, 4 and 9 entries); on `mixed-day` the index line wrapped to **157.5 px**
(7 rows) and pushed the headline down **112.5 px**. Now the plan's 8 rows all go to the nameplate and
the invented line is not drawn, because no row is free and the alternative is furniture drawn in a
row another block owns. A plan that states an index is unaffected: `fromPlan` draws it as a
placement, on the page `IndexList` measures.

### 7.5 The dateline says nothing when the plan states no date

No plan on disk states one, so `fromPlan` stated `1970-01-01` and every dev edition printed
`THURSDAY, JANUARY 1, 1970`. It now states none, and no date is drawn.

| A1 of all three | before | after |
|---|---|---|
| `<time>` text | `Thursday, January 1, 1970` | **absent** (no `<time>` element) |
| `datetime` | `1970-01-01` | absent |
| the rest of the bar | `4 stories · 3 sources · No. 1 · A1` | unchanged |

The formatters are total on an empty date (`formatLongDate('')` is `''`), so no caller can print
`Invalid Date` or crash: `EditionPage` threw `Invalid time value` from `formatWeekday` the moment the
date became empty, which is how the missing guard was found. A stored edition still passes its own
`localDate` and still prints it — `Masthead.render.test.ts` asserts both directions, since no plan on
disk can state a date to prove the positive half.

### 7.6 The limitation a visual review must carry

**`safeHref` drops `data:` URIs**, so all four pictures in the `mixed-day` fixture can never render:
they print `PICTURE UNAVAILABLE` in a hatched `[role=img]`, on every load, by construction (see
"Which snapshot is which"). Two consequences follow, and neither is a bug to fix here:

- every visual review of pictures must use `long-read` or `image-heavy`; `mixed-day` is evidence
  about the *box*, never about the picture;
- the front plate's ink is unprovable until a snapshot carries a `plate: true` picture with an
  http(s) URL. **Do not change `safeHref` in this work**: admitting `data:` is a security-shaped
  decision (an inline SVG is script and a same-origin document) and needs its own argument.

### 7.7 What these fixes do not establish

- Ink for the front plate (§7.1), for the reason in §7.6.
- The phone shape, the product route on a stored edition, and a plan that states a `contract`:
  unchanged from "What this does not establish" above.
- `PlacedSheet.svelte` was 893 lines against an 888 budget before this work (a concurrent edit) and
  is 893 after it: this task added no line to that file and did not raise the budget.

### 7.8 One more declaration of the same shape, unmeasured

`IndexList.svelte`'s deck asked for `calc(var(--reader-leading, 22.5px) * 0.6)` — the same invalid
length, the same dropped declaration, 16 px where 13.5 px was intended (§"The masthead, at real text
size"). It now multiplies the multiplier by the body size too. **It is not measured here**: no
snapshot on disk prints an index page (`index: null` on all three), so the fix is typed and
one-line, and only its twin (the nameplate, §7.3) is proved in the browser.

## 8. The plate's box comes from the picture (TASK-DK0353)

The reviewer's third finding, kept verbatim in the brief: *"I would not automatically change this to
`cover`: that could remove most of a portrait photograph. The design needs an intentional choice — a
portrait-shaped box, a chosen crop, or the full image with a better composition."*

**The rule, and why it is one line of data rather than a heuristic:** the plan already states the box
it charged for the plate — `width_px`/`height_px` on the picture row, derived by the composer from
the picture's own aspect (`picture_sizes.box_for`, within the 210.44 px floor and the 484.5 px max of
A4). The reader was ignoring it and applying the role's ratio instead. `StoryPlate.svelte` now draws
the charged box, centred in the measure, with `contain`:

- a **portrait** gets a portrait box, so the photograph fills it instead of leaving 58-68% of a wide
  box white;
- a **landscape** keeps the wide box the charge gives it, which is the measure, so its ink fills it;
- **nothing is cropped.** `cover` is not used on any plate: it removes part of a photograph to make a
  box look full, and it survives only where a *frozen contract* states its own aspect.
- an edition that states **no** box (pre-contract, `adapt.ts`) keeps the role's ratio — the old path,
  unchanged, because inventing a box is worse than a stated one.

### Measured, `long-read` and `image-heavy` (16 + 16 sheets), all 17 printed pictures

Same route and viewport as §7. `before` is the tree at `3c1b8a95` (the fixed plate ratio); `after` is
this change.

| sheet | the plate's box before | ink before | the box after | ink after | source |
|---|---|---|---|---|---|
| long-read A1 (lead, portrait) | 439.9 x 188.5 (`aspect-[21/9]`) | **32% x 100%** | **181.3 x 240.3** | 100% x 100% | 1456x1929, aspect 0.755 |
| long-read A11 (story, portrait) | 657.5 x 369.8 (`aspect-video`) | **42% x 100%** | **365.4 x 484.4** | 100% x 100% | 1456x1930, aspect 0.754 |
| mixed-day A1 (front plate, `data:`) | 465.1 x 199.3 | no ink (placeholder) | **350.7 x 350.7** | no ink | unmeasured aspect |
| the other 14 pictures | the charged box already | 100% x 100% | unchanged | 100% x 100% | — |

Long-read A1 is the reviewer's number exactly: a ~440 x 189 box with ~142 px of portrait in it (141.6
= 32.2% of 439.9). It now draws 181.3 x 240.3 — the box the composer charged — and the photograph
fills every edge of it.

### The two falsifiers, for every printed picture

| falsifier | how it was read | result |
|---|---|---|
| ink ÷ box ≥ 90% in at least one dimension | ink from `naturalWidth`/`naturalHeight` and `object-fit`, per picture | **17 of 17 at 100% x 100%** |
| no picture is cropped: the drawn box keeps the source's aspect ±1% | box aspect ÷ source aspect, per picture | **worst case 0.13%** (long-read A5/A10: 23.082 vs 23.111, a 1456x63 divider) |

`object-fit` is `contain` on all 17, so the second falsifier cannot be satisfied by a crop: there is
no crop to hide one.

### What the third branch turned out to be

The brief's last clause — *"where neither fits, the picture is deferred with its numbers"* — never
fires here, and **cannot fire in the reader**: `long-read` A5 prints a 657.5 x 28.5 divider, below the
210.44 floor, and the plan states that it prints whole (`picture.short-at-full-width`). Deferral is
the composer's (`picture_sizes.box_for` returns `deferred` before the plan exists, and
`pagination` records `break.picture-deferred` with the numbers). The reader's job is to draw the box
the plan states; a reader that deferred would be a second author of the pagination.

### What this does not establish

- A plan that states a `contract`: its plate path is unchanged (`aspectRatio` set, `cover`), because a
  frozen contract is the one place a stated ratio outranks the picture.
- The phone shape, and any picture whose row states no box (none on disk: every printed picture row
  states both numbers).
