---
id: TASK-DK0295
title: "Field Notes has broadside's type scale"
owner: "Dhruv Khatod"
branch: ""
base: "f00e82ff60f35372d13d47b9fba17cec4abbfcd5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Each stance's `[type]` scale is derived from **its own** direction sheet. Two stances of the same material differ in
voice — type included — and not only in ink.

## Non-goals

- The surface's rendering path (it reads the tokens correctly; `scripts/slice/stance_tokens.py`).
- The page model's phone reserve (`synthetic` 880/844 and `image-heavy` 846/844 overflow because one scale runs on a
  358px column) — a separate measurement.
- A third stance.

## Definition

**Reading.** `scripts/slice/stance_tokens.py` emits one CSS block per stance, and the tests pin both halves: what must
differ (ink, paper, measure, columns, page kinds, devices) and what must not (a token is a function of its file, not a
constant). **Falsifier 5 — two stances, one plan, visibly different in type — could not be met, and it is the data, not
the code**: `broadside.toml` and `field-notes.toml` carry **byte-identical `[type]` blocks** (10.5 / 13.5 / 15 / 18 / 24 /
30 / 46 / 68 / 104 / 112). So the two voices differ in ink, measure, columns, allowed pages and devices — and share a
type scale.

That matters because Broadside's own thesis is *"type is the picture"*. Two stances that share the picture are one stance
with two colourways.

**Assumptions.** (1) The five directions are the evidence: their type extremes were measured (`104`, `98`, `46`, `40`, `66`,
`13.5`) and they differ per sheet. (2) A type scale is a design decision, so this task proposes from the sheets and asks
before it lands. (3) `typography.py` keeps the step names and the grid; the stance keeps the numbers.

**Ambition.** Goal beyond the goal: a reader could tell which paper they are holding with the colour ignored — the same
test a magazine passes at arm's length.

**Rewritten ask.** Read each direction sheet's own type, write `field-notes`' `[type]` from it, and prove the difference
survives the surface: the same plan drawn under both stances differs in at least three type roles, asserted as computed
values. Keep `broadside` as it is unless a sheet says otherwise.

**Falsifiers.**

1. The two stances' `[type]` blocks differ in at least three roles, each traced to a sheet number in a comment.
2. The surface emits different computed values for those roles under the two stances, asserted.
3. The stance is still a function of its file (a synthetic stance with a changed step produces that step).
4. No page overflow is introduced on A4; the phone reserve question stays named, not fixed.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read the five sheets' type extremes and pick Field Notes' own scale.
2. Write it, with the sheet number beside each value.
3. Assert the three-role difference through the token emitter; report the phone reserve separately.

## Progress
- 2026-11-11 (2): the owner answered **A**, and gave the 58. `[type] title_italic` and `[measure] justify` are read,
  refused when wrong, and drawn: Field Notes renders an italic head over a ragged column, Broadside a roman head
  justified. `feature_px = 58.0` in both, cited to the sheet. The falsifier is restated to the data — face and
  alignment differ, sizes do not — and asserted as computed `font-style`/`text-align`. Two files were over budget
  (381/352, 147/142); both were split, no ceiling raised.
- 2026-11-11: read all five sheets. Sheet 4 fixes three of the ten steps and inherits the other seven from the
  reading scale the study sets for every sheet on purpose. Proposal recorded, numbers **not** landed (a scale is a
  design decision). `field-notes.toml`'s `[type]` now carries the citation for each value; no number moved, and
  `surface/stance.css` regenerates byte-identical.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**The five sheets, read.** `docs/studies/directions-scale.html`: sheet 1 `.bd` 34-47, sheet 2 `.ld` 50-64,
sheet 3 `.sg` 70-73, sheet 4 `.fn` 79-92, sheet 5 `.sp` 94-106; the shared craft rules are lines 20-32.

| sheet | head | body | its own small voice | statistic | pull quote |
|---|---|---|---|---|---|
| 1 Broadside | 104/.86 roman 700 (38) | 15/1.5 (20) | deck 18/1.34 (39), band 24/1.16 (40), placard 10.5 (47) | 58 (30) | 24/1.24 (24) |
| 2 Ledger | 40/1.1 roman (53) | 15 (20) | tables 12.5 mono (55), heads 10 (56), sub 13.5 (54) | 58 (30) | 24 (24) |
| 3 Signal | 98/.86 roman 700 (70) | 13.5/1.5 (73) | — | 120 (72) | 24 (24) |
| **4 Field Notes** | **46/1.04 italic** (86) | **15/1.52 left** (87) | **note 11.5/1.5 italic (90), label 9.5 (91)**, run 10 (84), top 10 (80) | none: this voice prints none | 24 (24) |
| 5 Spread | 66/.92 (98) | 15, 3 columns (102) | caption 10.5 (100), index 12.5 (105) | — | 24 (24) |

**What sheet 4 says, verbatim** (`docs/studies/directions-scale.html`):

- `86: .fn h2{font:italic 400 46px/1.04 …; letter-spacing:-.02em; max-width:18ch}` — the head. Size is Broadside's
  `title` step; the difference is **italic**.
- `87: .fn .body .body{display:block; font-size:15px; line-height:1.52; text-align:left}` — Broadside's body size,
  **ragged**, not justified.
- `90: .fn .note{… font:italic 400 11.5px/1.5 …}` — the margin note, the voice's second register.
- `91: .fn .note b{… font:600 9.5px/1.7 …}` — under the 10.5px floor, so it cannot become a step.
- `84, 80: font:600 10px/1` and `font:600 10px/1.3` — the vertical running head and the top line, also under the floor.
- `111-112: "Same material, same five grammars, rebuilt at the reading scale: 15px body at 1.5, decks at 18px,
  captions at 10.5px, a ten-step scale"` — the study's own statement that the *reading* scale is shared, and that the
  pass exists to lift every sheet to it. The earlier study did have a smaller Field Notes voice —
  `docs/studies/directions.html:65-68`: 42px italic head, 12px body, 10px note — and the reading floor is what
  harmonised it to Broadside's 15px and 46px.

**Finding: the sheets do not give Field Notes a different `[type]` scale.** Three numbers on sheet 4 bear on the ten
steps: 46 for the head, 15 for the body, and 11.5 for the margin note (the only candidate for `brief`). The other seven
steps have no number there at all, and of the three, the head is the size Broadside already uses (46) and the body is
the same 15. The
sheet's difference is a **face** (italic), an **alignment** (left), and the **margin** — none of which `[type]` can
express. That matches ADR-0071 §1: Broadside's personality is *the type*; Field Notes' is *the margin*.

**Landed, on the owner's answer (A): the two facts, not a scale.**

- **A, taken.** Record the finding where the next reader finds it (done: `[type]` in
  `field-notes.toml` now cites sheet 4 line by line, values unchanged). The design fix is in the model, not the toml:
  a `[type]` **face** (`title_italic = true`) and a `[measure]` **justify flag** (`justify = false`, sheet 4 line 87).
  Both are schema changes in `stance_file.py`/`stances.py`, so they are a backend task, not this one.
- **B.** Write the one size sheet 4 can justify: `brief_px = 11.5` (line 90). Legal — caption 10.5 < brief 11.5 < body
  15, line box 17.5px on the grid, `typography.validate_scale` accepts it. It moves three surface roles under one plan
  (`.page-head .running` 13.5 → 11.5, `.note-line`, `.stat .clause`), so falsifier 2 would pass *mechanically* — but it
  is one step shown three times, and the margin note is a device's size, not `brief`'s job ("index items, rail lines").
  It buys 2px, not a voice.

**One line for the owner.** *Field Notes' sheet says 46 italic over 15px left-ragged — the same sizes as Broadside, so
its difference is a face and an alignment, not a scale; give `[type]` a face and `[measure]` a justify flag instead of
spending the voice on 2px.*

**Separate finding, same question, one sheet that does differ.** Every sheet sets its statistic at **58px**
(`directions-scale.html:30: .stat .v{font:700 58px/.84}`), and both stance files say `feature_px = 68`. `68` is
`typography.STUDY_PX`, not a sheet number. `feature_px = 58` is a one-line change with a citation — but it moves
**Broadside**, which this task may not churn, so it is the owner's call, not mine.

**The falsifier, as computed in a browser** (`scripts/slice/tests/stance-dom.mjs`, one plan, 1440px):

| role | broadside | field-notes | differs? |
|---|---|---|---|
| `.region.lead h2.head` `font-style` | `normal` | `italic` | **yes** — the face |
| `.region.lead .body` `text-align` | `justify` | `start` | **yes** — the alignment |
| `.region.lead .body` `data-measure` | `justify` | `ragged` | **yes** — the refusal wins over the floor |
| head `font-size` | 46px | 46px | no |
| body `font-size` / `line-height` | 15px / 22.5px | 15px / 22.5px | no |
| `.stat .value` | 58px / 55px | 58px / 55px | no — one scale, one statistic |

**The emitted sheet** (`surface/stance.css`, field-notes block) — the whole falsifier:

```diff
   --dt-title-px: 46px;
   --dt-title-line: 47.5px;
-  --dt-feature-px: 68px;
-  --dt-feature-line: 65px;
+  --dt-feature-px: 58px;
+  --dt-feature-line: 55px;
   --dt-display-px: 104px;
   --dt-turn-px: 112px;
   --dt-measure-px: 465px;
+  --dt-justify: never;        # broadside: above-floor
   --dt-justify-floor: 230.4px;
+  --dt-title-style: italic;   # broadside: normal
```

**Split rather than raised.** `stance_file.py` 381 -> 316 (budget 352): the typed field readers, including the new
flag reader, are `fields.py`. `stances.py` 147 -> 114 (budget 142): the closed sets (`ARCHETYPES`, `DEVICES`,
`SHORT_EDITION_PAGES`) are `registry.py`. `typography.py` is untouched (389/394): `Measure` keeps the validated facts,
and the face and the alignment stay on the voice, where nothing validates them. No assertion was edited to make the
move pass.

**What changed:** `stance/{fields,registry}.py` (new), `stance/{stances,stance_file,__init__}.py`,
`intent/archetypes.py` (comment), both `data/*.toml`, `docs/paper-stance-build.md`'s file sample, the surface
(`stance_tokens.py`, `slice.css`, `slice.js`), the three slice test modules, and
`backend/tests/test_composition_stance_voice.py` (new).
`scripts/slice/stance_tokens.py --write` regenerates `scripts/slice/surface/stance.css` **byte-identical**.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The two shipped stances declare the same ten type sizes. | `PYTHONPATH=backend uv run python -c "…load_stance(both); print([s.px for s in …])"` -> both lists | 10/10 equal (10.5, 13.5, 15, 18, 24, 30, 46, 68, 104, 112) | equal sizes, not equal voices: ink, measure, columns, pages and devices differ |
| Sheet 4 states three of the ten steps, and two of those are Broadside's own numbers. | `grep -n '^\.fn h2\|^\.fn \.body \.body\|^\.fn \.note' docs/studies/directions-scale.html` -> 86, 87, 90 | 46 (+italic), 15 (+left), 11.5 | the sheet's *face* and *alignment* have no field in the stance model |
| `feature` is 58 in both stances, and the sheet says so. | `docs/studies/directions-scale.html` line 30 -> `58px`; `pytest backend/tests/test_composition_stance_voice.py` | 58.0 in both, line box 55px (22 rows) | the earlier study set its statistic the same way; no sheet says 68 |
| The two stances differ in a face and an alignment, computed, not in a size. | `node --test scripts/slice/tests/stance-dom.mjs` -> `headFace`, `bodyAlign`, and every size | 3 passed: `normal`/`italic`, `justify`/`start`, sizes equal (46/15/18/58/10.5) | a reader cannot see more difference than this; the sheets state no more |
| A wrong flag is refused by name, and a missing one is not defaulted. | `uv run pytest backend/tests/test_composition_stance_voice.py -q` | 8 passed (`bad_value: type.title_italic`, `bad_value: measure.justify`, `missing_key`) | the refusal is per field; a stance with two wrong keys reports the first |
| The move was a move: no assertion changed to fit it. | `git diff -- backend/app/composition/stance/` -> test files absent; `uv run pytest backend/tests/test_composition_stance.py -q` | tests unchanged, 22 passed | the two new modules have no tests of their own beyond the loader's |
| No A4 page overflow is introduced (falsifier 4). | Playwright over `harness-local/slice/out/{synthetic,long-read,sparse,image-heavy}` at 1440px, both stances -> page height vs `min-height` | 0 pages over, before and after (the phone's 880/844 is named, not fixed) | the phone format |
| The statement to the owner (finding, not a number) | this file, "One line for the owner" | 1 sentence | a reader cannot see a face the model cannot say |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none. (`backend/app/composition/` is a `gated` doc trigger: a two-key format extension with no new reason code. An
  ADR for it is owed by a human; this session does not draft one and no code depends on it.)

## Terminal Status
- **Current state:** implemented. Two stances, two voices: same scale, different face and alignment, both drawn and
  both asserted as computed values.
- **Next action:** review, then a PR. No harness gate was run from this session.
- **PR:** none yet.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
