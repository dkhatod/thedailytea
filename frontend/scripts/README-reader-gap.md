# Reader gap check

This check gives an agent page-level evidence about the real development reader. It is **not** a
full composition quality gate and it cannot decide whether a page is artistically good.

It has two halves, and the split is the point:

- **Mechanical** (`reader-gap-plan.mjs`) — five facts the plan and the drawing can break. A finding
  fails the run and names its unit and its scope: `page 6 of mixed-day a4`, `item-00 block 7 of
  mixed-day a4`.
- **Editorial** (`reader-gap-editorial.mjs`) — a page-by-page report for a person. It never fails a
  build, has no exit code, and never says `pass`. It answers four questions in sentences and says
  `incomplete` where the facts cannot answer.

## Running it

For a self-contained reader run, pass a frozen plan. The command copies the frontend and installed
dependencies into a private temporary directory, starts its own development server, hashes that copy
before and after the run, and removes it afterward:

```sh
cd frontend
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate private --snapshot
```

The report records the snapshot hash and browser and Node versions. The source tree is hashed before
and after the copy; a source change or a different copy aborts the run. The private copy is checked
again after the browser runs. It binds the private frontend files and copied dependencies, **not**
the supplied plan to a current composer build, the browser executable, system fonts, remote
resources, or the snapshot to a Git commit. A changed snapshot aborts without page findings. The
caller must supply the intended input. `snapshot-fail` describes that input and snapshot; it is not a
current-build verdict. The copied dependencies make this mode slower and require temporary disk
space.

To compare a frozen plan with a reference plan selected by the caller:

```sh
cd frontend
npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate http://127.0.0.1:5199 --reference /path/to/reference/plan-a4.json
```

Different plan bytes return `stale`, even when material and page counts match. A match returns
`incomplete` with no page findings: the selected reference is not independently established as
current and the renderer is not bound. This mode does not launch a browser. The plan half still runs,
so it reports `mechanical.findings` for the plan you passed — including the free-space comparison,
the only check that needs two plans — and exits `1` if it has any.

To investigate a historical plan without claiming a current-build result, start the development
reader and run:

```sh
npm run dev -- --host 127.0.0.1 --port 5199
# In another terminal:
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  npm run audit:reader -- /path/to/frozen/plan-a4.json a4 estimate http://127.0.0.1:5199 --historical
```

Omit `CHROME_BIN` to use Playwright's installed Chromium. Use `measured` instead of `estimate` only
when that is known. The pass is caller-supplied, not verified. Historical mode copies the input into a
uniquely named reader fixture, checks that copy's digest, and removes it on exit. It does not read the
shared slice output itself. The development route must be available; preview/production routes return
404.

The JSON report contains the plan and material hashes, shape, caller-supplied pass, Git revisions,
`mechanical` (findings, notes, recorded moves, free space, verdict), `editorial` (per page and the
four asks), a result per page, and the checks it did not perform. It does not print article content.
Git revisions do not bind a dirty worktree; the snapshot hash binds the copied files rather than a
commit. Page-level `evidence` states observed line counts and overflow; `planned.used_px` is a plan
estimate, not a browser measurement. Line counts cover body text rectangles intersecting the sheet;
other ancestor clipping is not checked.

## What counts as an observation

A browser rect becomes evidence in exactly one place (`readLineBox` in `reader-gap-core.mjs`). The
four sides must be finite, no side may be reversed (`left <= right`, `top <= bottom`), a line box must
hold a line (`height > 0`), and the sheet's own edge must not cut the box — `page.sheet` states that
edge in the sheet's own pixels. A rect that fails is not a measurement: the element that owns it is
not measured, the page is `incomplete` rather than `pass`, and the finding says
`reader.rect-not-measured` with the reason and the rect exactly as it arrived. That state is sticky
per element: one unreadable line box makes the element incomplete on that page, and a later readable
rect may not restore it — a page is not measured because most of it was readable. An invalid element
marks only itself: a collision between two observed line boxes still fails the page even when
another observation on the page is malformed, so a bad rect can neither launder nor hide a real one.

## What an ancestor hides

A line box says where text was laid out, not whether the reader can see it. An ancestor whose
`overflow` is not `visible` on either axis (or that declares `contain: paint`) paints only the part of
the glyph inside its own box, so each element's glyph boxes are intersected with the whole chain
between it and the sheet. If a glyph is cut, the finding is `reader.text-clipped`: the element, the
ancestor that cut it, the line box, the ancestor's box, the visible intersection, the pixels lost in
each direction, and the characters whose own box the ancestor swallowed. Clipped text is text a
reader cannot read, so it is a **mechanical failure**, not an advisory.

The other direction matters as much: the comparison uses **glyph** boxes, not line boxes, so an
ancestor that cuts only leading, whitespace or padding removes no glyph and does not fire. A layout
that clips harmlessly stays green, and a line fully inside every ancestor passes. The sheet itself is
not in the chain — a line the sheet cuts is `reader.rect-not-measured`, and one line must not be two
findings.

## Is a number a measurement?

Every sheet is read **twice**, a wait apart, after its fonts, its images and two frames have settled.
The page's own ink and each placement's ink, allocation and box must agree within a pixel. When they
do not, the page is `incomplete` and `reader.unstable-measurement` names the item, which number
disagreed and **both** numbers. A single reading is a sample, not a fact, so `evidence.readings`
states how many readings the page rests on.

A typeface that failed to load is `reader.font-not-loaded` and the page is `incomplete`: the sheet was
drawn, but not in the face it was composed for.

## What the numbers passed through

`provenance.measured_through` records the commit, the paths that were dirty, and the sha256 of every
audit module and every file of the reader surface that drew the sheet, twice per run. `moved` names
the modules that changed while the run held them, `page_reloads` counts the dev-server reloads that
destroyed an execution context mid-read (each is retried and recorded), and `tree_sha256` is carried
on every page. A measurement without its provenance is a sample of an unknown population.

## Breaking a page on purpose

`--fault=<name>` injects one defect into the drawn plan before any rect is read, for end-to-end
falsifiers of the browser observation itself. Nothing changes without the flag: a clean run takes the
same path and reads the same pixels.

| fault | what it breaks | finding that must appear |
| --- | --- | --- |
| `overlap-headline` | every headline is pulled down over the body text below it | `reader.text-overlap` |
| `region-overflow` | one placement prints past the rows it was allocated | `reader.region-overflow` |
| `clip-ancestor` | every placement body is cut to 6px by `overflow: hidden` | `reader.text-clipped` |
| `missing-page` | the last sheet the plan states is not drawn | page `incomplete` |
| `missing-font` | every font request is aborted | `reader.font-not-loaded` |

A faulted run records `header.faults`, `provenance.faults` (what each fault breaks and what it must
cause) and `provenance.fault_effects` (which sheet it actually touched), and it can never return
`mechanical-clear`: the page it looked at is not the page the plan asked for.

```sh
node frontend/scripts/reader-gap-check.mjs harness-local/slice/out/long-read/plan-a4.json a4 measured \
  http://localhost:5199 --historical --fault=clip-ancestor
CHROME_BIN='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  node --test frontend/scripts/reader-gap-browser-falsifiers.browser.mjs   # the external falsifiers
```

## Box fit, not row crossing

A row crossing is not a fault: a display headline is meant to span several rows, and any line can
cross an arbitrary row boundary because of where it started. So the gate is box fit, asked of each
box the plan states, separately:

1. **the head** — the plan's reservation (`head_px`), the height the headline drew, its line count
   and the width of its longest line. `reader.head-overflow` carries those four numbers and the
   excess, so a head that spans three rows inside its box passes and a head whose ink passes the
   reservation fails;
2. **the body** inside what is left of the placement after the head and any picture with a stated
   height — `reader.body-overflow` with `reserved_px`, `drawn_px`, `over_px`;
3. **the picture** inside its own stated height — `reader.picture-overflow`, same three numbers;
4. **the placement** inside the sheet — `reader.placement-off-sheet` with its box and the sheet;
5. and unreadable or unstable evidence stays `incomplete` (the rect and stability rules above).

A box the plan does not state is `null` in the record and is **not** checked: absence is not a fit.
`rows_allocated >= rows_needed` and the per-row record below are the *explanation* of a bad fit, never
the verdict.

## Per row, not per page

A page total says a placement is short; it cannot say which of three terms is wrong. Every placement
therefore states `row_px` (the row unit), `rows_allocated`, `rows_needed` (`ceil(ink / row_px)`),
`ink_px`, `px_per_row` (`ink / rows_allocated`) and `rows`: one entry per allocated row, empty rows
included, each with the lines it drew, the height they took (`ink_px` from the row's own top) and what
it carried — the block's print order inside the body, its kind and the start of its words, because the
reader publishes no block index in the DOM.

`reader.region-overflow` names the first row whose ink passes its own row unit
(`first_row {row, ink_px, over_px, lines, carried}`) beside those totals. Two faults read the same on
a page and differently here: 13 rows allocated against 30 needed is a short allocation, and every row
at 51px against a 22.5px unit is a wrong unit. A placement short by rows whose every row is exact
names **no** row — the shortfall is the allocation's, and `rows_needed` says so.

## How many runs agreed

`provenance.measured_through.runs_agree` records, beside the tree hash, how many runs of the same
tree, plan, shape and fault set produced the same page verdicts and inks: `{agreeing, compared,
plan_runs, trees}`. On a tree that moves under the runs each run is its own population and the field
says `1/1` — the honest answer — while `plan_runs` and `trees` say why the comparison is refused
rather than leaving a reader to infer it. Records live in `harness-local/audit-runs/`.

## The summary and the detail are one fact

`mechanical.findings` is derived once, by `unionFindings`: the plan half's findings and every page's
findings, in page order, the same objects. `overall`, the exit code and `mechanical.verdict` all read
that one list, so a page cannot fail while the summary stays empty.

## The five mechanical invariants

1. `plan.block-unaccounted` — the lead item's body, as the plan's own segmentation states it, is
   covered by blocks it prints, blocks it excludes and blocks the extraction could not settle. A
   block in none of the three is named with the item and the block index. The plan publishes only the
   lead's segmentation and exclusions, so another item's hole is a **note**
   (`plan.accounting-headless-item`), not a loss: the plan's own fields cannot prove it.
   `plan.accounting-sums` checks the plan's promise that `source = printed + excluded` per kind.
2. `plan.reading-order` — for one item the drawn block indices never go backwards, unless the row
   itself states the move (`deferred_from_page`: a picture pushed to the next page), which is
   reported as `plan.block-deferred`. `plan.block-drawn-twice` names a block drawn twice; a split
   block's declared parts must each print once, and `plan.block-part-missing` names a part no page
   draws.
3. `plan.opening-head-missing` / `plan.head-names-another` — the first page of an item draws that
   item's head, and the head is a title the plan states for the piece. `plan.head-collapsed` (and
   `-drawn`) name a page carrying two placements under one title. A page that starts a new passage
   *inside* an item is not checked here; the editorial report asks about its section mark.
4. `plan.page-count` / `plan.page-not-drawn` / `plan.close-not-drawn` — the pages the plan states are
   the pages the reader drew, and a stated close page draws. Without a browser the check is
   `incomplete` (`plan.page-count-unmeasured`), never a pass.
5. `plan.free-space-rose` — **advisory, never a failure.** The edition's free space,
   `sum(capacity_for(box, role, number) - used_px)` over the pages that carry regions, is reported
   against a supplied reference, with its unit (`px of body room, after the page's furniture, times
   its columns`) and its scope (pages with regions). It is a **note**, so it never changes the exit
   code: a fall in total free space is conserved only under this move's assumptions — the same
   candidate, the same constraints, a page that did not fall — and a plan may legitimately spend
   more room on a day that earned it. The failure belongs to the invariants that hold by
   construction. Capacity is the plan's own `reserve_px` and `grid.columns` against
   `geometry.content_h`. No reference is a number without a comparison
   (`plan.free-space-no-reference`); a page that states no reserve or no grid is
   `plan.free-space-unmeasured`.

## The editorial report

Each page carries `refused_opening` when the plan states one (`page.opening_refused`, a
`page.opening-declined` reason), rendered as **six lines** in the order a reviewer reads them: the
candidate (`next_item`), its real cost (`needed_px`), the room (`free_px`), the ordering consequence
(`own_last_px`, `own_last_block`, `own_last_whole_px`, `own_last_basis`), the decision (`why`), and
**the page as drawn** (`drawn_px`, `drawn_share`). The ask `openings_declined` sums them, or says
`none` and why — no page refused an opening. This is the denominator that stops "target zero"
becoming the new quota: a reader of the report asks *"was this the right choice?"*, not *"did the
counter fall?"*. A refused opening is never a failure.

Per page: **movement** (`showcase`, `deeper`, `quiet`, `close`, with the fact that decided it), fill
(used, capacity, free, share), the piece it **opens**, whether a **continuation leaves a hole**
following material could have filled, whether a **short page is a stated choice**, and whether the
page starts a **new passage** whose mark the sheet does not print.

Then the four questions a human should answer without reading every page:

- `opening_invites` — does the opening page invite, in one sentence someone would say aloud?
- `continuation_reads_as_immersion` — `immersion`, `a gap`, or `incomplete`.
- `same_chunk` — is any page the same chunk of text with no attention to hierarchy, continuity or
  space?
- `edition_ends` — does the edition end?

A page the browser did not measure is `incomplete` there, and an unmeasured continuation outranks a
gap: the plan's own numbers are not the page.

## Overall and exit codes

- **Mechanical failure:** a finding above, or a page the browser measured that breaks the plan's
  column count or draws a line outside the sheet. Missing pages and unmeasurable pages are
  **incomplete**, not passes. A page that draws a rect the audit cannot read as a line box is
  `incomplete` too, and `mechanical.unmeasured_pages` names the rect, the typeface that failed
  (`fonts`) or the two readings that disagreed (`unstable`).
- **Editorial advisory:** the report always renders; it cannot fail the run.
- **Overall:** snapshot or historical mode returns `<mode>-fail` if the mechanical half found
  anything; otherwise `<mode>-incomplete`. Reference mode returns `stale` or `incomplete`. No mode can
  return `pass`.
- **Exit code:** `1` means a mechanical finding — in every mode. `2` means stale, incomplete, or a
  setup error.

Harness checks: `node --test frontend/scripts/` (the advisory rule for free space, the six facts of
a refused opening, the measurement-stability rules, the provenance record and the fault seam).

Unit checks: `npm run test:unit -- --run src/lib/layout/readerGapAudit.test.ts
src/lib/layout/readerGapInvariants.test.ts src/lib/layout/readerSnapshot.test.ts
src/routes/workbench/plan/pinnedInventory.test.ts`. Every invariant has a test-the-test: a doctored
plan that makes it red, and the same fixture clean. Those fixtures are objects built in the test, so
no mutable shared directory can make one of them green. The separate `planContinuity.test.ts`
protects the previously fixed split-paragraph defect.
