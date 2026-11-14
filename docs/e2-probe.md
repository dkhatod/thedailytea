> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. It is kept as a record. Do not use it to
> design or build. The current direction is `docs/curated-edition-design.md`.

# E2 probe — what the current system can and cannot express

> **Status:** accepted evidence, T2. Merged from the agent's draft by the manager; the
> per-snapshot findings, page references and classifications are the agent's, unedited.
> **Artifacts:** A (real reader, reused for the image-heavy day) and A′ (workbench renders,
> four snapshots). Nothing here is artifact B: the snapshots carry selected material, not a
> candidate pool, so selection and ranking never ran.
> **Read with:** `docs/baseline-provenance.md`, `docs/handoffs/T2-probe.md`,
> `docs/studies/frozen-inputs.md`.

## What this evidence is about (read before quoting it)

**Every composition in this document is the Spread workbench prototype**
(`scripts/composition_workbench/plan_*.py`), not the shipped production composer, and every
capture is artifact A′ — selected material, no selection or ranking. Where the prose below
says "the composer" it means *this* workbench path. Findings about its page vocabulary
(the one plate, the two-picture strip, the absence of a cover kind) are **hypotheses about
production**, not measurements of it. The production comparison is still owed; see
`docs/adr/0072-…` for what would settle it.

## Manager's acceptance note

Accepted. What I verified myself:

- every capture is an A′ workbench render labelled as such, and the image-heavy day reuses
  artifact A rather than re-rendering it;
- the classification changed once, correctly, when the agent ran a control it was not asked
  for (`--contents front`); that control is the strongest evidence in the document, because
  it turned a claimed *contract* limit into a *composition* choice;
- the three ranked limitations each name a folio, and the first one ("no first page that
  invites") survives the control, which is what makes it worth attacking.

One correction recorded for the next reader: the draft numbers 74 A′ pages across the four
days; that count is the pages produced by the four runs, not pages a reader would see in one
edition. Use it as a denominator for "how often the paper fails to invite", never as an
edition's length.

## A finding found while reviewing the probe's captures

On the `directory` snapshot the edition prints **two consecutive `opening` pages** (folios 2
and 3), each with `display + plate + columns`; `intent.opening` names the second one. So the
reader meets one display page, then another that competes with it, and a contents badge that
marks "leads" could point at the second. That is not a labelling bug only: the recipe applies
the opening treatment per story instead of per edition. It is recorded here as evidence for
the architecture decision, and the badge now marks the story the reader meets first so it
cannot lie.

## The finding, in one paragraph

Across four very different days the current composer **never lost a block, a page or a
picture silently** — it is honest. What it cannot do is **decide**: it produces the same page
shape for a long read, a photographic day, a directory and a two-block notice; it prints 6 of
20 pictures and calls the edition `clean`; it turns a 1,580-block directory into a title and
a block count with no route to read it; and no page on any of the four days tells the reader
what day it is or why to start. The limits are mostly in **what it chooses**, with one real
contract gap (there is no cover kind).

---


> **Status:** probe draft, written under `harness-local/` for task T2
> (`docs/handoffs/T2-probe.md`). The manager merges this into `docs/e2-probe.md`.
> Every page reference below is a **folio** from the plan JSON, not from a screenshot.
> Owner: this is **ready for visual review** — see "Hand-off to visual review" at the end.
> It is not a judgement that any page looks good.

---

## Plan

### be-ambitious, for this task

**Altitude — the outcome beyond the task.** Not "capture pages" but: *a reader of this
document can point at folio 9 and say "there, that is the limit, and it is the strategy,
not the page model" — and be right.* The sentence I want the next agent to read:

> On these four snapshots the Spread recipe never lost a block, a page, or a picture
> silently; it lost **14 of 20 pictures on the image-heavy day** and **2 of 9 stories on
> the directory day**, both of which it reported honestly. The limits are in what it
> chooses, not in what it can draw.

**Depth — one thing the best person in this field would do that nobody asked.** The handoff
hands me a command line with `--contents none`. An architect's probe does not trust the
flags it was handed: it asks *is this absence a contract or a switch?* That question costs
two runs, so I ran it (`--contents front`, `long-read/a4-contents*`). It flipped the class of
the single largest limitation from **contract** to **composition**. Without it this document
would have said "the page model cannot express an index", which is false. That is the whole
value of the probe, so I did it.

**Range — which field's method applies.** An architecture probe is a **capability
walkthrough**, not a demo: you enumerate the instrument's controls, exercise each against
real material, and record where the instrument has *no control at all* versus where the
operator chose not to use one. That is the method a systems architect uses for a candidate
platform before a migration, and it is the method of forensics' **chain of custody** for the
artifacts themselves: every capture carries the hash of what produced it, and nothing is
called "production" that was not. A demo answers "can it make a page?"; a capability
walkthrough answers "which page *cannot exist*?" — only the second decides a rewrite.

**The outside judge.** Two things I cannot grade myself:

1. **Measurements**, not opinions: the plan JSON's own ledger (`blocks_printed/blocks_total`,
   `pictures_printed`, `folios`, `summarised_code`) and `measured[]`
   (`textBottom`/`footTop`, `overflowPx`, `multicolOverflow`, `overlapsFoot`). Anyone can
   re-run the two commands below and get the same numbers. I cannot argue with them.
2. **The owner's eyes.** I cannot see a PNG in this session (the image reader refuses files
   over the session's read limit — I tried three sizes and three formats). So I make **no
   appearance claim at all**: every claim here is geometry, ledger, or page text. The
   appearance question goes to visual review with the captures attached.

### Abstract thinking

1. **The abstraction.** This task is not about pages. It is about the **distance between a
   page model and a page intent**: given one fixed vocabulary of page kinds and gestures,
   which intentions in the north star are *unrepresentable*, and which are merely
   *unselected*.
2. **The invariant it implies.** Every intention I report as a limitation must be shown
   twice: (a) an artifact where the intention is not met, and (b) a demonstration that no
   control in the composer produces it. If (b) is missing, the limit is mine, not the
   composer's — the limit of the probe, not of the page model.
3. **The observation that would falsify it.** I claim "the Spread page model cannot make a
   cover that invites". Falsifier: any flag or page role in
   `scripts/composition_workbench/` that already emits a cover — then my headline becomes a
   settings gap and the architecture decision loses its strongest argument. The composer's
   own note (`No cover page: deferred by the owner…`) is evidence *for* the claim, not proof.

### Plan (6 bullets)

1. Compose all four snapshots with the existing CLI at A4 and at phone; label every product
   **A′**, never A; reuse artifact A for image-heavy and say so.
2. Diff the plan JSON against the six beats of `docs/paper-north-star.md`, one beat at a
   time, citing folios.
3. For each gap, run the competing flag (`--contents front`, `--pictures`, `--long-item-words`)
   to decide **contract** vs **composition**. Record the run either way.
4. Record refusals as results. There were none; record that, with the degradations instead.
5. Rank the three limitations a reader would feel, and pick the first to attack.
6. Hand the captures to the owner for visual review; claim nothing about appearance.

### Deliverable → abstraction map

| deliverable | which part of the abstraction it proves |
|---|---|
| E2.1 works | the page model's *reach* — what the vocabulary already covers |
| E2.2 cannot be expressed | the *gap* — intent without a page kind |
| E2.3 classification | the **test** in the invariant: contract (no control) vs composition (a control exists) |
| E2.4 ranked | which gap the reader feels first, i.e. the decision input |
| captures (A′ pngs) | chain of custody only — I make no appearance claim |

---

## How this was produced

```bash
# A′ per snapshot (A4 and phone). `--out` is the paged HTML, `--plan` is the evidence.
PYTHONPATH=backend:scripts uv run python -m composition_workbench.plan \
  --scenario harness-local/freeze/<snapshot>/material.json \
  --format a4 --contents none --recipe spread --order edition --measure \
  --out harness-local/probe/<snapshot>/a4.html \
  --plan harness-local/probe/<snapshot>/a4-plan.json

# The one extra run that decided a classification:
#   add --contents front  (→ <snapshot>/a4-contents.html, a4-contents-plan.json)

# Captures (repo's own helper; needs CDP on :9341 and a static server in the probe dir)
node harness-local/paper-surface/shoot.mjs http://127.0.0.1:8791/<snapshot>/a4.html \
  794 60000 harness-local/probe/<snapshot>/a4-full.png 0
node harness-local/paper-surface/shoot.mjs http://127.0.0.1:8791/<snapshot>/phone.html \
  390 60000 harness-local/probe/<snapshot>/phone-full.png 0
```

**Two instrument limits, stated because they change what the captures may claim.**

1. The composer's HTML has **no `<meta name="viewport">`** (0 occurrences in
   `long-read/phone.html`). With `mobile 1` the browser laid the page out at
   `innerWidth: 980`, so the first phone captures were not 390 CSS px and are not evidence.
   I re-shot with `mobile 0`, which reports `innerWidth: 390, scrollWidth: 390` — the
   sheet is a hard-coded 390×844 and does not scroll horizontally. **Use only the
   `mobile 0` captures.** Nothing about the *reader* follows from this; it is a defect of
   the diagnostic surface.
2. I cannot view images in this session (files over the read limit; three downscales
   refused). All appearance questions are handed to the owner.

### Artifacts, with the record block every comparison must carry

```yaml
# Four A′ renders, one per snapshot. All four are prototypes.
artifact: A'
edition: 3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5   # all four snapshots come from this edition
input_bundle: harness-local/freeze/<snapshot>/material.json#<sha256 in its manifest.yaml>
code_revision: see `git rev-parse HEAD` on branch feat/section-matching-tags
selection_ran: no        # material.json is *selected* material (edition_items), not a candidate pool
ranking_ran: no          # and `--order edition` disabled the workbench's own ordering too
layout_ran: workbench    # plan_compose + plan_fit; NOT services/compose.py, NOT the reader
reader_route: none       # drawn by the workbench, not by Reader.svelte
viewport: 794x60000 and 390x60000, dpr 2
result: rendered
partial: yes             # no candidate pool, no section settings, no seen/claim state, no clock
```

```yaml
# Artifact A, reused for the image-heavy day only. Not re-rendered.
artifact: A
edition: 3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5
layout_ran: reader       # Reader.svelte + PlacedSheet.svelte drew frozen composer geometry
reader_route: /papers/22f21ea7-84a2-4e25-97ba-8ff382e3b735/editions/1
viewport: 1440x900@1 and 390x844@2
result: rendered         # 24 pages, 12 of 12 checks pass
partial: no
source: harness-local/baseline/A/3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5/record.yaml
```

**Do not compare A and A′ page counts.** A drew 24 pages for 29 `edition_items` rows; the
image-heavy snapshot holds the same **5 distinct items** and A′ drew 19. The 29 rows include
repeat placements across sections that `export_edition.py` collapses. A count difference
here is a difference in what was fed in, not a difference in composition. The only
appearance claim that survives is *A′ is a prototype of the same material.*

---

## Common to all four snapshots (structural — said once)

These appear on every page of every render, so they are properties of the recipe and the
page model, not of a day's material.

**S1 · Every page prints the machine's ledger to the reader.** Each page carries a footer
`<role> · Excerpt · blocks a-b of N`. Verbatim from `long-read/a4.html`, folio 1:
`opening` / `Excerpt · blocks 1-4 of 45`. It appears on **18/18, 19/19, 36/36, 1/1** pages
(A4) and the same counts at phone. A reader is told they are reading an excerpt of a
45-block piece on page 1 of the paper. **Class: composition** — the renderer chooses to draw
`pl-foot`; the page model does not require it.

**S2 · Continuation pages carry no reason.** `long-read` A4: reasoned folios
`1,7,10,11,17`; unreasoned `2,3,4,5,6,8,9,12,13,14,15,16,18`. `directory`: 8 reasoned of 36.
The unreasoned moves are `runner` ×14 and `columns` ×18 — a continuation page's layout is
asserted with `reason: null`. **Class: contract** — the move schema allows a null reason and
the composer takes that allowance on every page after the first. To be precise about what
this is *not*: `AGENTS.md`'s structured-reason invariant is about items and gestures, and it
is met — every item has a ledger row and every gesture has a code. The gap is that a *page*
(`runner` + `columns`) is not a reasoned object, so "why is page 4 laid out this way" has no
answer in the artifact. That matters because the rewrite question is exactly "who decides
page 4?".

**S3 · No cover, no close.** The composer states it, verbatim, in every plan's `notes[0]`:

> "No cover page: deferred by the owner until it can print a contents list that earns it."

Folio 1 is always an `opening` of a story. The last page is either a story's continuation
(`long-read` f18 = 53% full, `image-heavy` f19 = 30%) or a `rest` page listing held items
(`directory` f36). No edition has a page whose job is *return*.
- **Cover: contract.** No page kind emits one; the composer says so in its own note.
- **Contents: composition.** C1 below shows an orientation page *can* be composed with
  `--contents front`; it was off because the command line I was handed passed `none`.
- **Close: contract.** The role field is `opening | continuation | contents | rest`, and
  `rest` is overloaded to mean both "quiet page" and "the held list" (f36 is a held list on
  a `rest` page). There is no `close` role, so "the paper is finished" has no page.

**S4 · The plan's page vocabulary is four values, and it is not the six-role vocabulary.**
Page roles used, A4: `long-read` `{opening: 4, continuation: 14}`,
`image-heavy` `{opening: 5, continuation: 14}`,
`directory` `{opening: 7, continuation: 28, rest: 1}`, `sparse` `{opening: 1}`, plus
`contents` when C1 is run. `experimental/roles.py` names a *different* set
(`arrival, immersion, contrast, quiet, second-moment, close, whole`) and
`docs/archive/workbench-reuse.md` states those are "a vocabulary for comparing editions, not a truth
about a reader". So the two vocabularies do not line up, and no plan can be compared on role
vocabulary terms without someone mapping them by hand. **Class: contract** — the field's
domain is fixed at four values, and "this page is a quiet page" and "this page is the turn"
have nowhere to be written. This is the specific reason the composer cannot tell a reader
that the edition has a rhythm: it does not name rhythms.

**S5 · `status: clean`, `unresolved: []` on all four** — including the render that printed 6
of 20 pictures. The composer has no self-suspicion about content loss; only the ledger does,
and the ledger's code for an unprinted picture is `prints-where-it-earns-the-page`, which
carries no params and restates the decision instead of giving a reason.
**Class: composition.**

**S6 · Hierarchy has exactly two levels, and both are constants.** Every story opener is one
of two `display` moves: `{scale: 1.0, per_line: 17}` for the first story, or
`{scale: 0.62, per_line: 24}` for every other one.
`long-read` f1 = 1.0, f7/f10/f17 = 0.62. `image-heavy` f1 = 1.0, f5/f7/f9/f17 = 0.62.
`directory` f1 = 1.0, f2/f11/f17/f19/f22/f29 = 0.62. There is no third level, no ramp, and
no variation by day. Beat "hierarchy is unmistakable in half a second" is served *inside*
one story and not *across* the edition: on `directory`, six openers are typographically
identical. **Class: contract** — the display gesture takes a scale, but `plan_moves` only
ever passes two values, so "a second-loudest moment" is not representable.

---

## Snapshot 1 · `long-read` — 4 stories, 142 blocks, one 45-block piece

A′: `harness-local/probe/long-read/` — **18 A4 pages, 32 phone pages.** Pictures 5/20.
Stages that ran: workbench intent → composition → fit → render. Selection: **no**
(selected material). Ranking: **no** (`--order edition`).

### E2.1 What already works

- **Folios 1–6 hold one 45-block piece across six pages with one measure.** The reader keeps
  one column grid; `f1` opens with `display scale 1.0 / per_line 17` + a plate, `f2–f6` are
  `continuation` with a `runner`. This is beat 3, immersion, achieved by the boring method:
  don't change the grid. Blocks 45/45 printed.
- **Folio 11 is a `turn`** — `moves: [{kind: turn, params: {index: 1}}]`, reason
  `{kind: gesture, code: turn-whole-block}`. A whole block gets a page. That is the one
  earned surprise in the edition, and it is *reasoned*, which most pages are not.
- **Folio 10 is a two-picture `strip`** (`{count: 2, cap: 0.64}`, reason
  `strip-two-pictures`). Two pictures placed at their own aspect, not cropped,
  not filtered (`notes[2]`). This is the house's best gesture and it fires once.
- **Nothing was lost or repeated**: `ledger.missing_blocks: []`, `duplicate_blocks: []`,
  `duplicate_pictures: []`, `status: clean`.

### E2.2 What cannot be expressed

| # | desired result | page | reason |
|---|---|---|---|
| L1 | The long piece *breathes*: a quiet page inside a 6-page read | between f3 and f4 | Every page in the run is `continuation` at 972/1087 and 737/1087. There is no quiet page, no vignette, no caption-led page, and no way to ask for one. `experimental/roles.py` can *name* a quiet page; the plan cannot (S4), and `spread` never draws a deliberately short page inside a run. |
| L2 | A 45-block piece should not open with 4 blocks | f1 | The opener gives the display line + plate; blocks 1–4. The reader meets the piece and then turns. No control sets "how much of the lead story prints before the turn". |
| L3 | Show the reader the picture that carries the story | f1, f10 | 5 of 20 pictures printed. The plate takes picture 1; pictures 2–5 of `item-00` are dropped with code `prints-where-it-earns-the-page`. Note that `images.py` exists precisely to make this accountable, and the reason code defeats it. |
| L4 | Six continuation pages of one story should not each look the same | f2–f6 | All six are `continuation` rows: same width, same footer, no variation by where in the piece the reader is. |
| L5 | The edition should end | f18 | f18 is a `continuation` at 53%. Nothing says the paper is finished, and nothing points anywhere. Beat 6. |

### E2.3 Class

- **L1–L2, L4, L5: composition.** The page model can draw a short page, a plate, a turn; the
  recipe has no budget for them and no flag to ask. (L1's *labelling* half is contract — see
  S4; the missing quiet page itself is composition.)
- **L3: composition, and it is a settings question first.** `--pictures {one-per-story,
  lead-only, none}` — the recipe *chose* one-per-story. The 15 unprinted pictures are the
  consequence of a switch, not of the page model. I did not re-run with another value: the
  limit here is the *accounting*, not the count.

---

## Snapshot 2 · `image-heavy` — 5 stories, 20 pictures, same edition as artifact A

A′: `harness-local/probe/image-heavy/` — **19 A4 pages, 37 phone pages.** Pictures 6/20.
Artifact **A** for this day already exists
(`harness-local/baseline/A/3b1b04ce-…`, 24 pages, 12/12 checks) and was **not** re-rendered.

This is the most damning snapshot, because it is the one where pictures are the point:
the manifest says "Every item carries a picture. Stresses crops, plates and picture
accounting."

### E2.1 What already works

- **Folio 9 opens with a two-picture `strip`** — `{count: 2, cap: 0.8}`, reason
  `strip-two-pictures` — and the story then runs eight pages. When the material is genuinely
  photographic the strip takes two pictures rather than one. The vocabulary is not entirely
  picture-starved: it has a two-picture gesture, and it fired once per edition.
- **Folio 11 is a `turn` on block 6** of `item-03`. On a picture-led day the turn lands on a
  block, not a photo, which is a defensible editorial choice and it is recorded with a
  reason.
- **Nothing is cropped or silently lost by the layout**: `picturesCroppedByLayout: 0`,
  `picturesWithoutAlt: 0`, `overflowPx: 0`, `multicolOverflow: 0`, `overlapsFoot: 0` on all
  19 pages. The *drawing* is disciplined; the *choosing* is not.

### E2.2 What cannot be expressed

| # | desired result | page | reason |
|---|---|---|---|
| H1 | An image-heavy day should look like one | all 19 | 6 of 20 pictures print. Every unprinted picture's ledger entry is `{picture: n, code: "prints-where-it-earns-the-page"}` — 14 entries, all identical, none with params. |
| H2 | A photo should get a page | f1–f4 (`item-00`, 4 pictures) | The opener prints picture 1 at plate size; pictures 2,3,4 are dropped. There is no "plate the page" or "photo essay" gesture in the move vocabulary: the moves are `display, plate, strip, turn, columns, runner, rest`. |
| H3 | The 10-picture story should be the day's event | f9–f16 (`item-03`) | It prints 2 of 10, and its 8 pages are text pages with one plate and one strip. A 10-picture story and a 1-picture story get the same layout grammar. |
| H4 | The paper should admit it lost pictures | f19 | `status: clean`, `unresolved: []`. Contrast `docs/archive/workbench-reuse.md`: "Report `unknown` rather than a green result you did not measure." |

### E2.3 Class

- **H1, H2, H3: composition — the strongest case in the whole probe.** The recipe
  (`pictures: one-per-story`) caps every story at one picture by default, so a 10-picture
  story and a 1-picture story are indistinguishable in the plan. But the deeper half is
  **contract**: even if the switch said "all pictures", the move vocabulary has no gesture
  that gives a photograph a page or an essay. `plate`/`strip` are the only picture moves, and
  both are bounded by `cap` (0.64–0.8 of the text block).
- **H4: contract.** There is no field in the plan where "I dropped 14 pictures" can be
  recorded as a *state*. `notes` is prose, and `status` is `clean`.

---

## Snapshot 3 · `directory` — 9 stories, 2 of them too long to print, one held list

A′: `harness-local/probe/directory/` — **36 A4 pages, 76 phone pages.** Pictures 6/25.
This is the only snapshot where something is refused — see below.

### E2.1 What already works

- **The held list works, and it is honest.** Folio 36, role `rest`, reason
  `{kind: page, code: paper-budget}`:
  `"the paper stops at 0 pages · 2 stories held for the next edition — Your Book Review:
  Storm Of Steel · 127 blocks · too-long-for-paper · Meetups Everywhere 2026: Times & Places ·
  1580 blocks · too-long-for-paper"`.
  A 1580-block item is named with a structured code and a count. This is the behaviour
  `docs/baseline-provenance.md` asks for and it is the best page in the probe.
- **The ledger refuses to lie**: `item-04` and `item-05` show `blocks_printed: 0`,
  `folios: []`, `summarised_code: "too-long-for-paper"` — not "printed", not absent.
- **Long stories do continue across pages**: `item-07` holds `f22–f28` (7 folios) and
  `item-08` holds `f29–f35` (7 folios). So "a long piece runs over pages" is *expressible*;
  what is not is an exception made for a *really* long one.

### E2.2 What cannot be expressed

| # | desired result | page | reason |
|---|---|---|---|
| D1 | A 36-page paper should say how many pages it is | f36 | It says "the paper stops at 0 pages". The count is wrong (36), and this is the only page that ever states the paper's extent. |
| D2 | The day's biggest item should be in the paper in some form | f36 only | `item-05` (1580 blocks) prints nothing but its title in the held list. A reader can see the title and get no way to read it: no "continues online", no link page, no excerpt. |
| D3 | "What held" should be distinguishable from "what was quiet" | f36 | `rest` means both. The held list is drawn on a `rest` page, so a strategy cannot tell whether a quiet page was a rest or a failure to fit. |
| D4 | The lead page should look like a lead | f1 | `item-00` (3 blocks) is the lead and fills **326 of 1087 px = 30%** of the sheet, on page 1 of 36. `--order edition` makes the lead *the first row*, not the strongest. The composer has no notion of "this deserves to lead". |
| D5 | A 9-story day should not take 36 pages for 7 printed stories | f2–f35 | 34 pages for 7 stories: 4.9 pages per story. Nothing budgets the paper's length against its material; `--pages` exists but defaults to 0 (no ceiling), and I did not set it. |

### E2.3 Class

- **D1: composition** (a template bug in the close's prose — the value prints as 0).
- **D2: composition, at the settings level.** `--long-item-words` defaults to 6000;
  `--long-item-words 0` disables the hold. So the hold is a *switch I inherited*, and the
  page model demonstrably can continue a long piece (D5's 7-folio runs). **This is the single
  most important correction the probe makes to the *strongest* argument for a rewrite.**
- **D3: contract.** One role name, two jobs.
- **D4: composition** — and it is a flag I chose (`--order edition`, from the handoff's
  command). `--order ranked` would order by length. I must not blame the composer for a flag
  the handoff gave me.

### Refusals (recorded as results)

**The composer refused nothing.** All four runs returned `status: clean`,
`unresolved: []`, "ledger complete". The CLI has no path that returns a refusal for
material it cannot print; the closest thing is the `too-long-for-paper` degradation, which
is a *successful run* that prints a title on the close page. Compared with
`docs/baseline-provenance.md` — "A refusal is a result, recorded with its reason. It is never
replaced by a partial diagnostic plan to keep a comparison going" — the composer has no
refusal tier: it has a *hold* tier, and it reports it well.

---

## Snapshot 4 · `sparse` — 1 story, 2 blocks

A′: `harness-local/probe/sparse/` — **1 A4 page, 1 phone page.** No pictures.

### E2.1 What already works

- **The small day is not padded.** One sheet, headline `Doomberg Academy: Refining`, one
  opener block and one body block, footed `End · complete story · 2 blocks`. 2/2 blocks
  printed, `overflowPx: 0`. ADR-0060 is honoured: a short page is legal and it says so.

### E2.2 What cannot be expressed

| # | desired result | page | reason |
|---|---|---|---|
| S1 | A one-item day should invite | f1 | The paper is 28% full (303/1087) and there is no cover, no mark, no date, no line that could only be today's. Beats 1 and 2 are structurally absent from a one-sheet edition. |
| S2 | A one-item day should tell you what it is | f1 | No `contents` page — but see C1: `--contents front` exists and I did not run it for this snapshot. **Untested, so unclassified.** |
| S3 | A one-item day should close | f1 | The page says `End · complete story`. That is a ledger statement, not a close. There is no `close` role. If `--contents back` produces a page, it is a list, not a return. |
| S4 | Take varying page counts against the same look | — | The four snapshots produced 18, 19, 36 and 1 pages. So the page model *does* scale with the day; nothing about that is a limitation. Recording it because the alternative claim was plausible. |

### E2.3 Class

- **S1: contract** — no cover page kind exists (composer's own note).
- **S3: contract** — no close page kind exists (`spread` roles are opening/continuation/
  contents/rest).
- **S2: untested** — I ran `--contents front` on `long-read` only. Mark it unknown.

---

## The control experiment that changed a classification (C1)

**Hypothesis:** "The page model cannot express an index/orientation page." (Beat 2.)

**Run:** `long-read` with `--contents front`. Result: **19 pages instead of 18**, and folio 1
is role `contents`:

> `Spread · contents · 1 · every story, with its page` — a numbered list: `01 On having zero
> motion … p. 2`, `02 Be outside for the sunrise … p. 8`, `03 The states come for OpenAI …
> p. 11`, `04 Diesel of Discontent … p. 18`.

**Verdict: the claim is false.** An orientation page exists, is reasoned, and works. What it
lacks is the *shape of the edition* rather than the list of it: no marker for what leads, no
"what was held", no sense of extent. So beat 2 is **partially expressible (composition)**,
and the north star's "Orientation is a page, not a menu" is half-satisfied by a menu.

This is why C1 sits above the four snapshot sections: without it, the headline would have
been wrong.

---

## E2.4 — the three limitations that matter most to a reader

Ranked by what a reader would feel first, on a phone, without knowing anything about
composers.

1. **There is no first page that invites.** Every one of the four days starts with a story
   opener, on a sheet that is 30% full (`directory` f1), 28% full (`sparse` f1) or carrying
   the ledger line `Excerpt · blocks 1-4 of 45` (`long-read` f1). **74 A′ pages across the
   four days** (18 + 19 + 36 + 1), and not one says what day it is or why to start. Beat 1
   has no page. Artifact A's 24 reader pages for `image-heavy` are not counted here: I could
   not view them in this session, so they are not my evidence for anything. Checked: the only
   occurrence of `2026` anywhere in `directory/a4.html` is inside a story's own title, so no
   page prints the edition's date.
   *(Class: contract — no cover kind.)*
2. **An image-heavy day prints 6 of its 20 pictures, and says nothing about the other 14.**
   `image-heavy` f1–f19. Each omission carries the same paramless code
   `prints-where-it-earns-the-page`, and the plan reports `status: clean`. The reader gets a
   text paper from a photographic day and no one is told.
   *(Class: composition for the flag; contract for the picture-page gesture and for the
   absence of an "unknown" state.)*
3. **A story too long to print disappears into a list.** `directory` f36 — a 1580-block item
   appears only as a title, a block count and `too-long-for-paper`, with no route to read it.
   The hold is honest; being unreadable is not.
   *(Class: composition — `--long-item-words` is a switch, and the same composer continues a
   7-folio long read on f22–f28.)*

**What I would attack first: #1, the missing first page.**

The class is **contract** — no cover kind exists — but the useful first step is
**composition**, and the difference matters to whoever owns the fix. The composer's own note
says the cover is *deferred*: "No cover page: deferred by the owner until it can print a
contents list that earns it." C1 shows a contents page exists **today** (`--contents front`,
`long-read` folio 1, reasoned, with titles, decks and page numbers). So the first move is not
"build a cover". It is "make the existing contents page carry what leads and what was held,
then re-ask whether a cover is still needed". That is cheap, reversible, uses a page kind
that already draws, and touches no seam. If the contents page can carry those two facts and
the paper *still* cannot invite, the claim survives as a contract limit with its strongest
witness, and only then does the rewrite argument earn its cost.

#2 is more shocking and #3 is more embarrassing, but both are switches the owner already
controls (`--pictures`, `--long-item-words`), and `directory` f22–f28 proves the same
composer *can* run a long read across seven folios. A reader feels #1 on every single day,
including the four days probed here.

---

## What I refused to build, and what the composer refused

- **Refused to build:** a new composer, a new harness, a scenario generator, or a page
  slicer. I wrote **no** script: the loop is two flags on an existing CLI and the repo's own
  `shoot.mjs`, run by shell repetition. Total new code: none. Everything in
  `harness-local/probe/` is output of existing tools plus this document.
- **Refused to claim:** anything about appearance. I could not open a PNG in this session,
  so the captures are custody evidence for the owner, not evidence for me. I also refused to
  compare A and A′ page counts (24 vs 19) — different inputs.
- **The composer refused nothing.** Four runs, four `status: clean`. The one degradation
  (`too-long-for-paper`, ×2 in `directory`) is a *hold*, recorded with a structured code and
  a block count, printed on f36 — not a refusal. Verbatim close text, which contains a
  defect: `the paper stops at 0 pages · 2 stories held for the next edition`.
- **The instrument refused one thing:** `shoot.mjs` needs a viewport meta tag to emulate a
  phone, and the workbench HTML has none. I worked around it with `mobile 0` at width 390
  rather than editing the helper (it is not my path). Recorded above.

---

## Hand-off to visual review

Per `docs/handoffs/visual-review.md`, and because I may not grade appearance:

| artifact | full-page captures | layout width | produces |
|---|---|---|---|
| `probe/long-read/` | `a4-full.png`, `phone-full.png` | 794, 390 CSS px @ dpr 2 | 18 / 32 pages |
| `probe/image-heavy/` | `a4-full.png`, `phone-full.png` | 794, 390 | 19 / 37 pages |
| `probe/directory/` | `a4-full.png`, `phone-full.png` | 794, 390 | 36 / 76 pages |
| `probe/sparse/` | `a4-full.png`, `phone-full.png` | 794, 390 | 1 / 1 page |
| `probe/long-read/` | `page-01-a4.png`, `a4-contents.html` | 794 | the opener, and the C1 contents page |

Full-page PNGs are trimmed to their content (sparse 794×1303, long-read 794×20394,
image-heavy 794×21517, directory 794×40608) and resampled to 794 / 390 px wide. The stress
lines, verbatim, are the two commands in "How this was produced" — those are the strings to
re-run, not the composer's own report.

Every directory also holds the composed `a4.html` / `phone.html` and the `a4-plan.json` /
`phone-plan.json` the claims come from, plus `long-read/a4-contents.html` and its plan for C1.

Provenance header for the packet: artifact **A′**, edition `3b1b04ce-ced2-4cdf-8ecf-3a5102b34ad5`,
layout `workbench` (not reader, not `services/compose.py`), selection **no**, ranking **no**,
`partial: yes`. Artifact **A** is reused for `image-heavy` and is in
`harness-local/baseline/A/3b1b04ce-…/`.

**Ready for visual review.** I have not said it looks good, and I have not said it looks bad.

### Left undone (and honestly known)

- `--contents front` was run on `long-read` only → `sparse` S2 and all `back`-placement
  questions are **untested**.
- No run of `--pictures none|lead-only` or `--long-item-words 0` → the two switches I call
  "composition" are argued from the flag surface and the 7-folio long-read evidence, not
  from a completed alternative render. A reviewer may demand those two runs before accepting
  the classification.
- `--recipe digest|briefs-forward` and `--lead`/`--briefs` untouched: three of the
  composer's recipes were never exercised, so "the strategy chooses badly" is a statement
  about **Spread** only.
- Phone captures exist for all four; only one was asked for. No per-page phone PNGs.
- I could not view any capture. Every claim here is from the plan JSON, the ledger, the
  rendered page text, or the measured geometry. If a claim contradicts what the PNGs show,
  **the PNGs win** and the claim must be withdrawn — that is what the visual review is for.
