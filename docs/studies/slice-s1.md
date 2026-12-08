# S1 · one slice: a lead, a real continuation, and an accounting

One frozen story, two pages, one small intent contract (v0), an emission ledger, and a
tracked synthetic twin, drawn by an intermediate renderer. The point was not a framework. It
was to find out which parts of the proposed engine (ADR-0072 §6a: archetypes, banker,
sequence) are earned by a real page, and which are vocabulary looking for a problem.

Everything below was run in this repository. Claims are written in the shape
`docs/handoffs/evidence.md` requires: **measured**, **viewed**, **inferred**, **not tested**.

## Corrections, S1 → S1a → S1b (review findings)

The first revision passed its own check and lost text. Two defects, both fixed here:

1. **Emphasis devices replaced whole paragraphs with fragments.** A device marked a block
   "claimed" and the plan skipped the paragraph, so a 555-character paragraph displayed 95
   characters and a 477-character one displayed 72. Fixed: a device **repeats** a sentence;
   the paragraph prints in full, in order, and the repeat is labelled.
2. **`check_contract()` proved declared ranges, not rendered output.** Removing every picture,
   or emptying every passage, returned `[]`. Fixed: an **emission ledger** reconciles what the
   plan emits, and again what the browser draws, against the frozen source.

The reviewer's numbers reproduced exactly before the fix and are now all `printed_full=True`
(see "The lost paragraphs"). That defect is held still by a regression fixture.

**Second review (S1 → S1b): four counterexamples where the ledger stayed silent.** All four
returned `[]` on wrong output, and all four are now failing tests first, then fixed:

| # | counterexample | was | now |
|---|---|---|---|
| 1 | a `list` block in the lead | 0 ledger rows, no finding | rendered and accounted by its rows; unknown kinds → `ledger.unsupported-kind` and a visible marker |
| 2 | an image URL swapped for another asset | `[]` | `ledger.picture-url-mismatch` / `ledger.drawn.picture-src-mismatch`, by one documented asset-identity rule |
| 3 | the quote text replaced with an invented sentence | `[]` | `ledger.repeat-not-in-source`; the rendered repeat is checked for text, value and label |
| 4 | a DOM snapshot that is stale or unbound | reconciled as if current | `dom_check` reports `stale-plan` / `stale-surface` / `missing-binding` and the report says **DOM not checked** |

A fifth change is product policy, not a defect: **a figure is a salience claim.** The engine
prints a number only when its clause gives it context, and otherwise withholds it with a reason.

## Reading and assumptions

The ask: print one frozen story as an opening page and a continuation a reader can keep
reading, with every printed block traceable to the frozen input and a structured reason for
each device used **or withheld**; do not build F2..F4.

Assumptions, stated because they shape the result:

1. A "range" is a half-open span of block indices into one item's `body`; the frozen material
   has no finer identity than that.
2. Emphasis and figures are allowed to lose. A withheld device is an accepted outcome.
3. The real reader has no seam for a stance page (checked, see "Renderer path"), so an
   intermediate renderer draws the slice, labelled as such.

## The four ambitious questions

**Altitude.** The sentence a future agent should read: *one page of this paper can be proved
traceable to the frozen input — in the emitted text, not in the plan — and a reader can cross
its break; build the engine's vocabulary only where this test fails without it.*

**Depth.** Count the omissions **twice**: the stories the slice held (3 on long-read), and the
source text it did not print (0 characters, measured). A page that cannot name both cannot be
trusted with what it does print. This is the rule the first revision broke.

**Range.** A slice under a design hypothesis is a **spike**: time-boxed, throwaway-able,
answering one question — *does a page assembled from ranges and reasons survive a checker's
count and a reader's eye?*

**The outside judge.** Two: the ledger (machine, counts what was emitted) and the owner's eye
(appearance). This session could not open any image — every screenshot was over the read limit,
even 30 KB downscales — so appearance remains **not tested** by an eye.

## Three lines of abstraction

**The abstraction.** A page is a claim about a source: "these blocks, this order, this
emphasis". The contract makes the claim; the ledger checks the claim was paid out.

**The invariant.** The emitted blocks of the pages partition the lead's body exactly: every
block's full text once, in order; every picture by occurrence.

**The falsifier.** A plan that declares the ranges and emits nothing, or emits a fragment. Both
now produce findings, and both are tested.

## The plan (six bullets)

1. Write the contract and ledger tests first; watch them fail.
2. Implement the contract: ranges, reasons, repeats; implement the ledger and its findings.
3. Map the contract to a plan, and reconcile plan and DOM against the ledger.
4. Add only the drawing the slice needs: labelled repeats, a stat, a held page, a drawer.
5. Run it on the frozen snapshots and on a tracked synthetic fixture; count.
6. Write this study, then `make verify-fast` once.

## TDD, the actual output

Red 1 — nothing implemented, so the new names do not exist:

```
E   ImportError: cannot import name 'emission_ledger' from 'app.composition.intent'
1 error in 0.09s
```

Red 2 — the ledger implemented, the plan still skipping claimed blocks. The ledger measured
the loss directly:

```
E   assert [Finding(code='ledger.drawn-count', params={'expected': 20, 'drawn': 18}), ...] == []
E   Left contains 39 more items
```

Red 3 — "a device repeats text" asserted on the contract:

```
E   AttributeError: 'Device' object has no attribute 'repeats'
```

Red 4 — falsifying the fix, after it was green: the defect put back on purpose inside
`_blocks()` (skip a block claimed by a device):

```
FAILED test_composition_regressions.py::test_a_device_no_longer_consumes_the_paragraph_it_quotes
7 failed, 21 passed
  >  printed = next(block for block in drawn(plan) if block["block"] == 0)
E  StopIteration                     # the 555-character paragraph is not drawn at all
```

Green after restoring: `33 passed` (contract, slice, regressions).

## The intent contract, as implemented

`backend/app/composition/intent/` — three modules, one concern each:

| module | job |
|---|---|
| `contract.py` | the types, `build_intent(material)`, `check_contract(contract, material)` |
| `ledger.py` | `emission_ledger(contract)`, `reconcile(ledger, plan=…, drawn=…)` |
| `plan.py` | `surface_plan(contract, shape)` — the only module that knows a renderer |
| `report.py` | `slice_report(material, …)` — writes artifacts and separates plan-checked, DOM-checked, visibility and unproven |

```json
{"lead": {"item": "item-12", "reason": {"kind": "lead", "code": "lead.most-paragraphs",
                                        "params": {"order": 2, "paragraphs": 47, "of_items": 4}}},
 "pages": [{"number": 1, "role": "front", "ranges": [{"start": 0, "end": 8}],
            "reason": {"kind": "page", "code": "page.opening", "params": {"blocks": 8}}},
           {"number": 2, "role": "reading", "ranges": [{"start": 8, "end": 64}],
            "jump_head": "continued from page 1 · block 8"}],
 "devices": {"figure":     {"used": true, "repeats": true,
                            "reason": {"kind": "device", "code": "figure.number-in-source",
                                       "params": {"block": 5, "value": "2023"}},
                            "payload": {"value": "2023", "clause": "…the 2023 litigation…",
                                        "range": {"start": 5, "end": 6}}},
             "pull_quote": {"used": true, "repeats": true, "payload": {"text": "…"}},
             "plate":      {"used": false, "reason": {"kind": "device",
                                        "code": "plate.already-in-body", "params": {"url": "…"}}}},
 "structure": {"continuation": {"used": true, "reason": {"kind": "structure",
                                        "code": "continuation.split-at-paragraph",
                                        "params": {"blocks": 64, "minimum": 8}}}},
 "held": [{"title": "On having zero motion", "reason": {"kind": "held",
                                        "code": "held.not-in-this-slice", "params": {"blocks": 45}}}]}
```

**Two real withholdings.** The lead's hero image URL also occurs as a body block, so the plate
is withheld: `{"kind": "device", "code": "plate.already-in-body"}` — otherwise the same picture
prints twice on one page and is called two gestures. On `sparse`, the continuation is withheld:
`{"kind": "structure", "code": "continuation.not-enough-substance", "params": {"blocks": 2,
"minimum": 8}}` — one page and a stated refusal, not two thin pages.

### The emission ledger

Built from the contract, reconciled twice: against the plan (`surface_plan`) and against the
drawn DOM (`scripts/slice/probe-dom.mjs`, which reads `data-block` / `data-kind` /
`data-occurrence` from the rendered page). It accounts, per item and in reading order, for:

| row in the ledger | what it is |
|---|---|
| `reading` | every source block the pages must print, full text (or list rows) in order |
| `pictures` | images by **occurrence index** *and* asset identity; two occurrences of one URL are two pictures, a swapped URL is a finding |
| `repeats` | emphasis text repeated from a block that still prints (`pull_quote`, `figure`), with the figure's value |
| `omissions` | held items with `held.not-in-this-slice` and its params |
| `unresolved` | source block kinds the engine cannot render; named, never skipped |

**Block kind policy.** `paragraph`, `heading`, `quote` render as prose; `list` renders as rows
and is accounted by its rows; `image` renders as a picture and is accounted by occurrence. Any
other kind produces an `unresolved` entry, a `ledger.unsupported-kind` finding, and a visible
`[unsupported source block: <kind>]` marker on the page. Silence is not allowed — and this was
live, not theoretical: the frozen materials contain `list` and `quote` blocks (they sit in held
items, so the lead was not losing them, but the ledger had no way to say so).

**Asset identity, one rule.** Decode percent-encoding, drop query and fragment, take the last
path segment, lower-case it, strip resize tokens (`w_1456`, `h_900`, `c_limit`, `-1100x100-`).
So `…/image/fetch/…%2F969c1e39.png` and `…/969c1e39.png` are one asset; `Plaid-Mock--1100x100---21-.png`
and `Plaid-Mock---21-.png` are one asset; anything else must match exactly.

**Repeats are verified, not flagged.** The quote must be a substring of the block it cites, and
the figure's clause must be too, with its value inside the clause; the plan's quote text and the
figure's value and clause are compared to the ledger; and the **rendered** repeat is read out of
the DOM (text, value, clause, and the label `repeated from the text`), not inferred from a flag.

**A snapshot is evidence only when it is bound.** `dom_check` reconciles the DOM only if the
snapshot carries the sha256 of *this* plan and of *this* surface revision (the probe computes
both). Otherwise the report says `DOM not checked` and why, and returns no findings — because a
stale page is not evidence either way.

Findings it can return: `ledger.count`, `ledger.order`, `ledger.extra`, `ledger.missing`,
`ledger.duplicated`, `ledger.text-missing`, `ledger.text-truncated`, `ledger.text-mismatch`,
`ledger.items-missing` / `-mismatch`, `ledger.picture-missing` / `-extra` / `-duplicated` /
`-url-mismatch` / `-identity-unstated`, `ledger.unsupported-kind`, `ledger.repeat-unlabelled`,
`ledger.repeat-missing`, `ledger.repeat-not-in-source`, `ledger.omission-unstated`, plus the
`ledger.drawn.*` twins (including `picture-src-mismatch`, `repeat-mismatch`,
`repeat-value-mismatch`, `repeat-unlabelled`). It never reads `page.ranges` as truth: ranges are
a claim, the emitted rows are the evidence.

**Its boundary, in one paragraph.** The ledger proves that every source block of a supported
kind is emitted once, in order, with its full text or rows; that every picture is present by
occurrence *and* by asset identity at both plan and DOM level; that emphasis text is a labelled
repeat of the block it cites; and that nothing is silently dropped for being an unknown kind. It
does **not** prove that a block is visible, unclipped, or read in the order a person perceives:
visibility is measured separately (`blocks`, `zero_size` per snapshot) and reading order is
inferred from DOM order only. It also cannot see inside an image, or judge whether a figure is
editorially interesting — only whether its clause gives it context.

## The lost paragraphs, and the regression fixture

Measured on the frozen inputs, before and after the fix:

| snapshot | device | source paragraph | fragment that used to print | paragraph printed now | repeat labelled |
|---|---|---|---|---|---|
| long-read | figure | 555 chars | 95 | **555, full** | yes |
| long-read | pull quote | 281 chars | 107 | **281, full** | yes |
| image-heavy | figure | 408 chars | 80 | **408, full** | yes |
| image-heavy | pull quote | 477 chars | 72 | **477, full** | yes |
| sparse | pull quote | 328 chars | 136 | **328, full** | yes |

`backend/tests/test_composition_regressions.py` holds this still, from
`scripts/slice/fixtures/regressions/lost-paragraphs.json`: five cases, each a paragraph at the
**exact original length** (555, 281, 408, 477, 328 characters) with the device that used to
consume it. The fixture text is **invented** — the frozen originals are real article text and
stay in git-ignored `harness-local/freeze/`, per `AGENTS.md`. The twin matches the original in
length and shape (the device-worthy sentence sits inside a much longer paragraph), so the defect
cannot come back in any checkout without committing private text. Verified by falsification:
putting the defect back makes the regression fail (`StopIteration`, above).

## The ledger, counted on four snapshots

| snapshot | pages | text blocks printed / in source | pictures (occurrence, identity) | labelled repeats | unsupported kinds | omitted | figure | plan findings | DOM (bound) | zero-size blocks |
|---|---|---|---|---|---|---|---|---|---|---|
| long-read | front, reading, close | 52 / 52 | 12 / 12 | 2 | 0 | 3 | `42` (states) | 0 | current, 0 | 0 of 64 |
| image-heavy | front, reading, close | 55 / 55 | 10 / 10 | 2 | 0 | 4 | `12.6 percent` | 0 | current, 0 | 0 of 65 |
| sparse | front, close | 2 / 2 | — (source has none) | 1 | 0 | 0 | withheld (`no-number-in-source`) | 0 | current, 0 | 0 of 2 |
| synthetic (tracked) | front, reading, close | 19 / 19 | 3 / 3 (one URL) | 2 | 0 | 1 | `128` (minutes) | 0 | current, 0 | 0 of 22 |

`check_contract` returned `[]` on all four as well, and the ledger is what the build reports;
`scripts/slice/build.py` exits non-zero if any finding is not empty.

## What rendered it, at which scale

- **Path:** intermediate renderer, now **tracked**: `scripts/slice/surface/` (HTML, CSS, JS),
  driven by `scripts/slice/build.py`. It draws only what the plan states and tags every source
  block for reconciliation. The reader has no seam for a stance page: `app/composition/stance`
  is imported by nothing outside its own package, and no API or Svelte component reads a stance
  plan.
- **Viewports:** 1440×900 (`mobile 0`) and 390×844 (`mobile 1`), dpr 2, headless CDP.
  `innerWidth == scrollWidth` in all eight runs: no horizontal panning.
- **Measured type and page sizes (after the fix, paragraphs restored):**

| snapshot | width | body px | measure (ch) | front | reading | close |
|---|---|---|---|---|---|---|
| long-read | 1440 | 18.56 | 65 (2 cols) | 1355px | 3814px | 311px |
| long-read | 390 | 16.87 | 39 (1 col) | 2044px | 7958px | 315px |
| image-heavy | 1440 | 18.56 | 77 (2 cols) | 1477px | 4471px | 341px |
| image-heavy | 390 | 16.87 | 44 (1 col) | 2435px | 10463px | 320px |
| sparse | 1440 | 18.56 | 14 (short item) | 527px | — | 329px |
| sparse | 390 | 16.87 | 28 | 661px | — | 282px |

  The phone is not a scaled A4 sheet: it fetches `plan-phone.json`, drops the two-column body
  and sets 16.87px. That is above the reading floor. At 1440 the two CSS columns give 65–77ch,
  which is **wider than the 45–75ch floor recommends** — the measure comes from `slice.css`
  clamps, not from a stance file. That is the grammar gap named below, not a target.
- **Pictures:** 12/12 and 10/10 loaded with real intrinsic size in the DOM snapshot (lazy
  loading forced by scrolling before measuring). Picture *load* offline is **not tested**.

## Claims, in the required shape

```
Claim:        The rendered page displays the lead's full text — no paragraph is replaced by a device.
Evidence:     [measured] emitted DOM text reconciled against the frozen source, both widths:
              52/52 blocks (long-read), 55/55 (image-heavy), 2/2 (sparse), 19/19 (synthetic),
              each with its full source text; 0 ledger findings.
Not proved:   block kinds the fixtures lack (lists, inline quotes, video); text content beyond
              the lead item, which is held and named, not printed.
Viewed:       nothing. I could not open any screenshot in this session.
```
```
Claim:        Every picture is accounted for by occurrence, including one URL printed twice.
Evidence:     [measured] ledger occurrences 0–11 / 0–9 / 0,1,2 drawn exactly once each;
              test_two_occurrences_of_one_url_are_two_pictures_both_accounted;
              removing one occurrence produces ledger.picture-missing.
Not proved:   offline image loading; images inside items other than the lead.
Viewed:       not visually judged.
```
```
Claim:        Emphasis is a labelled repeat, not a substitute.
Evidence:     [measured] for all five device/paragraph pairs, the paragraph's full text is drawn
              and the device region carries "repeated from the text" (repeat: true in the plan);
              the 555/281/408/477/328-character paragraphs print at full length.
Not proved:   whether the repeat's position (hoisted to the top of page 1) reads well — that is a
              sequence question the engine does not answer yet.
Viewed:       not visually judged.
```
```
Claim:        A held item is stated, not dropped, and links nowhere it cannot go.
Evidence:     [measured] close page lists it with "not included in this slice"; the plan sets
              url: null; the tracked surface has no href fallback (test asserts both).
Not proved:   behaviour once items have real permalinks again (F2's block model).
Viewed:       not visually judged.
```
```
Claim:        Every source block kind is accounted for, or named as unsupported.
Evidence:     [measured] list and quote blocks render and reconcile by their own identity
              (tests); an embed block yields ledger.unsupported-kind and a visible marker;
              frozen leads contain 0 list/quote blocks, so this is proved on fixtures only.
Not proved:   real-material lists and quotes end to end (none in a lead body).
Viewed:       not visually judged.
```
```
Claim:        Pictures are verified by occurrence and asset identity, at plan and DOM level.
Evidence:     [measured] occurrences 0–11 / 0–9 / 3 verified against URL and DOM src under one
              normalisation rule; a swapped URL and a swapped src each produce a finding;
              two occurrences of one URL remain two pictures.
Not proved:   CDN variants that change the asset name rather than the resize wrapper.
Viewed:       not visually judged.
```
```
Claim:        Emphasis text is verified against the source, and its label is read from the DOM.
Evidence:     [measured] an invented quote, a quote cited from the wrong block, and a figure
              value not in its clause each produce ledger.repeat-not-in-source;
              a drawn repeat with invented text or an empty label produces ledger.drawn.*.
Not proved:   that a reader notices the repeat's placement (sequence is unowned).
Viewed:       not visually judged.
```
```
Claim:        A DOM snapshot counts only when bound to this plan and this surface.
Evidence:     [measured] four snapshots report current at both widths with the sha256 of the
              plan and surface they were taken from; stale, unbound and absent snapshots
              report "not checked" / "not present" with a note, and contribute no findings.
Not proved:   anything about the page when the snapshot is stale — that is the point.
Viewed:       n/a.
```
```
Claim:        A plan that declares coverage and emits nothing fails.
Evidence:     [measured] test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding:
              ranges kept, bodies emptied → ledger.count + ledger.picture-missing.
Not proved:   that every future renderer emits data-block; the DOM half of the ledger depends on
              that contract (documented in the surface's header comment).
Viewed:       n/a.
```

## The reference, used correctly

`docs/studies/directions.html` (Broadside) is an art-direction reference, not a gold standard.
It contains nine copies of one paragraph and 10.5px body text; matching it would reward
repetition and a density the reading floor rejects. **I have not visually judged the slice**
against it. Causes I would expect for a difference, in order: **material** (a newsletter column
with promo blocks), **grammar** (at the time of writing the tracked surface set its own type and F1's ten-step scale
was unused by any plan; `scripts/slice/stance_tokens.py` now emits each stance's steps and the surface
reads them, so this cause is historical), **renderer** (fluid CSS columns, no fixed page
box), **selection** (one lead and a held list), **fonts** (system serif stacks, no webfont, so a
checkout reproduces it), **the reference itself**.

## Not earned (say it plainly)

1. **Salience is still not earned.** The rule now refuses what it cannot justify (`2023` is
   skipped and recorded), but "has a unit and a clause" is not the same as "matters". The
   engine can say why it printed a number; it cannot say the number is the important one.
2. **Displacement is unstated.** The pull quote is hoisted to the top of page 1 while its block
   is sixth. The block prints once, in full, and the repeat is labelled — but the reader meets
   the sentence early and nothing in the plan says "moved". That is F2's pins/conflicts problem,
   now evidenced rather than hypothetical.
3. **Pagination is not considered.** The break is chosen by block count: the `long-read`
   continuation is 3814px at 1440 and 7958px on the phone. A 900px viewport and a paper page are
   different things — page 1 at 1355px is **not** by itself a defect — but an 8000px
   "continuation" is evidence that this run did not achieve considered pagination. Defining the
   intended page dimensions, and the phone's page behaviour, is S1c's first job, before anything
   measures overflow.
4. **No visual verdict**, and no offline image load test.

## Reproducible from the repository

```bash
# contract, ledger, both plans, and the counts (tracked fixture: invented text only)
PYTHONPATH=backend uv run --project backend python scripts/slice/build.py synthetic
# the frozen snapshots, when they exist locally (git-ignored, real article text)
PYTHONPATH=backend uv run --project backend python scripts/slice/build.py long-read sparse image-heavy
# serve the repo root so absolute paths resolve, then draw:
python3 -m http.server 9411 --bind 127.0.0.1
#   http://127.0.0.1:9411/scripts/slice/surface/index.html?plans=/harness-local/slice/out/synthetic
# DOM evidence and page captures (needs Chrome CDP on :9341)
node scripts/slice/probe-dom.mjs "<url>" 1440 harness-local/slice/out/synthetic/dom-1440.json 0
node scripts/slice/shoot-pages.mjs "<url>" 390 844 harness-local/slice/shots/synthetic-390 1
# the gate
(cd backend && uv run pytest tests/test_composition_intent.py tests/test_composition_slice.py \
   tests/test_composition_regressions.py -q)
make verify-fast   # exit 0 on this revision
```

The slice's own renderer, build script, probes, fixture and regression cases are tracked. Only
`harness-local/slice/out/` (generated plans, ledger, DOM snapshots) and `shots/` are local
evidence, plus the frozen snapshots themselves.

## What the engine must be able to do (the seed of S2)

Four questions this slice could not answer, each a way to fail the same page:

1. **Move a block and say so.** A page must state that a block was displaced, from which range,
   and why. Until then, emphasis is only safe where it repeats in place.
2. **Decide what a number is as data.** A stance field ("a figure is a quantity with a unit;
   never a year, never a label") would settle the `2023` case without a new heuristic.
3. **Choose the break by what a page can hold**, against a defined page size for paper and for
   phone. This slice can be wrong in both directions: two thin pages, or an 8000px page.
4. **Account for what it did not print, twice**: the stories held, and the source text not
   emitted. The ledger is the second half; the held page is the first.

The archetypes, the banker and the sequence pass stay unproven by this slice. Nothing here says
they are wrong; it says they are still proposals.

## S1c · measured pagination

S1 broke pages by block count, so a "continuation" could be 3,814px tall. S1c defines the
page first, then measures against it. This section is the S1c record; the sections above
still describe S1b's ledger, unchanged.

### The page box, in one home

`backend/app/composition/intent/geometry.py` holds the only numbers. The plan carries them
(`plan["geometry"]`), the surface sets them as CSS variables, and the paginator fills
against the same box. Nothing in the CSS decides a page width.

| | A4 | phone |
|---|---|---|
| page | 793.70 × 1122.52 px (210 × 297 mm at 96dpi) | 390 × 844 px viewport |
| margins (x / top / bottom) | 68.03 / 60.47 / 75.59 | 16 / 12 / 12 |
| running head | 32 | 44 |
| folio + rule (calibrated) | 69 | 57 |
| **content box** | **657.64 × 885.0** | **358 × 719** |
| text column (the measure) | 544 (≈54 ch at 18px) | 358 |
| type | 18px / 1.5 | 17px / 1.5 |
| furniture reserved (front / continuation) | 330 / 110 | 430 / 150 |
| **capacity** | 555 front, 775 continuation | 289 front, 569 continuation |

**What the reader does today, and what this assumes.** The reader draws the legacy
composer's fixed 390×844 phone sheet and scales it; it does not paginate for the phone. This
slice does **not** scale: the surface reflows, takes a separate phone plan, and paginates
against the phone box. So "page 1 fits" is a claim about a reflowed page at that format's own
size — and A4 and phone therefore break in different places from the same source.

**Acceptance numbers.** A page passes when its measured height ≤ `page_h` (1122.5 / 844) and
its planned `used_px` ≤ `capacity`. A continuation passes when it also records a boundary
reason (`break.capacity`, `break.widow`, `break.stranded-heading`, `break.single-block`,
`break.source-exhausted`).

### Breaks by capacity and reading boundary

`backend/app/composition/intent/pagination.py`. Paragraphs are atomic; a heading is never
left at the foot of a page; a page near full does not end on a ≤2-line paragraph
(`break.widow`); a picture taller than the space allowed is **shrunk** and the shrink is
recorded; a text block taller than a page goes **alone** with `pagination.block-overflows`.
The loop is measure → place → re-measure: `build.py` (estimates) → `probe-dom.mjs` →
`build.py --measured` (measured heights) → `probe-dom.mjs` → `build.py --measured --check`
(reconciles without writing, so the snapshot stays bound).

### Pages, against the box (measured pass)

Every maximum, every fit count and every overflow cause is **generated** from the recorded
DOM measurements by `scripts/slice/pagination_numbers.py` into
[`slice-pagination-numbers.md`](slice-pagination-numbers.md). Do not quote a number here that
the generated file does not carry: the S1c table did, and it contradicted the artifacts
(1,154px in the table against a recorded 1,240px page).

**Why those pages still overflow, stated plainly.** The paginator reserves furniture by
*page position*, not by *what lands on the page*: a pull quote or a stat can land on a
continuation, and the front page's reservation (330px) was calibrated before the synthetic
fixture's stat and quote were measured. The fix is a measured furniture reservation per page —
an S1d item, not a typography change.

### Fallbacks exercised

| case | behaviour | recorded |
|---|---|---|
| text block taller than the page | placed alone on its page | `pagination.block-overflows` (block, height, content_h) |
| picture taller than the allowed share | shrunk to 55% of capacity, aspect kept, never clipped | `pagination.image-shrunk` (block, max_px, factor) |
| page that renders over the box | kept, not clipped | `pagination.page-overflows` (page, height, over_px, cause) |
| heading at the foot | moved to the next page with what it introduces | `break.stranded-heading` |
| ≤2-line paragraph at the foot of a full page | pushed forward | `break.widow` |

### What S1c claims

```
Claim:        Pages are broken by capacity against a defined page box, and the measure stops
              at a readable boundary.
Evidence:     [measured] geometry.py in one home, carried in the plan and applied by the
              renderer (test); 13/19/16/28/4/1 pages across the snapshots; every page's break
              carries a reason and the numbers (room_px / needed_px); the 3,814px continuation
              is gone; sparse still fits on one page.
Not proved:   that every page fits — 4 of 13 (A4 long-read), 3 of 19 (phone), 3 of 16
              (image-heavy A4), 1 of 28 (phone) and 1 of 4 (synthetic A4) still render over the
              box, each recorded with a measured height and the cause (page furniture).
Viewed:       nothing. I cannot open images in this session.
```
```
Claim:        The page box is defined, and the renderer uses the same numbers as the measure.
Evidence:     [measured] plan.geometry == geometry.A4.as_dict() / PHONE.as_dict(); the CSS
              declares no page width of its own; CSS variables come from plan.geometry.
Not proved:   the real reader draws none of this — it is the intermediate surface.
Viewed:       n/a.
```
```
Claim:        Nothing is silently clipped when it cannot fit.
Evidence:     [measured] a block taller than a page is placed alone with
              pagination.block-overflows; a picture is shrunk with pagination.image-shrunk; a
              page over the box is recorded with pagination.page-overflows; the ledger stays at
              zero findings on all four snapshots (52/52, 55/55, 2/2, 19/19 blocks; 12/12,
              10/10, 3/3 pictures).
Not proved:   that a reader finds the falls acceptable.
Viewed:       not visually judged.
```
```
Claim:        The four S1b counterexamples still fail if reintroduced.
Evidence:     [measured] spot-check: replacing the quote text with an invented sentence on the
              paginated plan still yields ledger.repeat-not-in-source; the boundary tests
              (list/embed, swapped image URL, stale snapshot) remain green.
Not proved:   nothing new; this is a regression check.
Viewed:       n/a.
```

### Intermediate surface, labelled

This is the **intermediate surface** (`scripts/slice/surface`, renderer `paper-surface`-style
HTML/CSS/JS, not the reader). The plan says so (`renderer.kind = "intermediate"`), the page
header says so, and this document says so. Until the reader draws a stance page, nothing here
is a claim about the product's reader.

## S1d · the reopened findings, and the design answers

### Implementation fixes

| finding | was | now |
|---|---|---|
| pagination could loop forever | a heading at the top of an empty page emitted an empty page and never advanced (reproduced: 100px heading + 700px paragraph, hang) | the heading is placed with `pagination.heading-orphaned` and `break.heading-alone`; a step budget (`max_pages`) refuses with `pagination.budget-exhausted`; if a rule ever consumes nothing, `pagination.no-progress` + `pagination.block-overflows` force progress |
| the image shrink was recorded, not applied | plan metadata only; body images used `max-width:100%; height:auto` | the plan carries `max_height_px` per body picture; `slice.js` sets `maxHeight`, CSS uses `object-fit: contain`; the DOM height is asserted against the plan with `pagination.rendered-image-taller-than-planned`. The lead plate keeps its own treatment (`object-fit: cover`) |
| overflow causes were asserted | every overflow blamed on "unreserved quote or statistic furniture" | `diagnose_overflow()` returns `block-taller-than-box`, `device-furniture`, `margin-error`, or **`unknown`**, with the evidence (devices present, tallest block, planned use, over px). The generated cause table is in the numbers file |
| the summary contradicted its numbers | maxima hand-copied | the maxima are generated from the DOM |

### Design answers

1. **The opening gives the reader a start.** The front page reserves eight lines of body text
   (plus the paragraph gaps that carry them) out of the same page budget: the picture gives
   way, never the text and never the type size. If the material cannot reach eight lines,
   `pagination.front-short` records the shortfall. Tested on a front page whose image would
   otherwise take the whole page.
2. **The figure carries its own meaning.** A figure prints as the number *plus its noun*
   (`42 states`, `128 minutes`, `12.6 percent`) and records `salience`; a number whose noun
   cannot be established is withheld (`figure.withheld`, `why: no-meaning`). Rejected numbers
   stay visible in `params.skipped`.
3. **Orientation stays, repetition goes.** The running title leads and the section label is
   subordinate; the page no longer prints the generic role word. A continuation names its
   destination (`Continued on A3`, `S5` on the phone) and the final content page prints no
   cue at all.
4. **The phone is treated like the front page.** The same minimum-content rule applies to the
   last page of the edition (`pagination.short-page`, and a balance pass that moves a block
   back when it fits).

### The close page and the held list

A one-page edition has **no close page**: the story ends and the paper ends
(`close.folded`). A close page exists only when it can **spend**: it carries the edition's
counts and the archive line, and it records `close.spent` with what it carried. A held list
never costs a page: when there is no page to carry it, it is not printed and
`held.omitted-for-space` records the rows it would have needed. The single-sentence bordered
box is gone from the surface, and a test asserts the surface has no such element.

### Claims

```
Claim:        Pagination always terminates, and a heading that cannot sit with its block is recorded.
Evidence:     [measured] 19 tests in test_composition_s1d.py; heading+700px and
              heading+oversized-block cases terminate under a 10-page budget; the defect
              reproduced as a 3-second hang before the fix.
Not proved:   that a heading alone at the foot is editorially acceptable; it is the least bad
              of the available outcomes, not a good one.
Viewed:       not viewed in this pass.
```
```
Claim:        The image shrink is applied by the renderer and checked in the DOM.
Evidence:     [measured] plan carries max_height_px (test); slice.js sets maxHeight and the CSS
              uses object-fit: contain; a rendered 362.6px picture against a 305.5px plan is a
              finding; body and plate treatments differ by test.
Not proved:   the visual quality of a shrunk picture at 55% of the page.
Viewed:       not viewed in this pass.
```
```
Claim:        Overflow causes are evidence, or "unknown".
Evidence:     [measured] device-furniture / block-taller-than-box / margin-error / unknown,
              with the evidence attached; generated per page in slice-pagination-numbers.md.
Not proved:   the true cause of the ~23px phone residual: the box arithmetic is off, and the
              diagnosis says margin-error or unknown rather than guessing.
Viewed:       not viewed in this pass.
```
```
Claim:        A close page spends or folds, and a held list never costs a page.
Evidence:     [measured] a one-item snapshot yields one page and close.folded
              (held.omitted-for-space when rows exist); a multi-page edition's close carries
              counts + archive and records close.spent; the surface has no announcement box.
Not proved:   that the counts are the most useful close content (an archive row is a stub).
Viewed:       not viewed in this pass.
```
```
Claim:        The front page gives the reader a start.
Evidence:     [measured] the front page reserves eight lines of body and shrinks the picture to
              get them; a page that cannot reach eight lines records pagination.front-short.
Not proved:   eight lines is a target, not a proof that the page reads well.
Viewed:       not viewed in this pass.
```

### Content boundary (counted, not judged)

While the pagination is correct in geometry, the page still carries material that is not the
lead's reporting. Counting pages whose blocks include promo or closing matter (subscribe,
sponsor, tips, interviews, gift copy) while the lead's running title stands over them:

| snapshot | content pages (A4) | pages carrying promo/closing matter |
|---|---|---|
| long-read | 12 | 2 (pages 7 and 12) |
| image-heavy | 15 | 1 (page 15) |

That is a content-boundary question, not a layout one, and it is the next pass.

## S1g · repeated images: a boundary only with evidence

A repeated divider image is a Substack convention, so it is a **candidate**, not a rule. The
rule lives in one function, `segments.find_repeats()`, and needs all four conditions:

1. the same `asset_identity()` (percent-decode, drop query, last path segment, resize tokens);
2. two or more **standalone** occurrences (an image block with no text in it);
3. each excluded occurrence sits **between two runs of text**;
4. the **shape** supports furniture: aspect >= 6:1, or a rendered height under 4% of the page.

All four: `boundary.divider` (with the occurrence index) and `excluded.divider`. Anything less:
`excluded.duplicate-figure` and **no boundary** — a logo that appears twice is not a seam.
Exclusions are recorded at print time; the payload is untouched (tested by comparing the source
before and after). Two conservatism guards: no shape evidence means **no deduction** (both
pictures print), and an item whose standalone pictures are a large share of its blocks
(>= 5 images and >= 34% of blocks) is a photo set — the rule does not fire at all, because
there the repeated picture is the content.

### Counts on the frozen material

The boundary and exclusion counts, the fit table, the balance table and the phone-front picture
counts are generated by `scripts/slice/manifest.py` into
[`slice-pagination-numbers.md`](slice-pagination-numbers.md), bound to the plan hashes and the
surface revision they came from. Do not copy a number into this study: an earlier pass did, and
the gate caught the prose disagreeing with the images.

### Claims

```
Claim:        A repeated image becomes a boundary only when identity, count, position and shape hold.
Evidence:     [measured] 7 tests: wide repeat between text runs -> boundary.divider + excluded.divider;
              square repeat -> duplicate-figure, no boundary; two distinct images -> no boundary,
              both print; repeat on the lead plate -> plate prints, body copies excluded;
              unmeasured shape -> nothing deduced; gallery -> nothing fired.
Not proved:   the thresholds (6:1, 4%) against a real feed with known dividers: on this material
              every repeated asset fails the shape or position test.
Viewed:       not viewed in this pass.
```

## S1h · gate integrity, identity, and the page earning its sheet

The gate review found four blocking problems and an owner's complaint about empty space. Each is
fixed test-first; `backend/tests/test_composition_gate_integrity.py` holds the cases.

### 1 · Image identity was a filename

`terms.asset_identity()` reduced a URL to its final filename, so two different pictures called
`cover.jpg` on two hosts became one identity and the second was excluded. Identity is now
**host + normalised path**. Only an explicit wrapper may collapse two URLs: the Substack
`substackcdn.com/image/fetch/…` path carries the real S3 URL after its resize tokens, and that
wrapper resolves to the asset it wraps. A bare filename is not an identity.

| case | result |
|---|---|
| `a.example/images/cover.jpg` vs `b.example/other/cover.jpg` | two identities, both print |
| the same photograph twice, content-shaped (1200×800) | both print, no exclusion, no seam |
| the same asset twice, strip-shaped and between text runs | `excluded.divider`, `boundary.divider` |
| the same asset twice, strip-shaped but at the item edges | `excluded.duplicate-figure`, no seam |

### 2 · A boundary does not buy a sheet

`pagination.earn_pages()` is a post-pass over the broken pages: a page thinner than
`MIN_PAGE_SHARE` (22% of its capacity) is folded into the page before it when it fits **and**
belongs to the same piece of material (`page.folded`); a furniture page that cannot fold is
dropped and its blocks are held (`segment.held`, recorded as an exclusion so the accounting stays
whole); story content that cannot fold keeps its sheet and records `page.thin.accidental` or `page.thin.by-design` with the reason. A fold may never
make one page straddle two pieces of material, and no page is silently dropped.

### 3 · A section starts on the page where it starts

`contract._page_segment()` gives a page the identity of the newest segment that **begins** on it,
so a page carrying the tail of one section and the start of the next is headed by the new one.
The paragraph of material still prints once; only the orientation changes.

### 4 · One manifest, or no numbers

`scripts/slice/manifest.py` binds every number to its artifact: plan sha256, surface revision,
the DOM snapshot's own plan/surface hashes, and the capture and measure files when a gate took
any. A snapshot whose hashes do not match is reported **stale** and is not used for a number; the
generated file lists stale records instead of hiding them. The phone front now carries the lead
plate (`plan._shape(phone)["plate"] = True`), and the manifest counts front pictures on both
formats: **2 on desktop and 2 on the phone** for long-read, image-heavy and synthetic, each with
non-zero measured height.

### 5 · The page earns its sheet, or names what uses the rest

The A4 body column was 544px inside a 657.6px content box: 113px of dead air on every page. The
column is now the content box (657.6px, about 73 characters at 18px; the phone is 358px of 358px).
`contract` records `page.unbalanced` when a column is narrower than its box and no designed
element uses the remainder. The generated balance table shows **0 pages with an unused
remainder** across 83 page records.

### Claims

```
Claim:        Two different pictures with the same filename are two pictures.
Evidence:     [measured] identity = host + path; adversarial test with two cover.jpg on two hosts
              prints both; the Substack wrapper still collapses to its embedded asset.
Not proved:   other CDNs with their own wrapper conventions (only the Substack fetch path is
              trusted explicitly).
Viewed:       not viewed in this pass.
```
```
Claim:        A boundary does not automatically earn a page.
Evidence:     [measured] a one-line page folds into the page above (page.folded); a furniture page
              that cannot fold is held with rows and px (segment.held) and excluded; story content
              that cannot fold records page.thin.accidental or page.thin.by-design with the reason. Folds never straddle two pieces of material.
Not proved:   that folded closing matter reads well at the foot of a story page.
Viewed:       not viewed in this pass.
```
```
Claim:        A section is identified on the page where it begins.
Evidence:     [measured] the page holding both the previous tail and the new section mark reports
              the new running title.
Not proved:   how a reader experiences a page with two sections when neither has a mark.
Viewed:       not viewed in this pass.
```
```
Claim:        The gate's numbers are bound to the artifacts, and the phone front carries the plate.
Evidence:     [measured] manifest.json: 8 records, 0 stale; every record carries plan sha256 and
              surface revision; the DOM's own hashes match. Front pictures: desktop 2, phone 2.
Not proved:   a gate capture set (none were taken in this pass); numbers come from the DOM.
Viewed:       not viewed in this pass.
```
```
Claim:        A page either fills its content box or names what uses the remainder.
Evidence:     [measured] column 657.6 of 657.64 (A4) and 358 of 358 (phone); 0 unused remainders in
              83 page records; page.unbalanced fires when a narrower column has no designed use.
Not proved:   that 73 characters is the right measure for this paper: it is the reading floor's
              upper end, chosen to remove dead air rather than tuned for beauty.
Viewed:       not viewed in this pass.
```

## S1i · two print-path bugs the gate capture found

Both were drawing decisions, not segmentation logic. `backend/tests/test_composition_print_path.py`
holds the cases.

### 1 · The excluded sponsor still printed, as the plate

The plan was right — page 1's body started at block 1 — but `slice.js` drew `item.image.url`, the
item's **metadata** image, which was the excluded head banner. The exclusion never reached the
plate path.

Fix: the plate is chosen from the plan's own **non-excluded** image rows.
`plan._story()` promotes the first image row on the front page to the plate (`plate_block`,
`blocks.plate`) and the renderer filters that row out of the body flow, so the picture prints
once. `item.image` is no longer read by the renderer (asserted). The manifest counts front
pictures from the plan, not the DOM, so an excluded advertisement cannot make a "two front
photographs" claim true.

Measured on the frozen leads: `long-read` page 1 — plate block **1** (the photograph), body starts
at block **1**, banner block **0** excluded as `excluded.sponsor`; `image-heavy` the same shape;
`sparse` and `synthetic` unchanged. Front photographs, non-excluded, on both formats: **long-read
1, image-heavy 1, synthetic 1, sparse 0**, each confirmed rendered with a non-zero box.

A second defect surfaced while proving this: picture **shape evidence** was measured from the
current DOM, so a pass that excluded a picture stopped drawing it and the next pass lost the
evidence and readmitted it (a feedback loop). Evidence is now a cached artifact keyed by asset
identity (`image-shapes.json`), merged across passes.

### 2 · The front page still gave no start

Page 1 printed the plate, then the source's own two-line disclosure with the drop cap, then
stopped. Counting readable lines was right; the printed result did not follow the count.

Fix: `plan._split_notes()` moves the front page's stubs — a disclosure, a credit, a numeral —
into a `note` array drawn under the byline, and the body begins at the first substantive
paragraph; `drop_cap_block` names the paragraph that takes the cap. `is_stub()` lives in
`pagination` and is used by both the counter and the print path, so they cannot disagree.

Measured: `long-read` front — notes blocks **2, 3** (the disclosure and the numeral `I.`), first
body paragraph **block 4 (401 characters)**, drop cap on block 4. `image-heavy` — note block 2,
first paragraph block 3 (477 characters). `synthetic`/`sparse` have no stubs and start at block 0.

**Recorded, not fixed:** on the **phone** front for `long-read` and `image-heavy`, the plate and
the notes fill the phone's front capacity and the first story paragraph lands on page 2;
`pagination.front-short` records the shortfall. The phone front therefore still gives no start,
and that is measured, not hidden.

### Claims

```
Claim:        The excluded head banner never prints, and the front opens on the photograph that survived.
Evidence:     [measured] plan page 1: plate_block 1, body starts at 1, block 0 excluded.sponsor;
              renderer reads the plan plate and skips that row (test); manifest front pictures
              counted from the plan: 1 non-excluded photograph on long-read, image-heavy, synthetic.
Not proved:   an item whose only picture is the excluded banner has no plate (tested in the unit
              fixture, not seen in the frozen leads).
Viewed:       not viewed in this pass (no captures taken by me).
```
```
Claim:        The front page's body starts at the first substantive paragraph, and the credit line is a note.
Evidence:     [measured] long-read front: notes [2, 3], first body paragraph block 4 (401 chars),
              drop cap block 4; image-heavy: note [2], first paragraph block 3 (477 chars).
Not proved:   the phone front still starts on the plate (first paragraph on page 2) and records
              pagination.front-short.
Viewed:       not viewed in this pass.
```

## S1j · the front page was stopping at 44% (paginator bug, not a budget)

The repro was unambiguous: page 1 used 388px of an 885px content box, held only the plate and two
notes, and the story opened on page 2. Nothing overflowed; the page simply stopped, twice over:

1. **The front reserved for furniture that was already counted.** `furniture_front` was 330px,
   but the plate and the notes are *blocks* and are already in the page's measured use. Measured
   on the rendered A4 front, chrome is page-head 29 + kicker 16 + head 118 + deck 51 + byline 17 =
   **231px**. The constant is now 231 (phone 300) and the comment says where it came from.
2. **The widow rule stopped a half-empty page.** It pushed a two-line paragraph off a page that
   had 397px free, because "no room for three lines" was computed against a capacity that was
   wrong by 100px. Fixed three ways: capacity is the measured box less chrome; the widow push
   requires the page to be >= 90% of capacity *and* no room for three lines; and the **front page
   is exempt from the widow rule** — its job is to fill and give the reader a start. A front page
   that carries a substantive paragraph no longer raises `front-short`.

Plus the plate yields, as the brief required: when a front-page text block does not fit, the
largest placed picture is shrunk by the shortfall, down to 20% of its placed height and never
below 90px (`pagination.image-shrunk`, `for: front-page-text`). The text is never cut and the type
is never reduced. Plate heights on the frozen fronts after the change: long-read 416 -> 90px,
image-heavy 370 -> 90px, synthetic 395 -> 218px (the yield plus the minimum-lines allowance).

Measured on the rebuilt A4 plans:

| snapshot | front used px | of 650px capacity | of 881px content box | paragraphs on page 1 | first paragraph the reader gets | plate px after | front-short |
|---|---|---|---|---|---|---|---|
| long-read | 577.0 | 88.8% | 65.5% | 2 | block 4 (401 chars) | 90 | no |
| image-heavy | 617.0 | 94.9% | 70.0% | 3 | block 3 (477 chars) | 90 | no |
| synthetic | 650.0 | 100.0% | 73.8% | 8 | block 0 (148 chars) | 218 | no |
| sparse | 162.0 | 24.9% | 18.4% | 2 | block 0 (28 chars) | — | yes (nothing more to print) |

long-read lands at 65.5% because the page is full to within one 135px paragraph and the plate is at
its 90px floor; the page is not stopping early, it is out of blocks that fit. That is
block-granularity, not the 44% stop.

**The phone case is unchanged and recorded.** `long-read` and `image-heavy` phone fronts carry the
plate and the notes and **no paragraph**; `front-short` is raised with the numbers (long-read:
readable 0, lines 6, stub blocks 2 and 3; image-heavy: readable 0, lines 4, stub block 2).

### Claims

```
Claim:        The front page keeps filling after its furniture; the plate yields before the text.
Evidence:     [measured] long-read front 388 -> 577px used, image-heavy -> 617px, synthetic -> 650px
              (capacity); every front now carries at least one substantive paragraph (401, 477,
              148 chars); plate shrunk to the 90px floor where room was needed; 4 tests in
              test_composition_front_fill.py including the yield path (for: front-page-text).
Not proved:   a 70% content-box fill on every snapshot: long-read lands at 65.5% with the plate at
              its floor and the next block 135px (block granularity, not an early stop).
Viewed:       not viewed in this pass.
```
```
Claim:        front-short is not raised when the free space could hold the next paragraph.
Evidence:     [measured] long-read and image-heavy now raise no front-short on A4; their phone
              equivalents still do, with readable_lines 0 and the stub blocks named.
Not proved:   the threshold that would make the phone front take a paragraph.
Viewed:       not viewed in this pass.
```

## S1f — the measured after-table (this pass: items 1–6 and defects A–D)

One measured round on the committed code: `build.py` → `probe-dom.mjs` at 1440 and 390 →
`build.py --measured` → `probe-dom.mjs` again → `manifest.py`. Surface revision named in
`docs/studies/slice-pagination-numbers.md` (generated). Every number below is read from
`harness-local/slice/out/<snapshot>/` at that revision, not typed from memory.

| # | claim | before this pass | after | evidence |
|---|---|---|---|---|
| 1 | no page is taller than its box | inherited gate did not compare render to box | 8 records `current`, every page 1122.5px (A4) or 844.0px (phone), `over` empty | `manifest.json` / `slice-pagination-numbers.md`, generated |
| 2 | the gate page is generated from its captures | hand-authored page beside measured files | `gate.html` written from the manifest (2880 B); 0 captures taken, so 0 panels | `manifest.py`, exit 0 |
| 3 | a stale record withholds the gate page, not only the exit code | refused captures still drew a page | refused capture or stale record → no `gate.html` at all | `test_composition_gate_page.py` (unit); **not re-exercised with a real stale capture this round** |
| 4 | a page is named for the material its first body block belongs to | `long-read` A4 p6 title "The OpenAI Saudi spy caper" over blocks 21–24 (that segment starts at 35) | p6 head "The states come for OpenAI", first block 20; `identity.mixed` on pages 6, 7, 9 naming both pieces with their ranges; the story title prints as an opener at block 35 on page 7; the one-block mark at 34 collapses into it (`opener.repeated`) | `contract-a4.json`, `plan-a4.json`; `ledger.identity` refuses a mis-named page (test) |
| 5 | a disclosure prints once on the front | `image-heavy` printed one sentence as `deck` and as `note[0]` | the sentence prints once, as the note; `deck.repeated-in-note {page 1, block 2, chars 92}`; `sparse` likewise (`block 0, 28 chars`) | `plan-a4.json`, front deck empty; test counts the sentence in the front's printed material |
| 6 | the phone front carries the lead | `long-read` phone p1: 311.0 of 493.3px, `readable_lines 0`; `image-heavy` p1: 247.5px, `readable_lines 0` | `long-read` p1: 476.0px used, plate at 159.5px **on the front**, the lead paragraph on page 1, no `front-short`; `image-heavy` p1: 455.9px used, `readable_lines 5`, plate **deferred** 1→2 (`room_px 136.3` < floor 140, `reserved_px 345.7`), `front-short` recorded with its numbers | `contract-phone.json`, `plan-phone.json`; tests in `test_composition_front_fill.py` |
| A | `synthetic` prints over its box — a class, not a limit | A4 1150.0 / 1230.1 / 1149.1 against 1122.52; phone 858.8 / 891.4 / 865.9 / 858.8 against 844.0 (4 of 5 pages) | all pages 1122.5 / 844.0; the class is `span.section` wrapping: `.page-head` 44.2px on `synthetic` against 29.4px on `long-read`, +14.8px, and the box carries one line. The head is one line for every masthead | live re-probe; per-element boxes from CDP; `synthetic` stays in the supported set |
| B | the manifest summary equals the records' states | `8 records, 2 not current, 0 over-box` beside two refused over-box records | `8 records, 0 not current, 0 over-box`; the line is built from the states (`gate.summary_line`) | `manifest.py` output; `test_the_summary_line_counts_the_records_it_is_given` |
| C | a page that ends mid-story prints its continuation cue | 0 `.jump` elements in every snapshot; the plan stated a cue on every page | cues printed on 10 (`long-read`), 14 (`image-heavy`), 3 (`synthetic`) pages at 1440; the probe reads `.jump.out`, `cue_findings` refuses a plan whose cue did not print | `dom-1440.json` `jump` field; `page.jump-missing` (test) |
| D | the manifest fails on a *short* reserve, not on a generous one | exit 1 with 8 current records and 0 over-box, because `page.furniture-reserve-long` (the safe direction) was in the failure set | exit 0; only `page.furniture-mismatch` fails | `manifest.py`; the eight "reserve long (safe)" lines are reported, not refused |

Two costs the owner should see, both deliberate:

- **A page holds less text.** Paying for the two continuation cues raised the authored continuation
  reserve (A4 51.5 → 139.5, phone 64.6 → 152.5). Page counts: `long-read` 11 → 12 (A4) and 16 → 19
  (phone); `image-heavy` 16 (A4, unchanged) and 26 → 30 (phone); `synthetic` 4 → 5 (A4) and 5 → 6
  (phone). A14-page A4 paper is not a defect by itself, but it is fewer words per page than the
  previous revision and the owner should see the number before it stands.
- **The phone front is short against its own 8-line target.** `long-read` now reaches it (no
  `front-short`); `image-heavy` gets 5 readable lines and says so; `sparse` gets 6 (its item is two
  paragraphs). `front-short` is recorded, not hidden, and never blocks.

## Not proved (after this pass)

1. **Visibility and reading order.** Blocks are visible with a non-zero box; nothing measures
   clipping, fold position, or the order a person perceives. `zero_size` is 0 on all eight runs,
   which is a weaker claim than "readable".
2. **The look.** No screenshot was taken in this pass (the brief forbids it), so no page has been
   seen. Every statement about appearance above is a measurement of geometry, not a judgement.
3. **Captures.** `manifest.json` records 0 captures; `gate.html` has no panels. The gate's image
   resolution and sidecar binding are proved by unit tests and a served-from-disk test, not by a
   real capture in this revision.
4. **Stale-record behaviour end to end.** `capture_status` and the no-page-written path are unit
   tested; no stale capture existed in this round to exercise the refusal through `manifest.py`.
5. **Offline image load.** Unchanged from S1: pictures load from the network in the probe.
6. **The real reader.** Still no seam for a stance page; the intermediate surface draws this, and
   the two-column A4 measure (65–77ch) is still wider than the 45–75ch floor recommends.
7. **`synthetic` as a class proof.** It proves the wrapping-head class is now caught and fixed; it
   does not prove that every future material fits, and the manifest reports a reserve-long notice
   for it rather than a pass on the nose.
8. **The 8-line front target on A4.** `long-read` and `image-heavy` A4 fronts report
   `readable_lines` 6 and 4 (target 8) with the plate at its natural height. Whether the plate or
   the start should win on A4 is the phone's question, unanswered for paper.
