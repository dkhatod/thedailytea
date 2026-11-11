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
  `incomplete` too, and `mechanical.unmeasured_pages` names the rect.
- **Editorial advisory:** the report always renders; it cannot fail the run.
- **Overall:** snapshot or historical mode returns `<mode>-fail` if the mechanical half found
  anything; otherwise `<mode>-incomplete`. Reference mode returns `stale` or `incomplete`. No mode can
  return `pass`.
- **Exit code:** `1` means a mechanical finding — in every mode. `2` means stale, incomplete, or a
  setup error.

Harness checks: `node --test frontend/scripts/` (the advisory rule for free space, and the six
facts of a refused opening, including both shapes).

Unit checks: `npm run test:unit -- --run src/lib/layout/readerGapAudit.test.ts
src/lib/layout/readerGapInvariants.test.ts src/lib/layout/readerSnapshot.test.ts
src/routes/workbench/plan/pinnedInventory.test.ts`. Every invariant has a test-the-test: a doctored
plan that makes it red, and the same fixture clean. Those fixtures are objects built in the test, so
no mutable shared directory can make one of them green. The separate `planContinuity.test.ts`
protects the previously fixed split-paragraph defect.
