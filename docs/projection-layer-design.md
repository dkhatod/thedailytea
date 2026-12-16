# P4 — the projection layer: one read verb over the stores, named views as data

**Status: Proposed — not built.** This is a design lane (P4 of `recon/GAMEPLAN.md`, untracked under
`harness-local/agent-workflow/` in this checkout); a build lane follows only if the owner approves.
It lives at `docs/` rather than `recon/` because `recon/` is gitignored under `harness-local/` in
this checkout and a proposal that cannot be committed cannot be reviewed. The enumeration data and
the one-command re-derivation are in `evidence/projection/` (`census.py`, `census.json`). Nothing
in this document changes a contract today.

**This page quotes no number the census derives.** `evidence/projection/census.json` is the one
home of the measurements, and the committed file is pinned to what `evidence/projection/census.py`
prints at the commit it sits in. `uv run python evidence/projection/census.py` (or `uv run python
scripts/rederive.py`, which runs it with the other generated pins) re-derives the file from this
tree and prints the counts, every page-orphan with its class, found-by leg, line count, targets and
IR, the four tools' consumer splits, the AST line split, the byte baselines and each wall's input
set. `scripts/tests/test_projection_census.py` pins the census against the script, the census's own
invariants, and that this page holds no hand-copy of a census count: a re-derive cannot leave the
page stale, and a number copied back into it is a red test whose fix is a pointer, not a re-quote.
The class it replaces is recorded in `reviews/surface-ratchet.json` and
`reviews/p7-night-dispatch.json`: a census re-derive that left the §3 and §6 rows here quoting the
old counts, and a `verify-changed` that did not select the guard.

## 1. The honest population, the criterion, and what the falsifier says

**The earlier draft's 61 % was a hand-narrowed population with hand labels.** It counted 36
page-orphans (29 by a renderer-name rule plus 7 declared by hand) and labelled 22 of them views —
but 11 of those 22 views had an empty `ir` column, and the labels were not tied to a rule. Two
corrections are applied here: the population is now **exhaustive over Makefile-named printers**,
and view vs one-off is decided by a **written criterion**.

**Population rule** (`evidence/projection/census.py`). A tracked, non-test module under `scripts/`,
`harness/` or `evidence/` is in the universe when it is either of:

- `renderer` — it defines a page renderer by name: a top-level `render`, `render_*` or `page`, or a
  `Page.render_md` / `render_html` method;
- `printer` — a Makefile recipe names it (path or `-m`) and it has no renderer. It is a make entry
  point that prints its report another way (`print`, `report_lines`, `evaluate`, `block`, …).
  **There is no `print(` call-site threshold**: the count is recorded in `census.json` (`prints`) as
  measured data, never a gate. `scripts/judge.py` and `scripts/page_end.py` are in the universe, not
  skipped. Nothing needs a declared `residual` leg any more: `scripts/lanes.py` and
  `scripts/reachable.py` (which print through `lanes_leases` / `report_lines`) are called by
  `make lanes` and `make reachable`, so the printer leg reaches both.

**One path is carved out, and this is why.** `harness/bin/tdt_test_visibility/` is the vendored
test-visibility tooling package — its own SQLite lake, runner binding and report specs — not a set
of pages: no Makefile recipe names it (the recipes reach it through `harness/bin/observe`:
`test-visible`, `visibility-report`, `visibility-ingest`, `mttc`), and its renderer-named modules
(`render_markdown.py`, `summary.py`, `vtsummary.py`, `mttc.py`, `progress.py`, `resume.py`) are that
tool's own terminal/markdown formatters, not pages a reader opens over this repo's stores.

The four page tools are declared data (`PAGE_TOOLS`): explain, selftest, tip-audit, scorecard and
the modules each declares it owns (the `-m` entry point included). A declared-owned module is a tool
module only when a leg finds it; the ones no leg finds are named in `census.json`
(`owned_not_in_universe`: `harness/scorecard/capture.py`, `facts.py`, `worktree.py`,
`scripts/tip_inputs.py`) rather than silently assumed. Every other universe module is a
page-orphan; each carries an adjudicated class and reason in `evidence/projection/census.py::CLASSES`
/ `census.json`. The census's `counts` hold the universe, the tool modules and the three orphan
classes, split by found-by leg.

**The criterion** (in `evidence/projection/census.py::CRITERION`):

- **view** — the whole population of one stored IR/index, printed with **no required argument**
  (bare `make <x>`); every reader gets the same rows from the same store.
- **one-off** — either (a) an **argument-parameterised query over the same lake/index** (`TERM=`,
  `BASE=`, `FILE=`, `DAY=`, a commit sha, a brief path, a `--since`/`--until` window), or (b) a
  report of **one run/selection's measurement** (one stage list, one delta, one replay, one
  mutation run).
- **different** — not a reader's report of a data population: a gate's diagnostic (exit code is the
  verdict), a mutation or asset build, a doc generator, a driver/mechanism whose page lives in
  another module, or a CLI echo (a path).

**The falsifier is decided against the layer's original shape.** "If most of the page-orphans are
not views at all, the layer is wrong": the census's `counts` decide it, and the guard pins the
decision rather than a figure
(`scripts/tests/test_projection_census.py::test_the_falsifier_is_decided_against_the_original_shape`
asserts the view share of the page-orphans stays below half). **The layer as "collapse the
page-orphans into named views" is therefore wrong.** What survives is narrower and measured: the
views (grouped into named views in §4) are worth one read verb; **the other orphans are not views
and must not be forced into it.** Of those, the `different` ones are not reader reports at all (gate
diagnostics whose exit code is the verdict, drivers whose page is another module, actions that
write, doc/asset generators), and the `one-off` ones are argument queries or one run's report.

**Label sensitivity, stated plainly.** On the earlier hand-narrowed set the view share was 61.1 %
and four label flips of 36 moved it to 50.0 % — the falsifier failed on the narrow set too. On the
exhaustive population each flip moves the share by one over the population (`counts.views` and
`counts.orphans`), and the falsifier holds. The labels are judgements, not measurements; the
criterion is the defence, and the `ir` column in `census.json` shows what each view reads (one
pattern per store in `evidence/projection/census.py::IR`; the guard pins `views_without_ir` at
zero). Two corrections from applying the criterion to the old set: `scripts/measure.py` and
`scripts/owns.py` require an argument (`make measure TERM=`, `make owns TERM=`) and are
**one-offs**, not views; and the printer leg finds views the renderer-name rule cannot — `reds`,
`reviews`, `claims`, `lanes`, `reachable`, `toolbelt_card` — which is why the name rule alone
undercounted the page population.

## 2. The four page tools — four different kinds of "a page"

| Tool | Entry (owned modules) | What it prints | What it reads | Shape today |
|---|---|---|---|---|
| **explain** | `scripts/explain.py` + `explain_brief.py` | the catalogue: gates, make targets, entries, aliases, declared non-gates, unclassified (`explain_catalogue` in `census.json`, printed in the brief) | `scripts/explain_*.py` tables (not a store; the tables *are* the data) | default brief, `--map` = old page, `--from-log`, `--list`; no `--json` |
| **selftest** | `harness/core/selftest.py` + `selftest_page.py` | every instrument registered in `harness/selftest.toml`: answer, refuse, invoker, registration | `harness/selftest.toml`, registry of files on tree | default brief, `--full` = old page, `--only`, `--allow-dirty`; no `--json` |
| **tip-audit** | `scripts/tip_audit.py` (+ `tip_inputs.py`, `tip_stamps.py`) | one line per validation wall (`wall · number · sha · state`); one check per sabotage-catalogue anchor plus the census-witness, proof-coverage, agree, shared, pin and suite checks (recorded count: `byte_baselines["tip-audit checks"]`) | `scripts/tip_stamps.json`, `harness/parameter_proofs.toml`, import closure of each wall's command | one page, `--require-tip`, `--record`; no brief/full/json |
| **scorecard** | `harness/scorecard/__init__.py` (+ `facts.py`, `capture.py`; reuses `scripts/report_facts.py`) | what the harness costs and whether anyone uses it, from the receipts lake | `<runs>/receipts.jsonl`, `harness-local/.../worklogs`, committed sources | markdown + HTML + `--json`, `--check`, `--md` |

A page's measured size is `byte_baselines` in `census.json`; some are live-measured on every census
(`explain`) and the rest are recorded constants (`evidence/projection/census.py::RECORDED_BASELINES`) — §6 says what
each kind can and cannot promise.

The shape "brief by default, `--full` for the long page, `--json` for rows" exists in **two**
places already — `scripts/explain_brief.py` (brief default, `--map` long) and
`harness/core/selftest_page.py` (brief default, `--full` long) — and `--json` exists in many
`scripts/` and `harness/` modules (`flags.json` in `census.json` counts them). There is no
`--brief` flag anywhere: brief is the default. The layer reuses that shape; it does not invent a
third.

## 3. The page-orphans — enumerated, classified, with IR

The enumeration is **not copied here**: `evidence/projection/census.json` (`orphans`) holds every
page-orphan with its module, found-by leg, Makefile targets, importers, line count, IR stores, and
the `cls` + `why` adjudicated in `evidence/projection/census.py::CLASSES`, and `census.py` prints the table and
re-derives it from the tree. The three classes and the criterion are §1. Every view's IR is
non-empty (the guard pins `views_without_ir` at zero); a `different` or `one-off` module may read
none of the named stores.

## 4. The named views they really are

The page-orphans classed `view` and the four tools' entries fall into named views — the ones this
layer would build: `walls`, `config`, `census`, `failures`, `reviews`, `claims`, `adoption`,
`taxonomy`, `index`, `upkeep`, `facts`, `verdict`, `report` — each a query over one store (or one
index the tree already owns). Every view's store, member modules and folded count are `view_groups`
in `census.json`; the data is `evidence/projection/census.py::VIEW_GROUPS`, which refuses a row that names a non-view
module or lists one twice, so the grouping and the classes cannot quietly disagree. The grouping is
unchanged from the draft; `measure` and `owns` are argument queries and live in §3 as one-offs.

`adoption` is the clearest case for *views, not tools*: several modules read the same receipts lake
and print different cuts of it. `census` is the clearest case for *data, not prose*: explain and
selftest both print the same registry from two tables.

## 5. The smallest read verb

One entry point, not a framework. A **view is a row of data**; the renderer is one function.

```
make view ARGS="<view>"              # brief: one screen, ≤ 512 B
make view ARGS="<view> --full"       # today's long page, byte-identical while it exists
make view ARGS="<view> --json"       # the rows as data, one object per row
```

- **Data:** `VIEWS: tuple[View, ...]` in one module (`scripts/view.py`), one row per view: `name`,
  `reads` (store paths), `query` (callable → rows), `brief` (≤ 512 B text), `full` (the existing
  renderer, unchanged), `json` (rows), and a pinned `full_budget_bytes` baseline.
- **Shape reuse, no second contract:** default brief, `--full` long page, `--json` rows — the
  shape `scripts/explain_brief.py` and `harness/core/selftest_page.py` already implement.
  explain's `--map` stays accepted as an alias of `--full` while its full page stays byte-identical;
  `--brief` is accepted as a no-op for callers that spell it.
- **One renderer:** `report_facts.Cell` / `Row` already is the tree's page vocabulary (scorecard
  reuses it). Views that are row-shaped render through it; the tool pages that are not
  (tip-audit's one-line-per-wall, selftest's table) keep their `--full` renderer behind the same
  verb.
- **Byte budget per view:** brief ≤ **512 B** (`byte_baselines` in `census.json` says whose brief is
  already over it — selftest's would need a line cut or a 600 B budget), full pinned at its first
  measured size per view, json unbounded rows. The budget is a check in the view's test: a brief
  over budget reds.
- **What does not enter the verb (consistent with §1 and §6):** the **one-offs** keep their own
  command and their own rows — their page halves are *not* deleted by this layer (see §6); at most
  they call the shared header/footer/row renderer. The **different** modules are untouched.
  `measure`/`owns` stay argument queries; a future `make view ARGS="measure TERM=x"` is a separate
  decision, not part of this layer.

**What the build lane must register** (the harness refuses an unregistered module): the `view`
Makefile target is a non-gate row in `scripts/explain_non_gates.py` (an unregistered target reds
with `1 unclassified`); `scripts/view.py` needs a `harness/selftest.toml` row or a
`scripts/reachable_pins.json` row; `scripts/size_budgets.json` needs its ceiling if it grows; and a
test per view pins `--brief` bytes, `--full` byte-identity, and `--json` rows.

## 6. What it replaces, what breaks, what it buys

### Output consumers per tool (`git grep -l`, patterns recorded in `census.json`)

Counts exclude `evidence/projection/*` and this document (not consumers); patterns:
`evidence/projection/census.py::tool_caps`. The per-tool split — files naming it, split code /
docs / tests / records, with the file lists — is `consumers` in `census.json`; it moves whenever any
file in the tree names a tool, so it is re-derived, never restated.

Sites that parse the **printed page** (hand analysis, not a grep count): explain's default brief is
parsed by `scripts/verify_commit.py:316-322` (it runs `make explain` and reads the
`(\d+) make targets … (\d+) unclassified` line); `scripts/report_facts.py` runs `explain.py --map`
and parses the named census line — **no edit under the `--map`-alias guarantee**. selftest's default
brief is parsed by `scripts/ops_page.py:25-26` (`SELFTEST_REDS` / `SELFTEST_INSTRUMENTS`, used by
`selftest_facts`) driven by `scripts/ops.py`; `scripts/ops_types.py` is a **comment only** (not a
parser). tip-audit has **no stdout parser** — its consumers are exit codes
(`.github/workflows/verify.yml`, the `Makefile` merge step), catalogue rows
(`scripts/explain_gate_instruments.py`, `explain_provenance.py`, `scripts/explain_shape_steps.py`)
and witness strings (`scripts/parameter_proofs.py`). scorecard has **no external parser**; its own
`--check` compares the committed md/html, its runner is `scripts/ops.py`, its vocabulary consumer
`scripts/report.py` and its command-form regex `harness/session/utilization.py`.

**How many consumers need editing:** because `--full` stays byte-identical and `--map` stays an
alias, the **default-page parsers** are **2 sites in 2 files** — `scripts/verify_commit.py:316-322`
(explain brief) and `scripts/ops_page.py:25-26` (selftest brief, driven by `scripts/ops.py`), plus
the regexes inside `ops_page.py`. `report_facts.py` reads `--map` and needs no edit while the alias
holds. If `--full` were *not* kept byte-identical the blast radius is every file that names a tool:
the four totals in `consumers`.

### The `report_facts.py` precedent — why `--full` byte-identity is not optional

At `e201aa01f` a fix-forward recorded the class: `report_facts.CENSUS` ran `scripts/explain.py`
bare and read an empty `Cell` (`measured=False`) after explain's default became the brief; the
named census line only prints under `--map`. The same class was swept across 16 call sites read, 5
changed. That is the measured cost of changing a default page without keeping the long page — the
view verb must keep every existing `--full` byte-identical, and every existing parser moves to
`--full`/`--json` in the same commit.

### Deletion list the layer buys — with the line split (and the §5 contradiction fixed)

The earlier draft called the page-half modules "1 774 lines deleted" and several of them are classed
**one-off** in this very census (`ops_page`, `quick_page`, `static_delta_page`, `value_report`) —
which §5 says stay outside the layer. That was wrong in both directions. The AST split (renderer
function lines / other top-level logic / module overhead, with each module's `logic_spans`) is
`line_split` in `census.json`; what the layer *buys* per module is the design decision:

| Module | Class (census) | What the layer buys |
|---|---|---|
| `scripts/explain_brief.py` | tool | **whole file** (render + dispatch): the view verb owns the dispatch |
| `harness/core/selftest_page.py` | tool | **render**; `Report` (state + exit code) stays |
| `scripts/test_taxonomy_report.py` | **view** (taxonomy) | **whole file** — all page-building, no imported logic |
| `scripts/verdict_answer.py` | **view** (verdict) | **render**; `decide` + rules stay (imported by four modules + four tests) |
| `scripts/ops_page.py` | **one-off** | **not deleted** (§5): render only if the one-off calls the shared renderer. The logic `scripts/ops.py` imports (`selftest_facts`, `reds_facts`, `claims_facts`) stays; the rest (`three_numbers`, `escalations`, `what_ran`) is called only inside `render` here and once from `harness/tests/test_ops.py` — it stays because the page needs it, not because a driver imports it |
| `scripts/quick_page.py` | **one-off** | **not deleted**: render only if adopted; `crash_line` stays |
| `scripts/static_delta_page.py` | **one-off** | **not deleted**: render only if adopted; helpers stay |
| `scripts/value_report.py` | **one-off** | **not deleted**: render only if adopted; `as_json` moves to `--json` only if adopted |

**What the layer actually buys, counted by class (consistent with §5).** Only the render lines fold
cleanly; the logic lines stay. The items and their sizes are `line_split.fold` in `census.json`:
the view `render` functions of the renderer-name views (the printer-leg views have no `render`);
`test_taxonomy_report.py`'s non-render page formatting (`taxonomy_nonrender`); `explain_brief.py`
whole (`explain_brief`); `selftest_page.py`'s render (`selftest_page_render`); the tool renderers
`explain.py`, `tip_audit.py`, `scorecard/__init__.py` (`tool_renderers`); and the total foldable
across the distinct modules (`distinct`, `total`) — **if every `--full` is byte-identical first**.

Not bought: the one-off page halves (`one_off_halves`), the different-things' renderers
(`different_renderers`), and the logic inside the page-half modules (`fold.page_formatting_logic`,
the `ops_page` / `verdict_answer` logic spans) — that is measured logic that stays.

**Byte baselines — recorded where cheap, stated where not.** `--full` byte-identity has no recorded
baseline for `ops_page` or `static_delta_page`; the rest are in `byte_baselines` in `census.json`
(page bytes in coworktree-style clean worktrees that carry `harness-local/`). Where a page prints
its own timings or reads `harness-local/`, the baseline is a range observed across clean worktrees
of the same sha; where it prints the repo path, the baseline is normalized to the fixed bytes
`+ factor × repo path` so it holds in any clean worktree regardless of where it sits, and expected
bytes are `fixed + factor × len(your resolved repo path)` — each entry says which; a bare
`git worktree add` without `harness-local/` gives scorecard a size below its floor. `census.py`
re-measures `explain` live and records the rest as constants (`RECORDED_BASELINES`); the values,
their ranges and their worked examples are the file, not this page.

### Which walls' inputs a change would stale (measured from `tip_inputs.wall_inputs`)

Each validation wall's derived+declared input set is `wall_inputs` in `census.json` (per wall:
`paths`, `path_list`, `universe`, `command`, `declared`; plus `universe_in_any`). A change to any
file in a wall's set makes that wall's certificate `STALE`; the lane that moves it re-reads and
signs that wall (`walls-refresh`). `Makefile` and `harness/selftest.toml` are in all four sets;
`scripts/tip_audit.py`, `tip_inputs.py`, `tip_stamps.py` and `tip_stamps.json` are in none of them;
the per-file matrix this document used to draw is `wall_inputs[*].path_list` — read it there rather
than from a table that moves whenever a Makefile recipe or a `selftest.toml` row does.

**The trap, corrected against the live tree:** `tip-audit`'s *page definition* that the walls watch
is its `harness/selftest.toml` rows (all four walls) and its catalogue rows in the `explain_*`
tables (parity / parameter-proofs / scenarios) — **not** `scripts/tip_audit.py`, `tip_inputs.py`,
`tip_stamps.py` or `tip_stamps.json`, which are in **none** of the four input sets today. `parity`
is the wall that watches it because `parity`'s command includes `harness/tests/test_selftest.py`
(the registry agreement) and its declared inputs include `explain_gates.py`,
`explain_provenance.py`, `explain_non_gates.py`. So: adding the `view` target to the Makefile stales
**all four** walls before a single view exists; adding the selftest row stales all four again;
changing `report_facts.py` stales none of them and is exactly the silent break class
(`e201aa01f`). Plan the wall re-reads into the build lane, not after it.

## 7. Proofs and limits

- **Re-derivable by one command:** `uv run python evidence/projection/census.py` rewrites
  `evidence/projection/census.json` and prints the counts, every orphan with class/found-by/line
  count/targets, and the four consumer splits; it also re-measures `explain` and records the AST
  line split, each wall's input-set size, the flag count and the remaining page baselines. It is
  deterministic and its `unclassified` count moves when a module is added.
- **Counts without a count:** this page holds none. The population, the classes, the grouping, the
  consumer splits, the line split, the byte baselines and the wall input sets are `census.json`; the
  consumer splits come from `git grep -l -E <pattern>` (patterns in `evidence/projection/census.py::tool_caps`), wall
  inputs from `tip_inputs.wall_inputs`.
- **Proved here (and pinned by `scripts/tests/test_projection_census.py`):** the population is
  exhaustive over Makefile-named printers and every page-orphan carries a class; every view reads a
  named store (`views_without_ir == 0`, `unclassified == 0`); the view share stays below half — the
  falsifier decided against the layer's original shape; the view grouping covers every view and
  every tool entry once, and its folded count sums to the views plus the tool entries; the line
  split sums to its own rows and its fold rows to the fold total; the four tools' consumer totals
  are the sum of their four buckets; `Makefile` and `harness/selftest.toml` are in all four walls
  and the four tip scripts in none; the committed census is what `census.py` prints now; and this
  page quotes no census number.
- **Not proved:** the labels are adjudicated under a stated criterion, not measured; no view's
  `--brief` was written or measured against the 512 B budget; `--full` baselines for `ops_page` and
  `static_delta_page` are not recorded; that any deletion keeps `--full` byte-identical (no
  implementation yet); that the named views cover every row a consumer reads.
- **Pinned and not pinned:** the guard above is a *census* guard — it compares the file to the
  script and checks the census's own invariants, never a figure in this page, so a census re-derive
  cannot red it. It also holds the page to *no hand-copied numbers*: the shapes this document used
  to carry (a consumer row, the sum line, the line-split and fold tables, the wall-input counts and
  matrix, a byte-baseline table, a "measured at `<sha>`" header) are asserted absent, so
  reintroducing one is a red test. And a `census.json` change selects that guard in
  `make verify-changed` through the declared data edge in `harness/harness.toml`
  `[[visibility.data_edges]]` (`scripts/impact.py`'s `data` rung), pinned by
  `scripts/tests/test_impact_base.py`. **Left unpinned by design:** all of the design narrative
  here, the per-file parsing-site citations, the limits, and this §8 sketch. **Recorded, not
  live-measured:** the `scorecard`, `test-taxonomy`, `quick`, `test_value --report` refusal and
  `tip-audit` baselines are pinned to `evidence/projection/census.py::RECORDED_BASELINES`, not re-run on every census;
  each entry in `byte_baselines` says whether it is a single number, a range observed across clean
  worktrees of one sha, or a constant plus a path factor — compare against the entry, not a
  remembered byte count. Only `tip-audit` reproduces exactly in any clean worktree, because it
  prints only shas and certificate states.

## 8. Build sketch (if approved — not this lane)

1. `scripts/view.py` with `VIEWS` as data and the brief/`--full`/`--json` shape; `make view` target;
   its catalogue row, selftest row and reachable row (the three registrations).
2. First two views with byte-identity proof: `census` (explain) and `walls` (tip-audit) — both
   already have a brief or full page to diff against the baselines in `byte_baselines`.
3. Move the 2 default-page parser sites (`scripts/verify_commit.py`, `scripts/ops_page.py` via
   `scripts/ops.py`) to `--full`/`--json` and prove them red before / green after on the same input.
4. Add views one store at a time (`failures`, `reviews`, `claims`, `adoption`, `taxonomy`, …);
   delete a page-half module only when its view's `--full` diffs byte-identical against the recorded
   baseline. Leave the one-offs and the different modules alone.
5. Re-read the walls the change staled (`make tip-audit`, then `walls-refresh`) in the same lane.
