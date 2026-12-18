# ADR-0107: one token sheet is the house style

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: Draft (24 Nov 2026, Craft1b lane, completed by Craft1c for OakNova). The ADR is the
  `gated` doc for the `backend/app/curated/` diff; a human merges it with the code.
- **Date:** 2026-11-24
- **Deciders:** owner (decisions 74, 77, 91 and 95; ADRs 0088, 0101, 0102)
- **Related:** ADR-0088 and its amendments (the curated engine); `evidence/ad/ad-1.md` §system
  (the AD's type and rule table) and §drift D1-D15; `evidence/craft1/{design.md,
  mockup-switch-diff.md, pages-per-day.md, face-proof.md, fit-pendings.md}`;
  `evidence/craft1c/handoff.md`; the briefs `harness-local/inbox/craft1.md`;
  `harness-local/inbox/oaknova.md` "## Craft1 — stage B fixes" and "## OakNova RULINGS
  (real UTC 03:20) on the Craft1c kickoff".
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
- `poster`: the poster cover's stylization as data (owner decision 91; §8 below).
- `motion`: two beats, one curve and stillness as data (owner decision 95; §9 below).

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
the stock); `flow/plan_assemble.py` resolves each as one sRGB step from the page's own type over its own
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
  than the page. An item that fits the page prints (`flow/pour/pour.py`): a widow rule may not burn a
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

### 8. The poster cover is data (decision 91)

The owner chose the mockup's poster over the proposed cover: the masthead sits ON the
photograph's top band, the photo fills the upper part of the page, and a deep dark strip holds
the cast rows and the lead. The stylization is now on the sheet, so every poster day reads the
same, and the values are the mockup's own (`signature.html` `#poster-a4`, read through the
browser by `harness-local/agent-workflow/tools/craft1c/poster.mjs`, not by eye):

| part | value |
| --- | --- |
| `poster.masthead.role` | `masthead` — 88/83, the house masthead, `-1.76` tracking |
| `poster.masthead.ink` | `#ffffff` — light type on the photograph |
| `poster.masthead.contrast_floor` | `4.5` — WCAG AA for large type, measured on the top band |
| `poster.masthead.measure` | `picture.top_band` — the function that supplies the band's numbers |
| `poster.masthead.fallback` | `strip` — the masthead moves onto the strip when the band fails |
| `poster.masthead.veil` | the mockup's four-stop gradient over the photograph |
| `poster.strip.ground` | `#121614` — the mockup's deep stock, **not** the house `#31423a` |
| `poster.strip.ink` / `.rule` | `#efe9db` chalk / `#e0b26a` gold hair on the strip's top edge |
| `poster.strip.type.date` / `.kicker` | `poster-label` — 12/14 caps, 1.2 tracking |
| `poster.strip.type.cast` | `poster-cast` — 19/22 |
| `poster.strip.type.cast_index` | `poster-cast-index` — 12/12 |
| `poster.strip.type.lead` | `poster-lead` — 56/55, `-0.78` tracking |
| `poster.strip.type.deck` / `.byline` | `deck` (18/27) / `folio` (11/11 caps) — the house cells, named |

The strip's ground is an **owner-approved exception to decision 82 for the poster only**: the
owner preferred the mockup's dark strip to a house-green one. It stays legal because the strip
is data with a guard: `Poster._the_strip_is_dark_and_its_type_legible` refuses a sheet whose
strip ink does not clear the poster's floor on its own ground (the strip is `#efe9db` on
`#121614`, 15.1:1), so a pale strip cannot arrive silently.

Four roles are new; where the mockup sets a house role the sheet **names** it (`deck`, `folio`,
`masthead`) instead of restating the cell, and the date line and the kicker are one role because
the mockup sets them identically. The phone cells are the poster's card form (decision 79): the
strip does not print on the phone, so those cells carry the card's own measurements raised to
the phone's read floor (`poster-label` 11/13; `poster-cast-index` 11/13; `poster-lead` 30/32;
`poster-cast` borrows `group`, the card's 17.5/21 row cell).

### 9. Motion is data, and it is restrained (decision 95)

| token | value | why |
| --- | --- | --- |
| `motion.duration.short_ms` | `240` | the reader's `fade` beat: a sheet settling at a focus change |
| `motion.duration.medium_ms` | `480` | the reader's `move` beat: the camera fit and the desk reflow that rides it |
| `motion.easing.standard` | `cubic-bezier(0.32, 0.72, 0, 1)` | one curve: quick to leave, slow to settle |
| `motion.reduced.duration_ms` | `0` | a reader who asked for stillness gets none, never a shorter one |

Two beats and one curve: a third duration is a new decision, and the model refuses it (the
sheet forbids extra fields) as it refuses a non-zero stillness. Both numbers are the beats the
reader already ships (`frontend/src/lib/reader/motion.ts`), and Craft6's `transition: none`
under `prefers-reduced-motion` is the same rule the exported media block states, so the sheet
names the paper's motion rather than inventing a second one. The generated CSS carries
`--motion-duration-short`, `--motion-duration-medium`, `--motion-ease` and a
`@media (prefers-reduced-motion: reduce)` block that zeroes both durations.

### 10. Two oracles retired (feedback)

`docs/mockups/curated-edition/block-heights-static.json` and the page-by-page parity table were
browser measurements of `edition.html`'s **own hand-set CSS** (15/24 body, 24 px rows). The
sheet replaced that authority: the engine now sets its roles (18/27 body, 23 px headings), so
every line and heading block differs by the design's own change, and re-measuring needs
TASK-DK0370a's shoot tool, which is not in this tree. Keeping a superseded oracle as nine
skipped tests is a second source of truth with the light off, so both are **deleted**, with the
reason in the commit: `test_curated_block_heights.py` and the static JSON go; the furniture test
that referenced the JSON reads the sheet's own roles instead.

## What this ADR does not decide

- The poster's **block set and composer path** (`cover-poster-*` in `covers.json`, the place on
  the page) belong to CRAFT2-BUILD (front matter and covers). This ADR puts the poster's
  stylization on the sheet and in the generated CSS, so that lane reads roles instead of
  numbers; it does not add a cover grammar, and the composer prints no poster page today.
- The **top-band measurement** the masthead's guard reads. The sheet states the floor (4.5:1),
  the light ink, the fallback (`strip`) and the name of the measure (`picture.top_band`); the
  measuring function is MEASURE2's (Quality3 lane). One owner per measure, so the sheet stores
  no second copy of how a band is measured.
- The **reader's per-beat motion table** (`frontend/src/lib/reader/motion.ts`: slide 360 ms, zoom
  420 ms, cover beats). The sheet names the two beats the reader already ships as its short and
  medium values; moving that table onto the sheet is that file's owner's change, and no colour
  moves meanwhile because the numbers are equal.
- The cover plate's roles (`cover-lead` 44) are CRAFT2's wiring; the sheet holds the role name in
  `PENDING_ROLES` so it cannot be added before the plate uses it.
- The long read's own standfirst (`longread-standfirst` 20/29, 17/27) is on the sheet and no
  longer pending: ADR-0115 amendment 01 wired it into the type front's opening, and
  `test_curated_tokens.py`'s `WIRED` row pins the block and the sheet.
- Picture fit and crop (D14, CRAFT4), fit slack (D15, CRAFT2/3), and the contents plate's
  two-column rung (unreachable at the 40 px head; CRAFT2 replaces or retires it).

