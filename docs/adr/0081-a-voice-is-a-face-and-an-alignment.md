# ADR-0081: A voice is a face and an alignment, not a scale

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). The code is `0737708`; `backend/app/composition/` is a **gated**
  doc trigger, so the acceptance and the code land together.
- **Date:** 2026-11-11
- **Deciders:** owner (the design), agent (the sheets and the measurement)
- **Related:** ADR-0071 §1 and §5 (stances, the craft layer); `docs/studies/directions-scale.html`; `TASK-DK0295`;
  `backend/app/composition/stance/{stance_file,fields,registry}.py`

## Context

Two stances existed as data (`broadside.toml`, `field-notes.toml`) and differed in ink, measure, columns, allowed page
kinds and devices. Their `[type]` blocks were **byte-identical** — `10.5 / 13.5 / 15 / 18 / 24 / 30 / 46 / 68 / 104 / 112` —
so a task that asked "do two stances look different?" could not be answered from the data.

The reason is in the study, and it is deliberate: `directions-scale.html` (lines 111–112) — *"same material, same five
grammars, rebuilt at the reading scale: 15px body at 1.5, decks at 18px, captions at 10.5px, a ten-step scale"*. The
reading-floor pass **harmonised** the sheets. An earlier study did have a smaller Field Notes (42px italic head, 12px body),
and the floor is what removed it.

What Field Notes' own sheet does say:

| line | fact |
|---|---|
| 86 | `.fn h2 { font: italic 400 46px/1.04 }` — the **same size** as Broadside's title, in **italic** |
| 87 | `.fn .body { font-size: 15px; text-align: left }` — the **same size**, **ragged** |
| 90 | `.fn .note { font: italic 400 11.5px/1.5 }` — the margin note, which is a device's size, not a step |

So the difference between the two voices is a **face** and an **alignment** (and a margin), none of which a scale can say.
Two stances sharing one scale are one stance with two colourways — and Broadside's own thesis is *"type is the picture"*.

The same reading found a drift: every sheet sets the statistic at **58px** (line 30) while both stances said
`feature_px = 68`, which is `typography.STUDY_PX` — a number no sheet states.

## Decision

1. **`[type]` gains `title_italic`** — a face, not a size. A truthy string is `bad_value`, not italic.
2. **`[measure]` gains `justify`** — `above-floor` (the default) or `never`. Under `never`, the floor is not consulted at
   any width; a 1200px column stays ragged.
3. **The statistic is 58px** in every stance, cited to the sheet line. `feature_px` stays as the scale's own step and is
   no longer used for the statistic.
4. **The harmonised scale is not a defect** and is not un-harmonised: the five directions are one reading scale by design.
   A stance that wants a different scale may have one, but it must cite a sheet.

Both new keys belong to the **voice** (`stance_file`), not to `Measure` in `typography.py`: nothing validates them there,
and `measure_errors` refuses floors and character counts, not faces.

## Consequences

- **A stance is now distinguishable with the colour ignored.** Measured on one plan at 1440px: Field Notes renders an
  italic head over `text-align: start` (and `data-measure="ragged"` even at 1200px), Broadside a roman head justified —
  with **identical** `46 / 15 / 18` sizes on both. That is the claim a magazine has to pass at arm's length.
- **`synthetic` at 390px no longer overflows** (the 58 correction removed 10px from a line that was 880 of 844). Only
  `image-heavy`/390 under Broadside (846/844) remains, which is the phone-reserve task, not this one.
- **The stance sheet is generated, not written**: `scripts/slice/stance_tokens.py` emits `surface/stance.css` from the
  TOMLs, and a stale sheet refuses (`surface/stance.css is stale`) rather than drifting.
- **The five-direction study keeps its harmonised scale**, and the earlier, un-harmonised Field Notes survives only as a
  comment in `field-notes.toml` — the record of a decision, not a competing number.
