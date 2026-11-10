# S1 · one slice: a lead, a real continuation, and an accounting

One frozen story, two pages, one small intent contract (v0), an emission ledger, and a
tracked synthetic twin, drawn by an intermediate renderer. The point was not a framework. It
was to find out which parts of the proposed engine (ADR-0072 §6a: archetypes, banker,
sequence) are earned by a real page, and which are vocabulary looking for a problem.

Everything below was run in this repository. Claims are written in the shape
`docs/handoffs/evidence.md` requires: **measured**, **viewed**, **inferred**, **not tested**.

## Correction, S1 → S1a (review findings)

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
| `reading` | every source block the pages must print, full text, in order |
| `pictures` | images by **occurrence index**; two occurrences of one URL are two pictures |
| `repeats` | emphasis text repeated from a block that still prints (`pull_quote`, `figure`) |
| `omissions` | held items with `held.not-in-this-slice` and its params |

Findings it can return: `ledger.count`, `ledger.order`, `ledger.extra`, `ledger.missing`,
`ledger.duplicated`, `ledger.text-missing`, `ledger.text-truncated`, `ledger.text-mismatch`,
`ledger.picture-missing` / `-extra` / `-duplicated`, `ledger.repeat-unlabelled`,
`ledger.repeat-missing`, `ledger.repeat-not-in-source`, `ledger.omission-unstated`, and the
`ledger.drawn.*` twins for the DOM. It never reads `page.ranges` as truth: ranges are a claim,
the emitted rows are the evidence.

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

| snapshot | pages | text blocks printed / in source | pictures by occurrence | labelled repeats | justified omissions | plan findings | DOM findings (1440, 390) |
|---|---|---|---|---|---|---|---|
| long-read | front, reading, close | 52 / 52 | 0–11 of 0–11 | pull_quote, figure | 3 | 0 | 0, 0 |
| image-heavy | front, reading, close | 55 / 55 | 0–9 of 0–9 | pull_quote, figure | 4 | 0 | 0, 0 |
| sparse | front, close | 2 / 2 | — (source has none) | pull_quote | 0 | 0 | 0, 0 |
| synthetic (tracked) | front, reading, close | 19 / 19 | 0,1,2 of 0,1,2 (one URL) | pull_quote, figure | 1 | 0 | 0, 0 |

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
with promo blocks), **grammar** (the tracked surface sets its own type; F1's ten-step scale and
baseline grid are still unused by any plan), **renderer** (fluid CSS columns, no fixed page
box), **selection** (one lead and a held list), **fonts** (system serif stacks, no webfont, so a
checkout reproduces it), **the reference itself**.

## Not earned (say it plainly)

1. **The figure heuristic is not earned.** On `long-read` it printed `2023` from a
   parenthetical — a year, not a quantity — while printing `12.6 percent` correctly on
   `image-heavy`. One rule, one good pick, one bad pick: it is a token matcher, and the
   contract says so (`figure.number-in-source`).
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
