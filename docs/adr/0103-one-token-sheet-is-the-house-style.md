# ADR-0103: one token sheet is the house style

- **Status:** Draft (24 Nov 2026, Craft1b lane for OakNova). The ADR is the `gated` doc for the
  `backend/app/curated/` diff; a human merges it with the code.
- **Date:** 2026-11-24
- **Deciders:** owner (decisions 74 and 77; ADRs 0088, 0101, 0102)
- **Related:** ADR-0088 and its amendments (the curated engine); `evidence/ad/ad-1.md` §system
  (the AD's type and rule table) and §drift D1-D15; `evidence/craft1/{design.md,
  mockup-switch-diff.md, pages-per-day.md, face-proof.md, fit-pendings.md}`; the brief
  `harness-local/inbox/craft1.md`; `harness-local/inbox/oaknova.md` "## Craft1 — stage B fixes".
- **Doc tier:** `gated` (`harness/harness.toml:103-106`).

## Context

The mockups (`docs/mockups/curated-edition/*.html`) and the engine
(`backend/app/curated/styles/magazine/*.json`, `contracts/style.py`, the frontend's
`page-plan.ts`) kept **separate** values for the same type roles, rules and colours. The AD
scored every page type 2-4/10 and found fifteen measured drifts (D1-D15): two mastheads, a
phone set at 75 % of A4 by a factor, three competing golds, five rule strengths, and rows that
never took the frame's scale at all.

Owner decision 74: the AD system **is** the house style, the mockup's own value wins, and ONE
`tokens.json` feeds both the mockups and the engine. Decision 77 allows the two bolder moves the
AD asked for (a 40 px contents head, an 18/27 News body) even though no mockup sets them.

## Decision

### 1. The sheet

`backend/app/curated/styles/magazine/tokens.json` is the only place a house value lives:

- `type`: one entry per role — the cut, an `a4` cell (`size_px`, `line_px`, optional
  `tracking_px`) and a `phone` cell that is either its own cell or `{"as": "<role>"}`. A phone is
  **not** a scaled A4: the named borrow says so in data, and a borrow loop is a load error.
- `grid`: one entry per frame — the page, its four margins, columns, gutter, line, the folio's
  distance from the foot, and the four page insets.
- `rule`: the three tones as a share of the page's own type — hair 14 %, mid 24 %, head 62 %.
- `space`: the four spacing values and the two floors, `read_floor_px 11` and
  `furniture_floor_px 10.5` (Q3: furniture is located, not read).
- `colour`: the house paper/ink/chalk/stock, the gold pair (`lit #e0b26a`, `deep #876223`), the
  Daylight pair, the colour option's three grounds and every Look's palette.
- `export`: the generated file's name.

### 2. The loader

`backend/app/curated/contracts/tokens.py` is the only reader. `TokenSheet.load` validates the
sheet against a strict model; `resolve` replaces a whole-string `"{type.body.a4.size_px}"`
reference and raises `TokenError` **with the path** when it names nothing — never a default.
`apply` injects the type roles, each frame's geometry and its per-device role table, the
spacing, the two floors and the rule shares into the merged style document, and **refuses** a
fragment that states an injected key. `styles/__init__.py` calls it once, after the fragments
merge, so a test and the engine load a style the same way.

### 3. The exporter and the sync check

`scripts/export_tokens.py` writes `docs/mockups/curated-edition/tokens.generated.css` from the
sheet (deterministic: sorted, no timestamp, LF) and `--check` compares the committed file byte
for byte. `backend/tests/test_curated_tokens.py` runs the export in memory, refuses a mockup
whose own `:root` declares a value the generated file owns, names every record mockup and its
reason, refuses a colour literal in a style fragment, and fails when a lane's `PENDING` role is
wired (or a role another lane owns appears). The mockups read `var(--…)` and nothing else; the
generated file also states the mockups' own names (`--accent`, `--rule`, `--display`, …) so the
switch moved **no size**.

### 4. The rule tones are data (D12)

`Tone` gains `hair`, `mid`, `head`; `Palette` gains the six slots (each tone on the sheet and on
the stock); `flow/plan.py` resolves each as one sRGB step from the page's own type over its own
ground; `Page.svelte` picks the ground's slot and `Primitive.svelte` draws it unchanged. A
mockup's ground override is one pair of declarations (`--type`/`--ground`), not a tone.

### 5. The phone sets its own cells (D1, D8-D11)

`TypeScale` is no longer a pair of factors: it is the frame's role table (`roles`), with
`spec(role, base)` answering the frame's cell or the style's, and `scaled(step)` for the lead
head's bounded fit. An empty table is A4. `Frame` gains `folio_bottom_px` (34 / 18), so the
folio's distance from the foot is the grid's, not a constant in `furniture/head.py`. A
half-pixel type size is real (`TypePx`), and the composer keeps it: Python's banker's round was
printing the 10.5 px label at 10 and putting furniture under its floor.

### 6. Two pour fixes the larger type exposed

- A keep-with **chain** longer than the column used to burn a page and record
  `fit.item_taller_than_page` for an item far shorter than the page. The first item now prints
  alone when it fits the column and must keep company (`flow/columns.py`); an item taller than
  the column, and a line's widow need, are still left to the pour.
- The pour's last resort now records "taller than the page" only when the item **is** taller
  than the page. An item that fits the page prints (`flow/pour.py`): a widow rule may not burn a
  page, and the reason must be true.

### 7. Compatibility

The shape changes are **additive**: `TypeScale.roles` defaults to `{}` (which is A4 and the old
behaviour), `Frame.folio_bottom_px` defaults to 34, `Tokens.rule` defaults to `{}` (the reader
keeps the ink), the new `Palette` slots are optional. A stored page plan still validates, and the
style's `schema_version` stays `3`. The style **data** dropped its `types` and `tokens` blocks
and each frame's geometry: those values live on the sheet and nowhere else.

## Consequences

- A value is changed in one place, and the mockups, the engine and the reader follow it in the
  same commit. `make verify-fast` fails on a stale export or a mockup's second copy.
- The paper's type grew to the reference: the News body 15/24 -> 18/27, the contents head
  26/28 -> 40/40, the phone body 14/22 -> 17/27 (a cell, not a factor), the label 19 px line ->
  12/14 caps, the folio 15 -> 11. `evidence/craft1/pages-per-day.md` is the measured cost: the
  phone gains 1-21 pages (accepted, decision logged); no day prints fewer items.
- Records keep their own `:root` by name (`tests/test_curated_tokens.py` lists each reason), and
  a print sheet's `@media print` palette is the printer's ground, exempt by name.
- The AD's table is data (`docs/mockups/curated-edition/ad-system.json`), so a later lane can
  test a role against the AD's number as well as the mockup's.

## What this ADR does not decide

- The cover plate's roles (`cover-lead` 44) are CRAFT2's wiring; the sheet holds the role name in
  `PENDING_ROLES` so it cannot be added before the plate uses it.
- The long read's own standfirst (`longread-standfirst` 20/29, 17/27) is on the sheet and no
  block prints it yet; `PENDING_WIRING` fails the moment one does.
- Picture fit and crop (D14, CRAFT4), fit slack (D15, CRAFT2/3), and the contents plate's
  two-column rung (unreachable at the 40 px head; CRAFT2 replaces or retires it).
- `block-heights-static.json` and the parity table were measured from `edition.html`'s own
  hand-set CSS; both are marked superseded in their tests, and re-measuring needs
  TASK-DK0370a's shoot tool, which is not in this tree.
