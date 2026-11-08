# Composition workbench

A local testing framework for edition layouts. It exists so a layout idea can be
**composed, compared, measured and argued with** before it becomes production code.

It answers three questions in one run:

1. What does today's solver do with this material? (`production-solver`)
2. What does a genuinely different page model do with the *same* material?
   (`dispatch`)
3. Did either of them preserve the paper? (structural checks, plus a browser
   measurement of what was actually drawn)

## Quick start

```bash
make workbench                      # compose every experiment on the synthetic corpus
cd frontend && npm run dev          # → http://localhost:5173/workbench
make workbench-test                 # 29 checks, no browser needed
```

The dashboard is a **dev-only route in the app**, and it draws experiment output
with the reader's own components (`PlacedSheet.svelte` via `Reader.svelte`). There
is no second renderer to keep in sync: if a page looks wrong here, it looks wrong
in the paper. `?experiment=<name>` switches experiments.

`make workbench` also prints the raw edition documents it wrote; they are the same
shape the API returns, so any tool that reads a real edition can read them.

`run.py` writes to an ignored directory (`.out/`):

| File | What it is |
|---|---|
| `index.json` | The dashboard's input: scenario facts, one entry per experiment, its checks, decisions and warnings |
| `editions/<name>.edition.json` | One experiment as an edition document, in the shape the reader accepts |
| `art/*.svg` | Synthetic pictures, served by the dev route (the reader loads http(s) only) |
| `run.private.json` | A machine-readable record, so two runs can be diffed |

`--html-fallback` also writes a standalone HTML gallery. It is a diagnostic for
when the app will not start; it is **not** the review surface, because it draws
pages with its own CSS and can disagree with the paper.

Exit code is non-zero when a structural check fails, so a scripted comparison can
gate on it.

## What the checks prove, and what they do not

Proven without a browser:

- every original body block prints exactly once, or is recorded as a deliberate
  omission with the block range it left out;
- page numbers ascend once each from one;
- every experiment names what it does **not** prove, and every printed treatment
  has a renderer;
- two runs of the same scenario produce identical pages.

Reported for every experiment, and shown in the dashboard:

- **page fill** — how many rows of each page the experiment used. A page may end
  within 4 rows of the foot (`page_bounds.STRIP_ROWS`) and the paper's last page
  may end anywhere. Anything else is blank paper, and it is listed page by page.
  A continuation page counts too: the production checker skips those, which is
  how an abandoned story leaves half a sheet and no gate says so.

Proven only in the browser, and reported in the dashboard:

- whether the production renderer can fit each page in the height the experiment
  declared for it. Rows are measured by the composer (`measure.py`), so an
  experiment that over-fills a page overflows in the dashboard instead of looking
  plausible.

Not proven by anything here: that the composition is *good*, that a picture
deserves its space, that the production reader draws the same page, or that the
result is accessible. A good screenshot is not evidence of a good paper, and the
gallery says so on every panel.

## The corpus

`scenarios/*.json` holds committed scenarios. They are fictional, multi-source and
deliberately varied: several mastheads, three sections, long reads, short entries,
a heading-rich story, a quote, a list, a wide plate, a portrait plate, a banner
that must *not* become a plate, and an item with no picture at all.

Start a new one by copying an existing file. Validation is strict on purpose: an
unknown item, a duplicate id, an item no section places, or an unknown block kind
is a broken corpus, and the run stops with the offending path.

## Private material

```bash
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --private-snapshot harness-local/experiments/embeddinggemma/real-results.private.json \
  --out /tmp/workbench-private
```

The snapshot is converted in memory, and the gallery is written with mode 600.
Output goes to an ignored directory (`scripts/composition_workbench/.out/`,
`scripts/composition_workbench/private/`) or to `/tmp`. No edition is written, no
database row is created, and nothing is published. Never commit a converted
scenario or a gallery built from real items.

## The editions: one corpus, three scores

`edition-one`, `edition-two` and `edition-three` are one family. Each is a *score*:
a device, the page it lands on, a rhythm, a ground, and the story it opens with —
every choice carrying a structured reason (`{kind, code, params}`, never prose).

The chooser reads the editions before it. A device that carried either of the last
two is not offered again, and the opening rhythm may not repeat, so the paper
cannot become a one-trick. The three are composed in order and the sequence is
replayed deterministically, so the same corpus gives the same family twice.

The dashboard shows them as a **contact sheet**: three first sheets, side by side,
drawn by the production reader. Open one to read the whole edition.

What the score records but the page cannot yet draw, and why:

| Score field | Drawable? | What it needs |
|---|---|---|
| device, rhythm, opening lead | yes — page shapes and regions | nothing |
| ground, accent, art crop, folio | **no** | a voice field on the frozen edition (the ADR) |
| cover, issue number | **no** | an ornament slot: something that is not an item and still prints |

## Adding an experiment

An experiment is a module in `experiments/` with four things:

```python
NAME = "my-idea"  # stable id used on the command line
LABEL = "…"  # what the owner reads in the gallery
CAVEAT = "…"  # what this does not prove; never empty


def compose(scenario: Scenario) -> ExperimentResult: ...
```

Register it in `experiments/__init__.py`. Return `Segment`s whose
`block_start`/`block_end` are inclusive indices into the item's **original** body
— that is what the fidelity check reads — and use a `layout` the renderer knows,
or teach `render.py` to draw the new one. If a treatment prints only part of a
story, record the rest as an `Omission` rather than letting it disappear.

If your experiment paginates, declare its metric (`metrics.py`) instead of
borrowing the production solver's pixels. Report the drift honestly: the gallery
measures the pages afterwards, and an overflow is a finding, not a failure to hide.

## Relationship to production

- `production-solver` imports `backend/app/composition` and runs the real layout
  solve. It does **not** re-run selection or ranking.
- `dispatch` is an experiment, not a proposal. Its typography, grid, page counts
  and pacing rules live here until an owner-approved ADR moves them into the
  composer.
- Nothing here is imported by `backend/`. The frontend reads `.out/` from disk in a
  dev-only route (`frontend/src/routes/workbench/`), which 404s in a build.

## Tests

```bash
PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q
```

They cover the corpus contract, every registered experiment's fidelity and
determinism, the renderer's refusal of unknown layouts, and the specific claims
the `dispatch` treatments depend on (plate range, bounded entries, alternation).
