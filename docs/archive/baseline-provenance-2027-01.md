# Baseline provenance: which experiment am I running?

> **Status:** method note, January 2027. Written because "run the frozen snapshot through
> the app and the reader" describes two materially different experiments, and the
> difference decides what any comparison can claim.

## The two artifacts

**Historical (retired as direction on 13 November 2026, `docs/archive/curated-edition-design-2026-11.md` §13).** A and B below are the artifacts of the previous composition direction; the record every comparison must carry (§"The record every comparison must carry") is still the contract.

| | **A · Published-edition render** | **B · Full input replay** |
|---|---|---|
| what you do | open an existing published edition and capture what the reader draws | freeze the *inputs* a compose run would have had, then run production composition |
| what it proves | the real reader renders a real frozen edition accurately: pages, order, text, pictures, navigation | selection, ranking, composition and refusal run on known inputs, and their result is reproducible |
| what it cannot prove | it does not rerun selection or show the candidates the composer rejected | it is only valid if the snapshot really contains everything the run reads |
| how to get it | the edition detail route in the app, captured at defined viewports | a frozen input bundle (below) fed through `services/compose.py` |
| typical use | the trustworthy *appearance* baseline | architectural comparison between strategies |

Both are useful. **They must never be labelled the same thing.**

## What a full input replay needs (B)

The compose path reads more than the printed items. A bundle is only a replay if it
freezes:

- the **candidate pool**: items the sections could have taken, with their versions;
- **item versions** with bodies, pictures, aspects and paywall verdicts;
- **section settings**: sources, tags, pages, window, order, empty sentence, overflow;
- **block configuration**: order, presentation, max, width, height, pins;
- **seen state** and **claim state** at the time of the run;
- the **clock** (local date, timezone) and the **edition number**;
- the **code revision** (git sha) and whether the tree was dirty.

If any of these is missing, the run is a **partial replay** and must be named as one.

## What `export_edition.py` actually gives

The since-deleted `scripts/composition_workbench/export_edition.py` exported items from **`edition_items`** —
that is, items **already selected** for a published edition, with the blocks that printed.
It is excellent material for layout and page experiments (A′: *selected material, new
layout*). It is **not** a candidate pool and does not reconstruct the selection context, so
it cannot support claim B.

## The third artifact, and why it keeps being mistaken for the first

**Historical** (same date and reason): A′ is the workbench render; the distinction it records is still worth knowing.

**A′ · Workbench plan render.** The Spread composer in the since-deleted
`scripts/composition_workbench/plan_render.py` drew a complete, measurable, accountable
paper from selected material. Its own title is "Spread composition". It runs the real
layout solve only in the production-solver mode, and never runs production selection or
ranking. It is drawn by the workbench, not the reader.

It is useful evidence about **composition quality on selected material**. It is not the
shipped composer and not the reader, and no comparison may call it either.

## The record every comparison must carry

Copy this block into the report, one per side of the comparison:

```yaml
artifact: A | B | A'            # published render | full replay | workbench plan
edition: <uuid>                  # for A and A'
input_bundle: <path>#<sha256>    # for B
code_revision: <git sha> (+ dirty: yes/no)
selection_ran: yes/no            # B only
ranking_ran: yes/no              # B only
layout_ran: <composer | workbench | none>
reader_route: <route>            # A and A'
viewport: <width>x<height>@<dpr>
result: <rendered | refused: {code, params}>
partial: yes/no                  # true if any input above is missing
```

A refusal is a **result**, recorded with its reason. It is never replaced by a partial
diagnostic plan to keep a comparison going.

## Order of work

1. **A first** — the fastest trustworthy baseline: render one published edition through the
   real reader at A4 and phone, capture it, record the block above. If the reader cannot
   render it, that is the finding.
2. **A′** for composition-quality questions on selected material, labelled as such.
3. **B** only when the architecture decision needs selection and ranking in the comparison
   — and only with a complete bundle, or explicitly as a partial replay.
