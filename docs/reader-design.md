# The reader

> Source of truth for: the reading surface, its camera, its controls, and the
> state a reader keeps. Supersedes `docs/layout-and-rendering.md` §5 (page mode
> and column mode), which this document replaces with one reader that has two
> paces. Composer output is unchanged: this reads the frozen page.

Status: Proposed (2026-10-18). Companion: `docs/adr/0014-reader-state.md`.

## 1. Intent

The paper is finite and frozen. The reader should feel like a paper you can
handle: pick it up, put it down, lean in, turn a page. That is the whole idea.
Everything here serves handling, not browsing.

The current reader guesses the layout in the browser (`lib/layout/plan.ts`,
`estimate.ts`) and draws one long column. It exists because there was nothing
else. It is now the gap: the composer freezes a real page grid and the reader
ignores it. This design closes that gap and retires the guesswork.

## 2. What it is

One component (`Reader`) draws an edition. It has:

- **Two stops**: the **shelf** (the whole paper on a desk) and a **group**
  (one page, or two pages side by side).
- **Two paces**: **paper** and **magazine** (§4).
- **One camera** over the sheets: a transform `{x, y, s}`. Nothing else moves.
- **One overlay**: the article reader (§7), which is not a camera stop.

A group is one page or two consecutive pages in reading order (§5). A spread is
a group of two. The camera always frames a group at the shelf stop and at the
group stop; inside a group the reader may zoom and pan freely within limits.

## 3. Goals, non-goals, anti-goals

**Goals**

1. The stored page is what the reader sees. No browser-side layout guessing.
2. Reading survives on a phone, a laptop, a keyboard, a trackpad and a screen
   reader, with no JavaScript for the last three.
3. A reader never loses their place, their zoom, or their settings.
4. Movement is spatial and predictable: an arrow moves the way it points.
5. Every choice the reader makes is reversible, and saved only when it is
   *their* default.

**Non-goals (this project)**

- A new composer, new item types, or new plugins.
- Sharing, collections, or social features. The seams exist
  (`docs/extension-seams.md`); the reader does not consume them.
- Reading analytics beyond read/unread. No dwell time, no scroll depth, no
  per-tap events.
- Infinite scroll of editions. The paper stays one day.

**Anti-goals (fail even if it runs)**

- Silent layout drift between what the composer measured and what the browser
  draws. A line count that disagrees is worse than an ugly page.
- A reader that requires JavaScript to read at all.
- Settings that follow a reader without them asking, or that cannot be reset.
- Motion that cannot be turned off.

## 4. The two paces

| Pace | Home | Movement | Feels like |
|---|---|---|---|
| **paper** | the shelf | shelf ⇄ group; groups by arrow, click, drag | a newspaper spread out on a desk |
| **magazine** | the group | group ⇄ group only; no shelf | a magazine you flip |

**Paper** opens on the shelf: every sheet of today's paper on the desk at once.
An arrow, a click on a sheet, or a drag enters a group. `Esc` returns to the
shelf. This is the "see the whole paper" surface, and the only place a reader
sees everything at once.

**Magazine** opens on a group and never shows a shelf. Movement is a flip to the
neighbouring group. Its two-page group is joined into one object: no gap, a
spine shadow at the fold, one shadow under the pair. This is the user's explicit
correction: a single magazine page alone on a dark desk "looks bad", and a
two-page magazine must look like one open magazine, not two sheets.

Both paces use the same groups, the same camera and the same stored page. Only
the home stop and the framing differ (magazine joins the pair, paper keeps the
gap).

## 5. Groups, reading order, odd counts

Pages are ordered by the stored page key: section letter, then page number
(`A1, A2, B1, C1, D1`). A group is formed by taking 1 or 2 consecutive pages from
that order. **There is no even-count assumption.** A 5-page paper with two pages
per group is `A1–A2`, `B1–C1`, `D1`. A lone page is a group of one and is framed
alone, exactly like the last page of a real paper. Seven pages gives four groups
and a single tail; twelve pages gives six.

The page count comes from `edition.pageCount` (the composer's `editions.page_count`).
The reader never invents a page.

## 6. The camera, zoom and movement

**Fit.** `fit(box, viewport, pad)` returns the largest scale that shows `box`
inside the viewport with padding, capped by a maximum. Each group has one fit;
the shelf has its own.

**Zoom.** Zoom in is free and sticky. `s` may rise to `4 × fit` (and never above
a hard readability ceiling). **Zoom out has a floor at the fit of the current
group**; below that the camera snaps back to fit. So a reader cannot zoom out
into the shelf by accident, and a reader who likes large type keeps the size
they chose across page moves.

**Movement.** Three inputs, always all available, never a setting:

- **Arrow keys** move one unit spatially: up goes to the page above, right to
  the page to the right. The neighbour is chosen by cost, `along + 1.6 × across`
  among candidates within a 40 px forward threshold and an off-axis limit — not
  by distance, which picks far diagonals.
- **Drag / swipe** pans 1:1 with the finger. A release over 52 px moves one unit
  in the dominant axis; a fast release glides, then settles on the nearest group.
- **Trackpad / wheel** pans. A settle timer snaps to the nearest group.

**Fall-through.** Step past the end of a section and the reader continues in
reading order rather than dropping out. For a reader who is *between* pages, the
arrow still moves one page in reading order. Only stepping past the first or
last group goes to the shelf (paper pace); magazine stops at the ends.

**Escape** steps out one level: zoomed in → fit; group → shelf (paper pace).

## 7. The article reader

A headline, never the body, opens the article reader. It is a distraction-free
overlay: the item's own text, generous measure, no chrome except one toolbar
with the few things a reader does while reading.

- Text size (A− / A+), shared with the page text size.
- **Highlight**: select text, choose a colour, and the range is stored (§9).
  A highlight carries an optional note — this is the "comment on the thing".
- Source and original link, so a claim can be checked.
- Back to the paper, which restores the exact camera position.

The overlay is a *reading surface*, not a camera stop: `Esc` from a group goes to
the shelf; `Esc` from the overlay returns to the group.

## 8. Controls and the contents list

The toolbar is one row at the top of the reader. It is the only chrome while
reading.

- **Inline**: zoom −, zoom +, and the page range label (`B1–C1`) which is also
  the **contents** control.
- **The paper's type is the composer's.** Font and size were fixed when the
  edition was made; the reader cannot change them, which is why zoom is free and
  sticky. Text size belongs to the **article view** only (A−/A+ inside the
  overlay, `--r-size` in the lab mockup), because there the text is being read
  away from the page rather than on it.
- **Popover** behind one "more" button: pages `1|2`, magazine page-turn
  animation, reduce motion, **Make this my default**, **Reset**.
- **Contents** opens today's headlines grouped by section, in reading order,
  with the unread ones marked. One tap jumps to the page that carries a headline.

Focus is **spotlight**: the current group is lit, everything else is dimmed. No
dimming at the shelf. The orientation control is **edge tabs**: one letter per
section down the left edge. A group lights *every* letter it touches, so `B1–C1`
lights both `B` and `C`, and the range label reads `B1–C1`.

There are no other focus and orientation options. A setting with one value is
not a setting.

## 9. State: what a reader keeps

Three kinds of state, three lifetimes. All of it is per user, in the user's own
database, exportable, and it never leaves the instance.

| State | Where | Lifetime | Why |
|---|---|---|---|
| **Settings** (pace, pages, article text size, turn, motion) | `reader_prefs`, one row per user | until reset | Sticky by requirement: a reader configures once. Mirrored to `localStorage` for first paint. |
| **Read / unread** | `item_reads`, per user per edition | dies with the edition (30 days) | Powers the unread marks, the contents list and "resume". |
| **Highlights and notes** | `item_highlights`, per user per item version | until the reader deletes it | A mark in the margin. It pins the text it is attached to. |

`profile_item_seen` is *not* read state: it means "shown in a stored edition"
(`docs/data-model.md` §5). Conflating them would mark a paper read on arrival.

**Resume.** Reopening today's paper lands on the group carrying the first unread
item. Not a scroll pixel: the paper is daily and finite, so a pixel is
meaningless tomorrow, while "the first thing I have not read" is not.

**Defaults.** Exploring never commits. The reader's live view is a preview until
they press *Make this my default*; *Reset* returns to the first-visit defaults.
A phone starts at one page, a wide screen at two; that is the first-visit
default only, and the reader's explicit choice always wins.

## 10. Constraints this design must respect

1. **The frozen grid is the contract.** Every number the page needs
   (`width_px`, `content_width_px`, `columns`, `gutter_px`, `size_px`,
   `row_px`) comes from the edition. The reader performs no mm-to-px arithmetic
   and holds no page-size table.
2. **Server-rendered fallback.** With no JavaScript, the route renders every page
   in reading order as a plain vertical stack with its masthead, running heads
   and all text. The camera is an enhancement layer. This is also the print and
   screen-reader path, and the reason `docs/layout-and-rendering.md` §5's promise
   survives.
3. **Scoping.** Every request carries the session's user. Settings, reads and
   highlights are per user; another user's id returns 404.
4. **Retention.** `item_highlights` references `item_versions`, so it joins
   `backend/app/core/retention.py` and pins what it points at. A highlight is
   never silently purged.
5. **No content or secret logging.** Not the text, not the note, not the session.
6. **Doc triggers.** Schema changes need an ADR: `docs/adr/0014-reader-state.md`
   carries the three tables and their keys.

## 11. Data model

```sql
create table reader_prefs (
  user_id      uuid primary key references users (id) on delete cascade,
  pace         text    not null default 'paper'  check (pace in ('paper','magazine')),
  pages        smallint not null default 2       check (pages in (1,2)),
  text_size_px numeric(4,1) not null default 17
               check (text_size_px between 14 and 26),
  turn         text    not null default 'slide'  check (turn in ('none','slide')),
  motion       text    not null default 'auto'   check (motion in ('auto','reduce')),
  updated_at   timestamptz not null default now()
);

create table item_reads (
  user_id    uuid not null references users (id) on delete cascade,
  edition_id uuid not null references editions (id) on delete cascade,
  item_id    uuid not null references items (id) on delete cascade,
  read_at    timestamptz not null default now(),
  primary key (user_id, edition_id, item_id)
);

create table item_highlights (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references users (id) on delete cascade,
  item_version_id uuid not null references item_versions (id) on delete restrict,
  block_index     int  not null check (block_index >= 0),
  start_offset    int  not null check (start_offset >= 0),
  end_offset      int  not null check (end_offset > start_offset),
  quote           text not null,
  colour          text not null default 'amber'
                  check (colour in ('amber','sky','rose','sage')),
  note            text,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  unique (user_id, item_version_id, block_index, start_offset, end_offset)
);
```

**Why a block index and not a global character offset.** Body text is a list of
typed blocks (ADR-0010), and a story split between parts prints a *range* of
blocks (ADR-0013 §11). A global offset would need the reader to rebuild the
whole document to resolve a highlight, and would silently shift when a part
boundary changed. `(block_index, start_offset, end_offset)` resolves against one
block, which is what the renderer already draws.

**Why `item_reads` is keyed by edition.** Read state is about *this paper*, not
about the article forever. The same item may lead tomorrow's paper; reading it
today does not mark tomorrow's edition read.

## 12. API

All routes are scoped to the session's user; FastAPI stays internal.

| Route | Purpose |
|---|---|
| `GET /v1/reader/prefs` | the user's settings, or defaults |
| `PUT /v1/reader/prefs` | replace the user's settings |
| `POST /v1/editions/{id}/reads` | mark an item read (idempotent) |
| `DELETE /v1/editions/{id}/reads/{item_id}` | mark unread |
| `GET /v1/editions/{id}/reads` | the read set, for unread marks |
| `GET /v1/items/{item_version_id}/highlights` | this version's highlights |
| `POST /v1/highlights` | create |
| `PATCH /v1/highlights/{id}` | edit colour or note |
| `DELETE /v1/highlights/{id}` | delete |

## 13. Slices

Each slice is one harness task, one branch, one review.

| Slice | What lands | Depends on |
|---|---|---|
| **R1 the shell** | `Reader` replaces `EditionPage`: camera, groups, two paces, pages 1\|2, zoom floor, spotlight, edge tabs, contents list, toolbar, magazine turn, SSR stack fallback. Reads settings from `localStorage` and defaults; no DB yet. Retires `plan.ts`/`estimate.ts` from the render path. | composer placement (slice 3b) |
| **R2 sticky settings** | `reader_prefs` + ADR + API + client sync; the toolbar writes through. | R1 |
| **R3 the article reader** | The overlay: text size, highlight creation, notes, source; `item_highlights` + API. | R1, R2 |
| **R4 read state** | `item_reads`, unread marks in the contents list, resume at first unread. | R2, R3 |

## 14. Left to the builder

- Exact padding, easing curves and shadow recipes. The mockup
  (`docs/mockups/reader-lab.html`) is the tone reference, not the spec.
- The contents list's density and its keyboard model.
- Whether the turn animation slides or fades; `slide` is the shipped value
  because a 3D page curl degrades legibility mid-animation.
- How the fallback stack labels pages at very narrow widths.
