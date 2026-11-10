# Production probe T3p — can the composer put something on page 1 that invites?

**Status:** evidence for ADR-0072 §5.2, produced 2026-11-10 on the dev instance at
revision `9ffc1454` (dirty: no; one untracked workbench file, not mine). It is a
**production** probe: the compose service, the saved layout vocabulary, and the
real reader. It is not the Spread workbench, and no artifact here is A′.

**Doc trigger:** `docs/` is a `gated` tier in `harness/harness.toml`. This file
adds a study; it edits no other document and restates no fact that another file
owns — every claim points at its owner by path and line. A human merges it.

**What was rendered, and what was only planned** (read this before the tables):

| artifact | what it is | drawn by |
|---|---|---|
| `A-production/` | an **existing** six-page edition on a throwaway account, captured before any change | the real reader |
| the two preview plans in §4.2 | `ComposeService.plan(..., fullest=True, subject="front")` — a **diagnostic** preview, not an ordinary compose | nothing; they were never rendered |

So the captures prove what an existing production edition looks like; the plans prove what
the planner does. **No changed page was rendered through the reader in this probe**, and the
"before/after" table therefore compares two plans, not two pages.

**Verdict, one line:** **A-partial**. A settings-only change moves page 1 (fill
92.3% → 100% on eligible material, one more page charged) and prints **no**
invitation, because the composer's one page-1 content gesture may not name the
section that prints the lead; the invitation the finding asks for already exists
at the reader layer, where it costs nothing to draw and no composer change to
reach.

---

## 1. The pre-registered rule, written before the run

This probe borrows the pre-registered experiment: the hypothesis, the one
variable and the pass/fail rule are fixed before the run, so the result cannot
choose the test.

**Hypothesis (from `docs/e2-probe.md`):** page one orients but does not invite;
on a sparse day a contents page is emptier than the story opener it displaces.

**The one variable:** the front section's **first block**. It becomes a
`contents` block (look `contents`, `from` = the sections printed after it). No
code change, no typography change, no picture change, no stance change.

**Pass rule (all four must hold on the composed page 1):**

1. page 1 prints the edition's **date**;
2. page 1 prints **what leads** and **what the edition holds** (a pointer list
   with page letters);
3. page 1 is **at least 60% full** by the composer's own rows;
4. the **lead story still prints in full** somewhere in the paper.

**Recorded before running:** a candidate fails on any one of the four. A
partial pass is **A-partial** and names the failed clause.

---

## 2. What production already has (checked, not assumed)

| what | where | what it means |
|---|---|---|
| **Sections have a page budget, not a page kind** | `backend/app/composition/arrange.py:125` (`Section.blocks`, `Section.pages`) | There is no `cover`, `contents` or `index` page kind. Pages come from the budget plus a dynamic last section. |
| **Seven looks, none of them a page** | `backend/app/composition/looks.py:48-116` | `story`, `brief`, `line`, `row`, `tile`, `agenda`, `contents`. A look is how one block prints. |
| **Five roles** | `backend/app/composition/measure.py:178-198` | `lead`, `story`, `brief`, `rail`, `panel`. `lead` buys a plate aspect, a kicker and a 38px title. |
| **A `contents` look exists** | `looks.py:106-114`, `composition/contents.py`, `composition/walk_entries.py` | It prints pointer entries: a headline and the page letter it points at, two lines each, rows reserved before the solve (ADR-0045, ADR-0053; `POINTERS = 5` at `contents.py:47`). |
| **…and it may only name a *later* section** | `backend/app/services/layouts.py:417-455` (`_contents`), with `later` = the sections at or after this one's neighbour | `from: ["front"]` on the front section is refused as `bad_value`. A page-1 contents can therefore never name the story that leads page 1. This is the restriction that decides the probe. |
| **The first page already prints the date, the number and the counts** | `frontend/src/lib/layout/Masthead.svelte:33`, drawn by `frontend/src/lib/reader/PlacedSheet.svelte:228-238` | The nameplate prints `formatLongDate(localDate)`, `N stories · M sources`, and `No. N · A1`. So "no page prints the edition's date" was a **prototype** fact. |
| **A page without a nameplate gets a running head with the date** | `PlacedSheet.svelte:213-221` | `A2 · The Daily Tea · Monday, November 9, 2026 · No. 2`, so the date is not left only on page 1. |
| **An index line under the nameplate** | `backend/app/composition/page_bounds.py:160-167` (`INSIDE_ROWS`), `PlacedSheet.svelte:240+` | "Inside · Front Page A1 · …", drawn in a row the composer reserves, and skipped when the paper prints one section. It was charged on the edition measured here and drew nothing, because the second section was quiet (§5.1). |
| **The reader already draws a cover with a contents grid** | `frontend/src/lib/reader/CoverPage.svelte:47-53`, `MagazineBook.svelte:32`, `Reader.svelte:291`, `coverLayout.ts` | Printed only in `magazine` mode, which is **not** the entry mode. Zero composer involvement. |

So production is not the prototype in two ways that matter: page 1 already
carries a dated masthead with the paper's counts (and an index line when more
than one section prints), and the reader already carries a dated cover with a
contents grid.

---

## 3. The least invasive change, written as a diff

**No production code was needed.** The change is one block in the saved layout:

```diff
   "blocks": [
+    {"key": "contents", "look": "contents", "from": ["latest"], "max": 6},
     {"key": "lead", "max": 1, "style": "lead"},
     {"key": "rail", "max": 4, "style": "brief"}
   ]
```

**0 lines of application code**, 1 line of layout data. It passes the save path
(`services/layouts.py:validate_layout`), so a preview cannot promise a page a
save would refuse.

Two facts fixed the shape of the change:

- `from: ["front", "latest"]` is **refused** (`sections[0].blocks[0].from[0]`,
  `bad_value`). The pointer may name only a section printed after this one.
- The stored schema-3 layout still carries `feed.types`, which the current
  validator refuses (`unknown_key`) although the composer ignores it
  (`composition/feed.py:46`, "A stored `types` key is ignored"). Any re-save of
  an existing paper has to drop it first. That is a compatibility wall between
  the stored papers and their own save path, and it is **not** part of the
  variable.

---

## 4. What the production composer did — the numbers

### 4.1 The sparse day cannot be re-composed

`ComposeService.plan()` for the sparse snapshot's own profile
(`acc8ae46-…`, edition `792e747d-…`), at the edition's own clock
`2026-10-21T12:00Z`:

| | pages | items | `seen_cuts` | `window_cuts` | sections |
|---|---|---|---|---|---|
| stored layout | 1 | **0** | 18 | 104 | both `quiet: true` |
| + contents block | 1 | **0** | 18 | 104 | both `quiet: true` |

`load_seen` (`repositories/editions.py:237-255`) reads the whole
`profile_item_seen` table with no clock filter. A past day is therefore behind
its own seen set, and production selection cannot be pointed at the frozen
`material.json` — that bundle holds *selected* material, not a candidate pool.
That is a **replay capability gap**, not a defect in current-day composition: a faithful
replay needs a frozen historical state (candidate pool, item versions, settings, seen set),
and a clock filter alone would not reconstruct it. It stays the reason a production A′ of a
past day needs artifact B's full bundle.

### 4.2 What page 1 does when the material is eligible

Same profile, same clock, with the window and the seen set off and every cap kept — this is
`fullest=True`, a **diagnostic preview** that treats the subject section specially and permits
ceiling loss. A normal compose never passes `fullest`. The numbers below describe that
diagnostic, not an ordinary production run. (`fullest`, `TASK-DK0123` — the production question "what does this section
print when it is full"):

| | pages | A1 units | A1 lowest occupied row | A1 reach | contents rows printed |

|---|---|---|---|---|---|
| stored layout | 11 | 5 (`lead` r7+29, 4 × `rail`) | 36 / 39 | **92.3%** | — |
| + contents block on `front` | 12 | 5 (`lead` r7+32, 4 × `rail`) | 39 / 39 | **100% of rows** | **0** |

**"Reach" is not coverage.** `bottom_row / rows_per_page` measures the lowest occupied row;
it does not measure how much of the sheet is filled. A placement can reach the last row while
leaving columns empty. Use it as a lower-bound diagnostic, never as a visual quality measure.

The block is legal, passes the save path's own gate (`validate_layout`, the call
`set_layout` makes), reserves its rows, and **prints nothing**: its only
permitted target (`latest`) printed nothing under the same solve, so there is no
story for it to name. The paper grew by one page and page 1 grew by three rows of
lead. No pointer, no "what leads", no "what was held".

**Against the pass rule.** Clause 1 is read off the real page (§5.1). Clauses 2–4
are read off both runs: the real edition, and the eligible-material run above.

| clause | before | after the change | means |
|---|---|---|---|
| 1 · prints the date | **pass** | **pass** | `MONDAY, NOVEMBER 9, 2026`, from the nameplate the reader draws. It printed before the change. |
| 2 · prints what leads and what is held | **fail** | **fail** | Zero pointer rows printed in either run. Nothing on page 1 says what else the edition holds. |
| 3 · at least 60% full | **pass** (74.4% real · 92.3% eligible) | **pass** (100%) | The page was already over the floor; the change used the last three rows. |
| 4 · the lead has continuation placements | **yes** (part 1 of 6 on the real edition) | **yes** (every story still placed, 12 pages) | Placement counts only. A completeness claim needs the lead's frozen source ranges compared against the printed ranges on every continuation page; that comparison was not run. |

One clause of four fails, and it is the clause the finding is about. The change
bought the paper a page and three rows of lead, and bought page 1 no invitation.

### 4.3 The candidate ADR-0072 §5.2 names first — reserve page 1 for contents

A section whose only block is a `contents` look, placed first, `from: [front,
latest]`. It passes the whole save path (`set_layout`, then a rollback, so the
dev instance's paper keeps its settings), and it composes. It could not be
measured with material on the account that can publish: that account's whole
visible pool is two long stories, and both already print (edition 1 is one story
over 11 pages; edition 2 is one story over 6). So this candidate is **expressible
and unmeasured**, and it is recorded that way rather than estimated.

---

## 5. Artifact A — the real reader, at both widths

Three renders. The first two are artifact A of a **production-composed** edition
of a throwaway dev account; the third is the negative result.

```yaml
artifact: A
edition: 33a44a26-464b-49da-bdb8-c8e738773cfe        # paper fbacdab6-…, No. 2
code_revision: 9ffc1454f3eb409f618d832b8e770403b68e6cf4 (+ dirty: no)
selection_ran: yes      # the production composer, 2026-11-09T20:48:37Z, composer 8
ranking_ran: yes
layout_ran: composer (frozen geometry, layout_schema 3, 39 rows per page)
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/2
viewport: 1440x900@1 and 390x844@2
result: rendered
partial: no
```

```yaml
artifact: A
edition: 33a44a26-464b-49da-bdb8-c8e738773cfe
code_revision: 9ffc1454f3eb409f618d832b8e770403b68e6cf4 (+ dirty: no)
selection_ran: no       # same stored edition; the reader's magazine mode and its cover control
ranking_ran: no
layout_ran: reader (CoverPage.svelte over the edition's own pages)
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/2
viewport: 1440x900@1 and 390x844@2
result: rendered
partial: no
```

```yaml
artifact: A
edition: ef94d99c-7c3f-4fee-a1fa-053002924858        # No. 3, composed 2026-11-10T01:58Z
code_revision: 9ffc1454f3eb409f618d832b8e770403b68e6cf4 (+ dirty: no)
selection_ran: yes      # 0 items selected; window_cuts 74, seen_cuts 2
ranking_ran: yes
layout_ran: composer (1 page, 0 placements)
reader_route: /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/3
viewport: 1440x900@1 and 390x844@2
result: rendered as a static print edition — no reader surface, no cover
partial: no
```

### 5.1 The page, before any change

Edition 2 is 6 pages, 39 rows a page, computed by the production composer on the
account's own material. Page A1 holds **one** unit: the lead, rows 7+22, bottom
row 29 of 39 = **74.4%**. Rows 1–7 are the nameplate and its furniture.

The reader's own text for that page, read from the DOM after the camera settled
(`harness-local/probe/t3p/page1-text.mjs`):

```
A · FRONT PAGE                      <- the running head in the top margin
THE DAILY TEA · NO. 2 · A1 OF 6     <- the reader's foot line

The Daily Tea
All the news you chose, and nothing you didn't.
MONDAY, NOVEMBER 9, 2026            1 STORY · 1 SOURCE            NO. 2 · A1

FRONT PAGE                          <- the section band

Youthful freak s--t                 <- the lead, then its deck and body
```

(Labels in `<--` are this document's. Every other line is the page's own text, in
reading order.)

What a reader can tell in half a second at 1440: the paper's name, the date, how
many stories and sources, which paper and page, the section, and one headline.
That is **orientation, complete**. What the page does not say: what else is in
the paper, and why to start here.

At 390 the same sheet, because the reader draws the same frozen page and moves
the camera (measured: the phone PNG is 780x1688 for a 390x844 frame, and page 1's
text length is 1215 characters at both widths).

**Reach:** 74.4% of rows. **The lead continues:** part 1 of 6 was placed, and the story
continues on A2–A6.

Capture: `harness-local/probe/t3p/A-production/` — 6 pages × 2 widths,
`PASS` on all 6 checks per width (listed, viewport, PNG size, page box,
non-blank, unique).

### 5.2 The cover the reader already draws

Driven by the reader's own controls (reading mode → `magazine`, then "Open the
cover"), the same edition renders a leaf before page 1 that prints:

| at 1440 (527 × 746 px, at x 456, y 106) | at 390 (294 × 416 px, at x 48, y 272) |
|---|---|
| `A finite paper` | same |
| `The Daily Tea` | same |
| `No. 2 · Monday, November 9, 2026` | same |
| `6 pages · Tap a page to open it` | same |
| 6 miniatures, `aria-label="Contents"`, `Open A1, Front Page` … `Open A6, Front Page` | same |

Clause 1 and clause 2 of the pass rule are **already satisfied** by this surface:
the date is printed, the edition's extent is printed, and the pointer list is
drawn from the edition's own pages, so it cannot disagree with them.
`harness-local/probe/t3p/A-cover2/` (`cover-a4.png`, `cover-phone.png`,
`cover-proof.json` with the text, the box and the sha256).

The cost is one setting the reader chooses: the entry mode is `newspaper` at both
widths, so a reader never meets the cover unless they press the mode control.

### 5.3 The day with nothing to print

Edition 3 was composed by the production service for the same account today: 1
page, **0 items**, `window_cuts: 74`, `seen_cuts: 2`, both sections quiet. The
route does not mount the reader (`.reader-surface` never appears). It draws a
static print edition instead, at both widths:

```
The Daily Tea
TUESDAY, NOVEMBER 10, 2026
0 STORIES · 0 SOURCES
NO. 3 · A1
Nothing new today.
— A1 —   BACK PAGE
ABOUT THIS EDITION · That's everything in Tuesday's edition.
Nothing else will be added to this edition.
```

So the emptiest day is honest and dated, and it has **no cover and no reader**:
the invitation question does not arise, because there is nothing to invite a
reader to. `harness-local/probe/t3p/edition-3-{a4,phone}.png`.

**A correction made during the probe.** A first attempt at this route reported
the app's landing-page sample paper. That attempt had raced its own login and was
unauthenticated; the sample came from the auth scene, not from the edition. The
text above is from the authenticated route, driven with the harness's own login
helper (`harness-local/probe/t3p/empty-edition.mjs`).

---

## 6. Verdict

**A-partial.** Class of limitation: **composition contract**, not the renderer.

- The renderer is not the blocker. The real reader draws a dated cover with a
  contents grid of the edition's own pages, at 1440 and at 390, today, with no
  composer involvement (§5.2).
- The composer is the blocker for **page 1 of the paper**. It has no page kind,
  and its one page-1 content gesture — the `contents` look — may not name the
  section that prints the lead (`layouts.py:417-455`). Measured on eligible
  material, the least invasive change grew the paper by a page, filled page 1
  from 92.3% to 100%, and printed **zero** pointer rows (§4.2).
- So "evolve the production composer" (option A) has evidence for *orientation*
  and none yet for *invitation*. What it needs is not a new renderer but a rule
  change: a pointer that may name its own section, or a page kind whose job is
  to invite.

---

## 7. What I refused to change

- **No application code.** Nothing under `backend/app/composition/` changed, so
  there is no `make verify-fast` for this task; the only tracked file is this
  document.
- **Typography, pictures, stances.** Not touched. The one variable is the front
  section's first block.
- **The dense day and the image-heavy day.** ADR-0072 §5.3 asks for three days.
  This probe answers one question on one day, and it says so.
- **Seen state and item content.** No row of `profile_item_seen`, `items`,
  `item_versions` or `editions` was rewritten to make a day reproduce. Edition 3
  is a real compose of what the account holds today, empty as it is.
- **`image-heavy/material.json`.** Not used. It is selected material from another
  account, and feeding it to production would have needed invented rows.

---

## 8. What remains unknown for ADR-0072

1. **Whether a pointer may name its own section.** That one rule decides whether
   page 1 can invite from the composer. It is a product decision (ADR-0045
   §2 was written to stop a pointer naming a page the reader has not seen), not
   an implementation one.
2. **The cost of a contents *section* as page 1.** Expressible today; unmeasured
   here for lack of material (see §4.3). It needs a day with several short
   stories.
3. **The sparse cover.** The cover was captured on a 6-page paper. On a 1-page
   paper it would print `1 page · Tap a page to open it` and one thumbnail. That
   is the shape the e2 probe predicts is emptier than the story it displaces, and
   it is not yet photographed. On a 0-item day there is no cover at all (§5.3).
4. **The picture ceiling in production terms** (§5.5). Untouched by this probe.
5. **A day with material.** The account that can publish holds two stories, both
   printed. A production probe that needs several stories needs an account fed
   from its own sources — the honest prerequisite for §5.3.

---

## 9. How to reproduce

```bash
# 1. The composer, read-only, on the sparse snapshot's profile (before/after).
uv run python harness-local/probe/t3p/run_production.py

# 2. Publish a real edition for the throwaway account (one edition was written:
#    No. 3, the empty day). The layout change is validated through the save path
#    and rolled back, so no paper settings changed on the dev instance.
uv run python harness-local/probe/t3p/publish.py before
uv run python harness-local/probe/t3p/contents_page.py   # save path + rollback, read-only plan

# 3. Artifact A: the real reader at 1440 and 390.
TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/baseline/capture-a.mjs \
  harness-local/probe/t3p/A-production \
  /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/2

# 4. The cover, driven by the reader's own controls.
TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/probe/t3p/cover-a.mjs \
  harness-local/probe/t3p/A-cover2 \
  /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/2

# 5. Page 1 as text, and the day that composed to nothing.
TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/probe/t3p/page1-text.mjs \
  /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/2 harness-local/probe/t3p/page1-text.png
TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/probe/t3p/empty-edition.mjs \
  /papers/fbacdab6-0b2d-4c6c-b8e2-da95ad1a85e9/editions/3 harness-local/probe/t3p
```

`make dev-api` runs no worker (`RUN_WORKER=`), so the HTTP compose-now route only
queues a job. `publish.py` calls the same `ComposeService().compose()` the worker
would call, and commits the same transaction.
