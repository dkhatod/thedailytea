# S1 · one slice: a lead, a real continuation, and what it proved

One frozen story, two pages, one small intent contract (v0), drawn by an intermediate
renderer. The point was not a framework. The point was to find out which parts of the
proposed engine (ADR-0072 §6a: archetypes, banker, sequence) are earned by a real page,
and which are vocabulary looking for a problem.

Written by an implementation agent in one 45-minute box. Everything below was run, not
assumed. Measurements come from `harness-local/slice/out/*/dom-*.json` and
`*-measure.json`; counts come from `check_contract`.

## Reading and assumptions

The ask: print one frozen story as an opening page and a continuation that a reader can
keep reading, with every printed block traceable to the frozen input, and with a
structured reason for each device that is used **or withheld**. Do not build F2..F4.

Assumptions, stated because they shape the result:

1. A "range" is a half-open span of block indices into one item's `body`, as the frozen
   material stores it. The frozen input has no finer identity than that.
2. "Emphasis" and "figure" are allowed to lose. A withheld device is an accepted outcome.
3. The real reader has no seam for a stance page (checked, see "Renderer path"), so an
   intermediate renderer draws the slice, labelled as such.

## The four ambitious questions

**Altitude.** The sentence a future agent should read: *one page of this paper can be
proved traceable to the frozen input, and a reader can cross its break — so build the
engine's vocabulary only where this test would fail without it.* Not "a framework that can
print nine page types"; a proof that the page is the unit of truth.

**Depth.** The thing a top editor would add unprompted, and this slice does: **count the
omissions**. S1 does not only print the lead, it names the three stories it held and the
reason, on a printed close page. An engine that cannot say what it left out cannot be
trusted with what it left in. (Done: `held` rows, `held.not-in-this-slice`.)

**Range.** A slice under a design hypothesis is a **spike** in the product sense:
time-boxed, throwaway-able, and it answers exactly one question — *does a page assembled
from ranges and reasons survive a reader's eye and a checker's count?* Not a prototype to
extend, not a migration step.

**The outside judge.** Two: `check_contract` (a machine, counts) and the owner's eye
(appearance). This session could not see images (every screenshot was over the read
limit), so the appearance verdict is explicitly outstanding — the same limit recorded in
`docs/e2-probe.md`.

## Three lines of abstraction

**The abstraction.** A page is a claim about a source: it says "these blocks, this order,
this emphasis". The contract makes the claim explicit; the renderer only draws it.

**The invariant it implies.** The displayed blocks of the pages partition the lead's body
exactly: every block once, in order, nothing invented.

**What would falsify it.** A page where a block is printed twice (a pull quote that is
also inline), or where reading order changes without the plan saying so. The second one
**did** happen in this slice — see "Not earned", item 2.

## The plan (six bullets)

1. Write the contract tests first, on a synthetic material fixture; watch them fail.
2. Implement the contract: ranges, reasons, passages, figures, withheld verdicts.
3. Map the contract to a plan the existing intermediate surface already knows how to draw.
4. Add only the drawing the slice needs: a stat, a note, a provenance drawer.
5. Run the same code on `long-read`, `sparse`, `image-heavy`; count.
6. Write this study, then `make verify-fast`.

## TDD, the actual output

Red 1 (nothing implemented):

```
tests/test_composition_intent.py:17: in <module>
    from app.composition.intent import (…)
E   ModuleNotFoundError: No module named 'app.composition.intent'
1 error in 0.08s
```

Red 2 (first implementation; three failures, two of them real design findings):

```
FAILED test_every_device_used_or_withheld_carries_a_structured_reason
FAILED test_a_number_with_its_clause_is_a_figure_candidate
  assert '41' in Device(... value='0', clause='Paragraph 0 of the lead, …').payload.value
FAILED test_the_surface_plan_draws_the_same_ranges_as_the_contract
```

The `'0'` failure is the interesting one: a bare one-digit number is a label
("Paragraph 0", "1 — Sacred margins"), not a quantity. The fix is a rule, not a tweak:
a figure needs two digits or a unit. The plan failure was a test bug (the stat region
carries its own sub-range, which is correct).

Red 3: `continuation` was modelled as a device, so it had to "print something". It does
not: where the break falls is structure, not a fragment printed on the page. `devices`
(things that print) and `structure` (decisions about the page) are now separate.

Green: `12 passed in 0.06s`.

## The intent contract, as implemented

`backend/app/composition/intent/` — two modules, ~600 lines with docstrings:

- `contract.py` — the types, `build_intent(material)`, `check_contract(contract, material)`.
- `plan.py` — `surface_plan(contract, shape)`; the only module that knows a renderer.

Shape of the data (abridged, from `harness-local/slice/out/long-read/contract.json`):

```json
{"lead": {"item": "item-12", "title": "The states come for OpenAI",
          "reason": {"kind": "lead", "code": "lead.most-paragraphs",
                     "params": {"order": 2, "paragraphs": 47, "of_items": 4}}},
 "pages": [{"number": 1, "role": "front",
            "reason": {"kind": "page", "code": "page.opening", "params": {"blocks": 8}},
            "ranges": [{"start": 0, "end": 8}],
            "passages": [{"range": {"start": 2, "end": 8}, "texts": ["This is a column about AI…"]}],
            "pictures": ["https://storage.ghost.io/…/Plaid-Mock--1100x100---21-.png"]},
           {"number": 2, "role": "reading", "jump_head": "continued from page 1 · block 8",
            "ranges": [{"start": 8, "end": 64}]}],
 "devices": {"figure": {"used": true, "reason": {"kind": "device", "code": "figure.number-in-source",
                                                "params": {"block": 5, "value": "2023"}},
                        "payload": {"value": "2023", "clause": "(It's also significantly smaller than the 2023 litigation…)",
                                    "range": {"start": 5, "end": 6}}},
             "pull_quote": {"used": true, "reason": {"kind": "device", "code": "quote.verbatim-sentence",
                                                    "params": {"block": 6, "chars": 107}},
                            "payload": {"text": "The states argue that OpenAI engineered ChatGPT…"}},
             "plate": {"used": false, "reason": {"kind": "device", "code": "plate.already-in-body",
                                                "params": {"url": "…/Plaid-Mock--1100x100---21-.png"}}}},
 "structure": {"continuation": {"used": true, "reason": {"kind": "structure",
                                "code": "continuation.split-at-paragraph",
                                "params": {"blocks": 64, "minimum": 8}}}},
 "held": [{"title": "On having zero motion", "reason": {"kind": "held", "code": "held.not-in-this-slice"}}],
 "constraints": [{"code": "text.verbatim"}, {"code": "body.once"}, {"code": "range.kept"},
                 {"code": "context.preserved"}]}
```

**One real withholding, with its reason.** The lead has a `plaid` hero image in the item
(`item.image`), and the same URL also occurs as a block inside the body. The contract
withholds the plate:

`{"kind": "device", "code": "plate.already-in-body", "params": {"url": "…/Plaid-Mock--1100x100---21-.png"}}`

The alternative would print the same picture twice on one page and call it two gestures.
A second, quieter withholding: on `sparse`, `{"kind": "structure", "code":
"continuation.not-enough-substance", "params": {"blocks": 2, "minimum": 8}}` — the
edition gets one page and a stated refusal, not two thin pages.

## Traceability, counted

| snapshot | blocks in lead body | blocks shown | ranges | pictures in source | pictures placed | pictures loaded | findings |
|---|---|---|---|---|---|---|---|
| long-read | 64 | 64 | 2 (0–8, 8–64) | 12 | 12 | 12 | 0 |
| image-heavy | 65 | 65 | 2 (0–8, 8–65) | 10 | 10 | 10 | 0 |
| sparse | 2 | 2 | 1 (0–2) | 0 | 0 | 0 | 0 |

`check_contract` returned `[]` for all three. It refuses: text that is not in the source
(`range.text-not-in-source`), a passage whose length does not match its range, a
duplicated block (`body.duplicated`), an omitted block (`body.omitted`), a picture not in
the source, and a picture count that does not match. Three of the twelve tests assert on
those refusals, so the checker is itself checked.

Printed once, not twice: 47 paragraph blocks in the lead print as 45 inline paragraphs,
because one block is drawn as the pull quote and one as the stat. The plan skips a claimed
block in the body flow; `body.once` is the constraint that says so.

## What rendered it, at which scale

- **Path:** intermediate renderer, `harness-local/paper-surface` (plan → fluid HTML), NOT
  the reader. The reader has no seam for a stance page: `app/composition/stance` is
  imported by nothing outside its own package, and no API or Svelte component reads a
  stance plan. Building a reader seam was out of scope and would have been an
  unapproved architecture decision.
- **Generator:** `harness-local/slice/build.py`. **Captures:**
  `harness-local/slice/shoot-pages.mjs` (headless CDP on :9341, page-element clips).
  **DOM evidence:** `harness-local/slice/probe-dom.mjs` → `out/<snapshot>/dom-<width>.json`.
- **Viewports:** 1440×900 (dpr 2, `mobile 0`) and 390×844 (dpr 2, `mobile 1`). `innerWidth`
  equals `scrollWidth` in all six runs: no horizontal panning.
- **Gate:** `make verify-fast` on the final revision: exit 0 (ruff, pyrefly, import-linter,
  backend and harness fast tests, svelte-check 0 errors / 0 warnings). 12 contract tests.
- **Code size:** `contract.py` 567 lines, `plan.py` 173, `__init__.py` 59 — under the
  700-line ceiling, two responsibilities only.
- **What the type actually is, measured in the browser:**

| snapshot | width | shape | body px | measure (ch, reading page) | reading page height |
|---|---|---|---|---|---|
| long-read | 1440 | A4 paper | 18.56 | 49 | 6287px |
| long-read | 390 | phone paper | 16.87 | 39 | 7085px |
| image-heavy | 1440 | A4 paper | 18.56 | 52 | 8686px |
| image-heavy | 390 | phone paper | 16.87 | 39 | 10122px |

  The phone does not scale a sheet: `paper.css` drops the two-column body below 60rem and
  the phone plan is fetched separately (`plan-phone.json`). 16.87px on the phone is above
  the reading floor; 39 characters per line is a little under the 45–75ch ideal and is
  the honest number, not a target. The front page at 1440 measured 31ch because its first
  paragraph is a one-line disclosure; that number is a property of this material, not of
  the measure.
- **Pictures:** with lazy loading forced by scrolling, 12/12 and 10/10 loaded with real
  intrinsic size. Measured at the top of the page without scrolling, 9 of the 10 page-2
  pictures report 0×0 — a measurement artefact of `loading="lazy"`, recorded so the next
  agent does not read it as a broken image.

## The reference, used correctly

`docs/studies/directions.html` was judged on hierarchy, character and editorial impact,
not pixel parity. This session could not see any image, so **the comparison is a
structural one, and the visual verdict is the owner's**. Where the slice differs from the
Broadside sheet, the causes I believe, in order:

1. **Material.** The frozen lead is a newsletter column with promo and disclosure blocks
   at the top ("Our interviews with…", "Send us tips…"). A broadside spread is built from
   feature copy. Nine copies of one paragraph would look denser than this and mean less.
2. **Grammar (the real gap).** No stance file is consumed by the plan. The type sizes come
   from `paper.css` clamps, not from the ten-step scale, and there is no baseline grid, so
   the vertical rhythm is improvised. F1 exists and is unused here — that is a finding,
   not a defect of this slice.
3. **Renderer.** Fluid CSS with two real columns and no fixed page box. The Broadside sheet
   is a fixed A4 frame; it can place a rule exactly, and it pays for that with 10.5px body.
4. **Selection.** One lead and a held list. No rail, no second feature, no department.
5. **Fonts.** The proxy serif ("Tea Serif"), not the reference's faces.
6. **The reference itself.** Its density is below the reading floor this repo already set.

## Not earned (say it plainly)

1. **The figure heuristic is not earned.** On `long-read` it printed `2023` from a
   parenthetical — a year, not a quantity. On `image-heavy` it printed `12.6 percent` with
   its clause, which is right. One good pick and one bad pick from the same rule means the
   rule is a token matcher, and the contract says so: `figure.number-in-source`, no claim
   of understanding. A figure should require a unit-bearing quantity and refuse
   parentheticals and years, or wait for a stance file to say what a number means here.
2. **Reading order broke once, inside a page.** The pull quote is hoisted to the top of
   page 1 while its source block is the sixth. The block is printed once (the constraint
   holds), but the reader meets it early. A page that moves a block must state the move.
   This is exactly what F2's pins/conflicts were invented for, and the slice shows the
   problem is real rather than hypothetical.
3. **No page-length governance.** Page 1 at 1440 is 1218px tall against a 900px viewport;
   page 2 is 6287px. The break was chosen by block count, not by what fits. The banker
   (F3) was deliberately not built, and this is the cost: an honest break, not a
   considered one.
4. **No visual verdict.** Untested by an eye in this session.

## What the engine must be able to do (the seed of S2)

Not a checklist; four questions the slice could not answer, each of which is a way to fail
the same page:

1. **Move a block and say so.** A page needs to state that a block was displaced, from
   which range, and why — or the contract's partition is not the reader's experience.
   Until then, emphasis devices are only safe where they take the block's place.
2. **Decide what a number is before printing it.** A stance field ("what a figure means in
   this paper: a quantity with a unit, never a year or a label") would settle the `2023`
   case as data. Without it, the engine prints tokens.
3. **Choose the break by what a page can hold, not by minimum blocks.** The engine needs a
   predicate that answers "does this continuation start somewhere a reader would accept",
   and this slice shows it can be wrong in both directions: two thin pages, or a 6287px
   page.
4. **Count what it did not print.** The held page earned its place: the slice is honest
   only because it names the three stories it left out and why. Any later engine that
   forgets the omissions has lost the cheapest form of transparency it had.

The archetypes, the banker and the sequence pass stay unproven by this slice. Nothing here
says they are wrong; it says they are still proposals.

## Reproduce

```bash
# 1. contract, plans, pages (writes under harness-local/slice/out, git-ignored)
PYTHONPATH=backend uv run --project backend python harness-local/slice/build.py \
  long-read sparse image-heavy
# 2. serve harness-local on any free port (9411 here)
python3 -m http.server 9411 --bind 127.0.0.1   # run from harness-local/
# 3. captures and DOM evidence
node harness-local/slice/shoot-pages.mjs "http://127.0.0.1:9411/slice/out/long-read/index.html" \
  1440 900 harness-local/slice/shots/long-read-1440 0
node harness-local/slice/probe-dom.mjs "http://127.0.0.1:9411/slice/out/long-read/index.html" \
  390 harness-local/slice/out/long-read/dom-390.json 1
# 4. the counts
(cd backend && uv run pytest tests/test_composition_intent.py -q)
```
