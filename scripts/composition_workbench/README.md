# Composition workbench

A local testing framework for edition layouts. It exists so a layout idea can be
**composed, compared, measured and argued with** before it becomes production code.

It answers three questions in one run:

1. What does today's solver do with this material? (`production-solver`)
2. What does a genuinely different page model do with the *same* material?
   (`dispatch`)
3. Did either of them preserve the paper? (structural checks, plus a browser
   measurement of what was actually drawn)

## The edition's voice

`experimental/voice.py` reads the material and decides what kind of paper to print:
three or more kinds of material → **expressive**; large pictures over 30% of the issue
→ **picture-led**; a read longer than a sheet → **book-quiet**; otherwise the house
voice. A loud issue needs both large pictures and a long read, and then exactly one
axis bends — the look's picture weight, never its palette, events or devices. Each
move carries a `{kind, code, params}` reason, and every code is declared in
`experimental/terms.py`, which is the vocabulary the wall, the packet and an
interface read.

Evidence proposes; the paper disposes. The chosen look is composed, judged and
compared with the other candidates, and the soundest paper prints. When the
material's voice loses, the edition records `voice-did-not-print` so the
disagreement is visible instead of hidden in a palette. On the current corpora the
picture voice does not yet pay for itself — harbour asks for picture-led and prints
the house voice at 93% fill — which is the measurement the gesture rung needs.

Measured on `paper-7`, browser probe at 1280 px (`--probe`):

| corpus | pages | fill | air per page | clips |
|---|---|---|---|---|
| harbour | 8 | 93% | 3.6 rows | page 3 rail 2.3 rows, page 6 0.8 rows |
| mixed kinds | 5 | 92% | 3.4 rows | none |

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

### Freeze the input before you report on it

A path is not evidence: `harness-local/corpus/real-latest.json` was replaced by a
one-story export while an image trace was being written up, and the trace could not
be repeated. Freeze first, then report the hash:

```bash
PYTHONPATH=backend uv run python -m composition_workbench.freeze \
  --snapshot harness-local/experiments/embeddinggemma/real-results.private.json \
  --out harness-local/corpus --name ten-story --profile editorial-calm
```

That writes `ten-story.scenario.json` (mode 600, `origin: private`, so the gallery
labels it) and `ten-story.manifest.json`: the source hash, the frozen scenario's
hash, the converter and `model.py` hashes, the git revision and whether the tree
was dirty, the profiles, the Python version. A dirty tree also writes
`ten-story.worktree.patch` (the tracked changes) and
`ten-story.untracked.tar.gz` (the files `git diff` never carries), each with its
hash in the manifest — base commit plus those two files is the run, so the report
does not have to narrow its claim. All four stay in the ignored directory, mode
600. Run the frozen file by path, and quote its hash in the report:

```bash
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --scenario harness-local/corpus/ten-story.scenario.json --out scripts/composition_workbench/.out
```

### Two production controls, two claims

`production-default` passes the solver's own policy, so a section that cannot fit
its material makes it refuse the paper — which is today's production outcome on
that corpus. `production-solver` passes `allow_ceiling_loss=True` and keeps going,
recording the cuts it made. The second is a **diagnostic partial plan**: its page
count and its cuts are the study's, not evidence that production would publish
them. Report them together or not at all; a forced partial paper alone reads as a
composer that can print when it cannot.

### A visual study: pages first, numbers after

Compose the candidates on one frozen scenario, then open the dev route per
`?experiment=<name>` and capture consecutive sheets at full size:

```bash
node harness-local/tmp/shot.mjs http://127.0.0.1:9333 harness-local/review/calm calm 4
```

`shot.mjs` clips `Page.captureScreenshot` to each `[data-page]` box: a full-page
shot of a 77-page paper is taller than Chrome will render. It picks whichever page
target holds the paper, so several open tabs are safe. Then read the metrics to
explain what the pages show — page count, story pages, the longest run of one
story with no companion, picture pages, short pages, blank rows, over-full pages —
never to choose the paper.

### Reconcile pictures by identity, not by total

`images.py` builds one row per picture — source block, planned page, the drawing
the emitter asked for, and the page the reader painted it on — and compares them:

```bash
PYTHONPATH=backend uv run python -m composition_workbench.images \
  --scenario harness-local/corpus/ten-story.scenario.json \
  --edition scripts/composition_workbench/.out/editions/editorial-calm.edition.json \
  --reader harness-local/tmp/reader.json
```

`reader.json` is the capture below. Each picture is classed `plate`, `figure`,
`inline`, `suppressed` (a second copy of a picture the plate already printed),
`omitted` (the edition records the cut) or `unprinted` (reserved rows and no
drawing, with no record of why — always a defect), and carries
`asset: photograph | divider | missing`. Two equal totals can hide a moved
picture, a duplicate, and a hole: only identity and page show it.

Three rules keep the comparison from turning a defect green:

- **Matching is by identity — host, path and query.** Two pictures can share one
  path (`?url=a`, `?url=b`); a filename key would swap them between pages and
  report a match. The reader's proxy spellings (`/workbench/art/…`, an image CDN
  whose last path segment is the encoded source URL) are unwrapped first.
- **A file-name fallback is allowed only while the name is unique on both
  sides.** A name that maps to two identities is reported as `ambiguous` and
  matches nothing.
- **Suppression has to be earned.** A later part that says the cover prints as a
  plate is only `suppressed` if some part actually drew that plate. A story whose
  part 1 refused the plate and whose part 2 still claims one is `unprinted`: the
  cover prints nowhere.

Capture the evidence from the real reader (the dev route, headless is fine):

```js
// inside the workbench page
const paper = document.querySelectorAll("div.paper")[0];
const pages = {}, broken = [];
for (const page of paper.querySelectorAll("[data-page]")) {
  const images = [...page.querySelectorAll("img")];
  pages[page.dataset.page] = images.map((i) => i.src);
  broken.push(...images.filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.src));
}
```

Validate the camera itself with `scenarios/camera-three-pages.json`: three pages,
one distinct picture each. The capture must report exactly one picture per page,
and page `N`'s picture must be the one its name says. If that holds, a page
attribution error is the composer's or the reader's, not the instrument's.

## Experimental visual voices

Run `PYTHONPATH=backend uv run python scripts/composition_workbench/run.py --visual-study`
to write `.out/visual-study.private.html`. Open it from a local server, for example
`python3 -m http.server 8766 --bind 127.0.0.1 --directory scripts/composition_workbench/.out`.
The file may contain private content if the input is private; do not publish it.

This separate experimental view applies three fixed visual voices to the existing
three scored edition results and groups consecutive brief placements. It reflows
content and lets pages grow; it does not preserve measured rectangles or prove
production-reader fidelity, page fit, or editorial quality. Use the existing
production workbench to inspect measured placements and omissions. The voices are
assigned by edition order, not inferred from content. The current synthetic art
is abstract, not evidence of image-led photographic design.

## Three artist studies

Run `PYTHONPATH=backend uv run python scripts/composition_workbench/run.py --artist-studies`
to write `.out/artist-studies.private.html`. This separate view builds three
unpaginated compositions directly from the scenario in authored item order:
the paired impression, the printed interruption, and the visual passage. A
missing opening image becomes a text-led opening; no image promotes another
story. The same source material appears in each direction.

These are experimental visual compositions, **not measured workbench pages**
or production-reader output. They do not prove page fit, pagination, image
quality, accessibility, or a content-derived theme. The fixed directions are
artistic alternatives, not an edition-identity selection algorithm. As with
the other local galleries, do not publish output containing private material.

For page-by-page geometry probes, run the workbench with `--experiment
artist-paired --experiment artist-ink --experiment artist-passage` and open each
in the `/workbench` dashboard. These use the production layout stage's measured
placements and the reader's own page components. They vary block spans, not
colors or typography: the desired ink fields, visual pairing and edition-wide
voice are **not yet represented**. The probes therefore test page geometry,
not fidelity to the art studies. Browser overflow checks report fit separately.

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

## Procedural editorial candidates (TASK-DK0200)

```sh
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --experiment editorial-calm --experiment editorial-balanced \
  --experiment editorial-dense
# Open http://localhost:5173/workbench
```

These three profiles trial measured eight/four, seven/five and full-width regions
using the existing shape paginator. The first page also considers a split with
no brief band. Each chosen page records a structured `layout/candidate_score`
reason in `metrics.page_choices`, including every offered candidate's measured
occupancy, structural attention proxies, score and profile weights. The
workbench shows a shorter decision summary. These weights are experimental—not
learned, calibrated or evidence of artistic quality or reader attention. A
profile can legitimately select the same geometry as another profile.

A subheading is not the last block of a part. The measured span includes its
actual clearance. Candidates that truncate a brief are rejected; a brief that
cannot render completely even at full width (including a list) is promoted to a
story. A candidate set that cannot safely place the next source unit refuses the
edition rather than returning clipped or partial content. Sections start on fresh
pages in this experiment. The inherited story/brief queues can still reorder
items within a section; do not treat the results as an approved flow contract.

The workbench uses the production reader's existing visual capabilities. It
**cannot** render the paired image/title opening or the edition-wide artistic
voice in the liked studies. Browser fit does not prove a good composition,
correct reading experience or accessibility. Compare complete editions: the
current fictional example still produces noticeably underfilled sheets, which
means the owner’s density goal is not solved. The image-free comparison removes
images from the same fictional material; it is not an independent corpus.

## Experimental plan comparison (TASK-DK0200)

```sh
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --experiment editorial-calm --plan-comparison
# serve .out/plans/index.html over loopback HTTP, not file://
```

This is the art-direction laboratory. It is separate from the measured workbench
and is not the production reader.

**One plan, one measurer, one drawing.** `experimental/plan.py` holds the page
plan: pages, devices, regions, source block ranges, a type-ladder step per region
and the drawing tokens. `experimental/measure.py` wraps the production `Measurer`
and exports the ladder and type constants the drawing uses, so the drawn page and
the planned rows agree by construction. `experimental/draw.py` is the only
drawing. `experimental/verify.py` checks coverage, overlap, stranded subheadings,
continuation order and clipped briefs. `experimental/select.py` chooses a device
per page from four devices, with constraints first and preferences second.
`experimental/target.py` is a hand-made target written in the same plan format.

**Hierarchy is measured, not styled.** The experimental ladder has six steps:
`display` 54, `lead` 38, `feature` 30, `story` 22, `brief` 17, `rail` 13. A device
asks for the largest step whose headline fits both the line budget and the room
the page offers, so a short title holds the display step and a long title on a
tight page steps down. The measurer charges the step it was given, so a bigger
headline really costs the rows it prints.

**Events cost rows.** A drop cap and a pull quote are typographic events, not
decoration: `experimental/events.py` decides which event a region earns and what it
costs, `experimental/fitting.py` pays for it before it fits the blocks, and the
drawing prints exactly that. A lead opens with a drop cap; a story above brief rank
earns one pull quote when its opening paragraph holds a sentence long enough to
carry it, and the quote must appear in the story's own text. A page carries one
event at most, so no page competes with itself.

**A picture can hold a column.** The `picture-column` device gives the plate four
columns of its own with its caption beneath, and the story runs beside it in the
other eight. The plate is charged as picture rows plus caption rows, so a caption
is never free furniture. When the story ends before the picture does, the page
keeps the picture's depth as white space.

**Artists design, designers compose.** Two registries, both data:

- An **artist** is a look file in `looks/`: inks, weights, and the devices and
  events that hand allows (`intent` says what it is after). It decides what a page
  may look like, never how the paper is built.
- A **designer** is a stance in `experimental/designers.py`: what one more page
  costs, and whether a department may start on a sheet another department ended
  short of.
- `experimental/studio.py` runs every artist against every designer into a
  contact sheet — one judged cell per edition — so a choice is made by comparing
  numbers, not opinions.

**The judge is outside both.** `experimental/judge.py` reads a finished plan and
answers the brief as named checks: coverage, structure, stranded headings,
continuations under new stories, fill (over the pages that must be full), worst
gap, fallbacks, and drift. Drift is `unknown` until the browser probe runs; the
plan's own rows are not proof of the drawn page.

**A department may share a sheet.** `docs/paper-page-design.md` (ADR-0018) says a
section that ends a sheet short shares it with the next, which starts below it
under a two-row department label. `experimental/search.py` can therefore end a
page early *because* it can see the opening that fills the foot, and
`devices.department_tail` composes that opening. The opening page stands alone: a
front page is one department.

**Real material comes through one read-only exporter.**
`export_edition.py` reads a composed edition from the database and writes a
scenario into `harness-local*/corpus/` (never git). It selects only; the file is
the only copy and it keeps the database's own payload shapes. Item types map to
workbench kinds (`video` and `audio` included, with `duration_s`). A production
edition places a long item once per printed part; the export keeps it whole,
because the planner does its own splitting.

**A page of continuations is a device.** `catch-up` prints the rest of two or
three stories stacked at the full measure: `docs/paper-page-design.md` says a
continuation takes the full page width, so a continuation can never take half a
band.

**A body picture is capped at fourteen rows.** Without the cap a real long read's
hero image costs twenty-six rows, the page before it closes short and the page
after it holds one picture. Planned and drawn from the same number.

**Media prints as a panel.** `media-panel` prints video or audio as one unit: a
header that states how many of how many (`VIDEO · 3 of 4`), a tile per item with
its duration, and no per-item text — `docs/paper-page-design.md` rules 8 and 9.
The page under the tiles carries the paper's own material, never an empty band.
`scenarios/media-issue.json` is the fixture: synthetic, shaped after the
production envelope (`kind: video|audio`, `duration_s`), because the database has
no media items yet. A department that opens with media never starts at the foot
of the sheet before it: a video printed as prose loses the tile and the count.

**A picture-heavy story gets a band.** `photo-band` gives the first pictures a row
of their own — three across, each with the paragraph that follows as its caption —
and the text continues underneath. It prints a contiguous run of blocks, so
coverage holds.

**Text furniture the doc requires now exists.** A part that continues prints
`continued on page N` and pays one row for it; if it cannot afford the row it
prints no line rather than losing copy. Reading order is DOM order: regions are
sorted top-to-bottom then left-to-right, so the page is also its own keyboard
order. A panel header is furniture too (`Label(kind="panel")`), not a fake region.

**Panels print material as units.** `picture-panel` prints a picture story as
tiles with a count header; `chart-panel` draws a data report's own figures as
bars. Both print the item whole, so coverage holds, and both are measured by the
same measurer as the text.

**The edition is planned, not the page.** `experimental/search.py` runs a beam
search over *page sequences*: a state is the material still to print, a move is one
page, and the cost is what the sequence wastes plus what the look says each page is
worth. Each section offers its best few sequences and `select.compose` picks one per
section, so the variety rule stays honest at the joins. The search also compares the
same page with and without its typographic events, because keeping a pull quote
should cost a decision and not happen by accident.

**The catalogue is data.** An item declares a `kind`. `experimental/kinds.py` says
what that kind may contain, which devices may print it and which events it may
carry. `experimental/devices.py` is a registry of `Device` records — name, label,
compose function, layouts — and the drawing refuses a layout it does not know.
`experimental/events.py` is a registry of `EventSpec` records with an order and a
proposal function, so a fourth event is one function and one row, not a new branch.
When no curated device can print a kind, `devices.fallback` prints the story plainly
and the edition records `{kind: planner, code: no-device-for-kind}`.

**Two corpora.** `scenarios/harbour-issue.json` is the storey-driven issue with a
hand-made target. `scenarios/mixed-kinds.json` is the extensibility test: one
picture story, two data reports, a listing and ordinary articles, planned with no
target. Run the comparison against either:

```sh
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --scenario mixed-kinds --plan-comparison --out /tmp/mixed
```

**Art direction that costs no rows.** A plate may `bleed` into the paper's margin,
and a first page sets a vertical credit (`margin_note`) in its outer margin. Both
are drawing facts with no measured height, so the drift probe stays exact.

**The look is a file.** `looks/*.toml` holds the palette, the weights and the
enabled devices and events. Each file is one tab in the showcase, so a curated look
is compared, not argued. An empty list means "switch it off", which is how the
fallback is tested.

**A page has a role, and the role is earned.** `experimental/roles.py` holds six
roles — `arrival`, `immersion`, `contrast`, `quiet`, `second-moment`, `close` — and
each one is claimed only if the material supports it. The composer records the
reason in the same `{kind, code, params}` shape as every other decision, and pays a
cost for repeating the previous page's role, because a run of pages that do the same
job is monotony the search should break. A thin corpus is not blamed for monotony
it could not avoid: the sequence check only demands a picture gesture when the
edition printed material of a visual kind.

**The proof sheet is the artist's wall.** `experimental/proof.py` renders each
finished edition twice — its fullest page and its emptiest, large — and draws the
plan's own geometry beside them: inked cells are printed, hatched cells are paper
unused. A number says 85% of cells; the hatch says *which* 15% is missing, and a
column band looks like what it is. `PYTHONPATH=backend:scripts uv run python -m
composition_workbench.experimental.proof --out .out/proof`, then serve that
directory over loopback.

**The strip shows the rhythm.** Each card carries the edition in page order, one
small diagram per page with the role it earned, so a run of quiet pages is visible
as a run. The card's verdicts are split: `safety` (the automated checks), `intent`
(the roles and the sequence note), and `taste` (your keep/watch/kill). No single
pass/fail stands in for a judgement of taste.

**A run of the same role is a note, not a failure.** A long essay legitimately
runs quiet for four pages, and failing it would punish the honest case. The judge
fails structure — arrival first, close last, a one-page edition as `whole` — and
prints rhythm as a note on the wall. `roles.sequence_problems` says which one a
page broke.

**A one-page edition is a `whole` page.** A two-block notice that opened at
display size cost eighteen rows for its title and pushed one paragraph onto a page
of its own, seven rows short. The opening now takes the largest ladder step that
prints the item whole, a single-item edition sets at the full measure instead of
leaving a phantom rail, and the role vocabulary has `whole` for the page that must
welcome and conclude at once. Fill and cells are **not graded** for a one-page
edition: the wall prints a dash, never 100%.

**A look curates; it does not make a kind unprintable.** When the look's device
list cannot print the head story's kind, the search widens to the devices the kind
allows, records `look-too-narrow` naming the look, the kind and the device, and
pays `weights.look_narrow` so any valid page from the look's own list still wins.
A tabloid that never names the media panel prints a lone video as a panel instead
of a last-resort page.

**A timetable is not a statistic.** `experimental/figures.py` refuses a numeral
inside a clock reading and a numeral with a leading zero, so a ferry notice cannot
print `07` as a number panel. A figure is a quantity the story argues with.

**The plan is a claim. The browser is the check.** `experimental/probe.py` loads the
drawn pages in Chrome and reads three numbers per region: the rows the plan
reserved, the rows the box occupies, and the rows the content actually uses. The
difference between the last two is *air inside a reserved box* — the answer to "why
is there a big gap between two blocks" — and content past the box is *clipping*, the
text a reader cannot see. Two measurement errors were found the same afternoon, both in the
probe rather than the paper: it read `--leading` from the wrong element (the 15px
fallback) and it added a paragraph's closing gap to the text height, so a gap the
page does print was reported as clipped words. Corrected, and with two drawing fixes,
air is now **3-6 rows a page** (roughly 1% of a page's cells) rather than the 13-16%
a first, double-counting report claimed; two regions still clip (a rail 2.1 rows, a
story 3.2 rows). The earlier figure compared the *sum of region rows* against drawn
content — side-by-side regions were counted twice and a plate box full of air was
counted as printed. The probe now reports text rows, closing-gap rows and air
separately. The
probe has three states and never guesses: `measured`, `not run`, and a refusal that
names why (a page that measured no regions did not load).

**The packet an agent receives.** `experimental/packet.py` writes one JSON and one
six-line Markdown per cell under `packets/`: the code revision with its dirty state,
an artifact hash of the plan, the look, per-page structured facts, every check with
its state including `unknown`, the probe state, and a list of *inspect this*
observations — an unoccupied band with its row range, a run of one device, an
orphaned headline, a brief that continues, measured slack, a measured clip. It never
scores taste, and every packet names its revision, so two agents cannot argue about
different pages by accident.

**Two walls, two questions.** `proof.py` answers *is this page sound?* — grid,
number, verdict. `experimental/reading.py` answers *does this edition read?*: every
page in order, each openable at full size with its neighbours, carrying the
composer's own claim about what the page puts first and what the reader should be
able to do there. `experimental/steering.py` answers *do the directions differ?*:
one corpus under four weight profiles, the chosen sequences side by side, and a
table of every device in the catalogue scored under each profile, with the reason
the others could not be offered. Convergence is an outcome, not a bug, and the
table says which convergence it is.

**Curation is a file the owner writes, not a setting they learn.** Each card on
the proof sheet takes `keep`, `watch` or `kill` and a note in the owner's own
words. The sheet keeps them in the browser and exports `curation.json`;
`experimental/curation.py` reads it back. A killed look is skipped for that
corpus, and every note stays attached to the card it argues about. The verdicts
are three verbs because three survive being argued about, and a note is never
parsed: if a note changes the code, a person made that change.

**Iterate with the showcase.** `experimental/showcase.py` composes the target and
four planner variants (`balanced`, `variety`, `fill`, `calm`) from a `Weights`
object and draws them as tabs, each with page navigation, a per-page facts table
and a fit-to-width paper frame. One command, five editions:

```sh
PYTHONPATH=backend uv run python scripts/composition_workbench/run.py \
  --experiment editorial-calm --plan-comparison
```

Add a variant by appending to `showcase.VARIANTS`; nothing else changes.

**What the browser check proves.** The showcase measures each drawn region
against its planned height and reports the difference. On the fictional corpus
it reported every region within 4 px of its plan across 64 pages, drop caps, pull quotes
and picture captions included. That is parity
between planner and diagnostic drawing, not production fidelity.

**What it does not prove.** The frontend's own layout engine is not involved. A
device score is a structural preference, not measured attention or quality. The
completion pages after the hand-made target are planned by the same devices, so
the target states proportion for its first pages and completeness for the rest.
Narrow screens still require horizontal panning. Synthetic material only: the
CLI refuses any other scenario for this command.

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
