# Baseline A · the paper as the real reader draws it

**Status:** artifact A, captured 2026-11-10T00:41:18Z. One published edition, drawn by
`Reader.svelte`, photographed at A4 and phone. Not the workbench, not static HTML.

## Provenance

```yaml
artifact: A
edition: 3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5
code_revision: 9060088c88fd8d4b455f8ab1d6b5e1b0bb61bbe0 (+ dirty: no)
selection_ran: no
ranking_ran: no
layout_ran: reader (Reader.svelte over the edition's frozen composer geometry, layout_schema 3)
reader_route: /papers/22f21ea7-84a2-4e25-97ba-8ff382e3b735/editions/1
viewport: 1440x900@1 and 390x844@2
result: rendered
partial: no
```

The full record, with the evidence for each field, is
`harness-local/baseline/A/3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5/record.yaml`. The proof file
that the harness writes is next to it as `proof.json`.

## Which edition, and why

One read-only query over `editions` joined to `edition_items`, ordered by item count and
then by date:

| edition | items | local date | |
|---|---|---|---|
| `7c510ca9-3606-4414-ba42-7839ffe06704` | 30 | 2026-10-20 | unique maximum, older |
| `3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5` | 29 | 2026-11-03 | **chosen**: newest in the 29–30 item band |
| `8bd72e78-2336-4191-9398-1e03a297b2c8` | 29 | 2026-10-29 | |

"Newest with the most items" does not resolve to one row in this database. The newest date
(2026-11-09) holds stub editions with 0–6 items, so "newest" and "most items" point apart.
Every one of the 688 editions has status `ready`; none has status `published`, so the
reader route, not the status column, is what made this an artifact A render.

**Read the proof narrowly.** The six checks are capture checks — completeness, viewport,
image dimensions, page-box containment, non-blank frames, unique frames. They do **not**
establish source-text fidelity, picture completeness, or that the reading experience works.
This is a *verified capture of the paper*, not a verified paper.

## What rendered

Edition 1 of the paper "My paper": 29 items over 24 pages, composed 2026-11-04T02:21:04Z by
composer version 8, `layout_schema` 3. The paper's route is
`/papers/[slug]/editions/[number]`; the older `/edition/[editionId]` route answers with a
303 to it.

- The reader listed 24 pages off its own page strip: `A1–A6`, `B1–B18`.
- The item counts line up: `A1` holds 5 items, `A6` holds 2, the other 22 pages hold 1 each.
  29 in total, the same number as rows in `edition_items`.
- 19 `img` nodes across the 24 pages. Nine pages hold none: `A2`, `B1`, `B3`, `B6`, `B7`,
  `B8`, `B11`, `B12`, `B18`.
- The printed text runs from 244 characters (`B14`, a picture page) to 2599 (`B8`).
- The entry state, before any control is touched, is mode `newspaper`: the whole paper in one
  frame, with the reader's own chrome. `entry-a4.png` and `entry-phone.png` show it. The
  capture then presses the reader's "Single page" control, so every `page-NN-*.png` holds one
  sheet, whole, inside the frame.

## Captured against expected, at each width

| width | pages the reader listed | pages expected (`page_count`) | pages captured | frame | PNG | unique frames | checks |
|---|---|---|---|---|---|---|---|
| 1440x900@1 | 24 | 24 | 24 | 1440x900 | 1440x900 | 24 of 24 | 6 of 6 pass |
| 390x844@2 | 24 | 24 | 24 | 390x844 | 780x1688 | 24 of 24 | 6 of 6 pass |

Nothing is missing and nothing is silent: 24 pages asked for, 24 pages on disk, at both
widths. The six checks per width are in `proof.json`: every listed page captured in order,
the viewport is what it claims in the page, every PNG header is the claimed size, every page
box sits whole inside the frame, no frame is blank, and no two frames are byte-identical.

Stress line, measured on the same pages by `harness-local/baseline/measure-stress.mjs`
(`stress.json`, 2026-11-10T00:43:25Z):

```
a4    (1440x900@1): over 0px · smallest 7.5px · invisible 24 · widest ~142 chars · 24 pages measured
phone (390x844@2): over 0px · smallest 7.5px · invisible 24 · widest ~216 chars · 24 pages measured
```

Read the parts, not the sum. `over 0` means no element escapes its sheet. `widest ~142` is a
per-page estimate that counts an unbroken one-line element as one line, so treat it as an
upper bound, not as a measure of the longest set line. `invisible 24` is one hidden text node
on each of the 24 pages.

## What this baseline proves

- The real reader renders edition `3b1b04ce` today: 24 pages, in the reader's order, with
  navigation chrome, at 1440 and at 390.
- The paper on disk is the paper the product drew at revision `9060088`: viewport, page box,
  PNG size and frame uniqueness were each checked mechanically, and all twelve checks pass.
- Selection and ranking did not run for this artifact. `selection_ran: no`,
  `ranking_ran: no`. The reader drew a frozen layout that a composer wrote on 2026-11-04.
- Every later comparison of appearance has a fixed reference: same edition, same route,
  same two widths, same harness, replayable command.
- The proof is about the files on disk, not a manifest written once: all 48 page PNGs and both
  entry PNGs were re-hashed against `proof.json` and agreed on sha256 and header size.

## What it cannot prove

- It says nothing about what the composer could have picked. The 29 printed items are given;
  the candidates it rejected are not in this artifact. That is artifact B's job, with a
  complete input bundle.
- It cannot support a claim about composition quality. There is no plan, no solver run and
  no alternative layout here. A workbench render (artifact A′) must never be substituted for
  it.
- It is one edition of one paper on one date. 688 editions exist; this is one sample, chosen
  for a full paper, not for typicality.
- It was not replayed. At record time the backend API on `:8000` refused connections, so the
  current harness could not re-capture it. The capture stands on its own proof file; a replay
  needs `make dev-api` first.
- `harness-local/baseline/measure-stress.mjs` was edited after the capture to add the
  per-page stress fields. `proof.json` is the older, five-field-per-page proof. The six
  checks are the same in both revisions.

## The single most surprising thing

**There is no phone layout in this baseline.** At 390 wide the reader draws the same 24
frozen sheets and moves the camera; it does not re-flow a line. The evidence is mechanical:
the reader lists the same 24 page keys, and every page's printed text length is identical to
its A4 twin, character for character. The phone PNG is 780x1688 because the frame is
390x844 at device pixel ratio 2.

So a later claim of "better on mobile" cannot be measured against this baseline as a layout
change. It can only be measured as a change in what the camera shows, or as a new surface
that re-flows where this one zooms.

Second finding, smaller but on every page: each of the 24 pages carries exactly one text
node that no reader can see, `A · Front Page` on the A section and `B · Latest` on the B
section. The capture says the text is there and hidden. It cannot say whether that is
deliberate for assistive technology or a leak.

## How to reproduce

```bash
psql "$DATABASE_URL" -c "select e.id, e.local_date, e.page_count, count(ei.id) as items
  from editions e left join edition_items ei on ei.edition_id = e.id
  group by 1,2,3 order by items desc, e.local_date desc;"

make dev-api   # the capture needs the API on :8000; it was down when this was written

TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/baseline/capture-a.mjs \
  harness-local/baseline/A/3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5 \
  /papers/22f21ea7-84a2-4e25-97ba-8ff382e3b735/editions/1

TDT_USER=<throwaway> TDT_PASS=<redacted> node harness-local/baseline/measure-stress.mjs \
  harness-local/baseline/A/3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5/stress.json \
  /papers/22f21ea7-84a2-4e25-97ba-8ff382e3b735/editions/1
```

Nothing under production code, tests, or existing docs changed for this artifact.

Ready for visual review.
