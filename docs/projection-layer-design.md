# P4 — the projection layer: one read verb over the stores, named views as data

**Status: Proposed — not built.** This is a design lane (P4 of `recon/GAMEPLAN.md`, untracked under
`harness-local/agent-workflow/` in this checkout); a build lane follows only if the owner approves. It lives at `docs/` rather than `recon/` because `recon/` is gitignored under
`harness-local/` in this checkout and a proposal that cannot be committed cannot be reviewed.
The enumeration data and the one-command re-derivation are in `evidence/projection/`
(`census.py`, `census.json`). Nothing in this document changes a contract today.

Measured at `52c5eb8ff` (lane `lane/projection-design` off `land/final5`).

## 1. The numbers first — because the layer is wrong if most are not views

The brief's earlier count (21 page-orphans, 4 page tools, 25 page definitions) does not reproduce
at this sha. The tree has moved and the rule was never written down. Today:

| Bucket | Count | Share |
|---|---:|---:|
| **named view** — a projection of a stored IR a read verb could serve | **22** | 61 % |
| **one-off** — renders one instrument's own run, not a stored-IR projection | **10** | 28 % |
| **different thing** — not a terminal page at all | **4** | 11 % |
| **page-orphans total** | **36** | — |
| page tools (the four the brief names) | 4 (5 modules) | — |
| **page definitions today** | **40** | — |

Verdict on the falsifier: **views are a majority (22 of 36, 61 %), so the layer is not wrong — but
it is a view layer only.** The 10 one-offs and 4 different things must not be forced into it, or it
becomes a coat of paint over a third of its supposed tenants. The GAMEPLAN's "16 twins die" matches
today's 16 views the syntactic rule finds on its own.

### How the count is derived (and why there are two numbers)

`evidence/projection/census.py` runs two legs:

1. **The name rule (29 found today).** A non-test module under `scripts/` or `harness/` (excluding
   `harness/bin/tdt_test_visibility/`, a separate library) that defines a page renderer: a top-level
   `render`, `render_*` or `page` function, or a `Page.render_md` / `render_html` method. This is
   the rule closest to the brief's earlier measurement; at this sha it finds **29** (16 view / 9
   one-off / 4 different), not 21. The eight extra are mostly views that landed since: `test_health`,
   `test_taxonomy_report`, `trial_report`, `capacity_report`, `harness/session/report`, `mem_profile`,
   `ops_page`, `quick_page`.
2. **The rule's blind spot, declared (7 more).** Seven page-printing modules build their page in
   their own vocabulary — `report_lines`, `evaluate`, `block`, `write_page`, `cmd_list` — and define
   no `render`. They are declared in `RULE_BLIND_SPOT` and counted, not dropped: `reds.py`,
   `reviews.py`, `harness/bin/claims.py`, `lanes.py`, `reachable.py`, `ops.py`, `toolbelt_card.py`.
   That there is no one name for "render a page" is itself the finding the layer answers.

So: **29 (name rule) + 7 (declared blind spot) = 36 page-orphans**, split **22 view / 10 one-off /
4 different**. Every orphan is classified by hand in `ORPHANS` with its reason; the script prints
`unclassified: 0` and moves if an unclassified module appears.

**What the rule cannot see:** it excludes the visibility library's own formatters
(`harness/bin/tdt_test_visibility/*`, 6 modules), the corpus/art HTML builders
(`scripts/engine_ab_page.py`, `scripts/edition_reel/*`), and it has no way to tell a *page* from a
*table* beyond the adjudication table; that is why the classification is data, not an algorithm.

## 2. The four page tools — four different kinds of "a page"

| Tool | Entry (owned modules) | What it prints | What it reads | Shape today | Measured bytes |
|---|---|---|---|---|---|
| **explain** | `scripts/explain.py` + `explain_brief.py` | catalogue of 44 gates, 104 targets, 34 with an entry, 3 aliases, 31 declared non-gates, 0 unclassified | `scripts/explain_*.py` tables (not a store; the tables *are* the data) | default brief, `--map` = old page, `--from-log`, `--list`; no `--json` | 378 B default / 17 841 B map / 1 200 B one gate (measured) |
| **selftest** | `harness/core/selftest.py` + `selftest_page.py` | every instrument registered in `harness/selftest.toml`: answer, refuse, invoker, registration | `harness/selftest.toml`, registry of files on tree | default brief, `--full` = old page, `--only`, `--allow-dirty`; no `--json` | brief header ≥ 60 B; `--full` recorded 5 108 B at `e201aa01f` (not re-measured) |
| **tip-audit** | `scripts/tip_audit.py` (+ `tip_inputs.py`, `tip_stamps.py`) | one line per validation wall (`wall · number · sha · state`), 45 checks | `scripts/tip_stamps.json`, `harness/knob_proofs.toml`, import closure of each wall's command | one page, `--require-tip`, `--record`; no brief/full/json | 403 B (measured) |
| **scorecard** | `harness/scorecard/__init__.py` (+ `facts.py`, `capture.py`; reuses `scripts/report_facts.py`) | what the harness costs and whether anyone uses it, from the receipts lake | `<runs>/receipts.jsonl`, `harness-local/.../worklogs`, committed sources | markdown + HTML + `--json`, `--check`, `--md` | `--json` 8 706 B, exit 2 on a dirty tree (measured) |

The shape "brief by default, `--full` for the long page, `--json` for rows" exists in **two**
places already — `scripts/explain_brief.py` (brief default, `--map` long) and
`harness/core/selftest_page.py` (brief default, `--full` long) — and `--json` exists in **20**
scripts/harness modules (`git grep -l 'add_argument("--json"'`). There is no `--brief` flag
anywhere: brief is the default. The layer reuses that shape; it does not invent a third.

## 3. The 36 page-orphans — enumerated, grouped, classified

Full data with targets, importers, IR reads and line counts: `evidence/projection/census.json`.
Targets below are direct or importing-module Makefile recipes.

### named views (22)

| Module | Lines | Targets | IR read | Why it is a view |
|---|---:|---|---|---|
| `scripts/adoption.py` | 588 | adoption, lake | receipts | receipts lake → per-session adoption rate |
| `scripts/concepts.py` | 698 | concepts, find, upkeep | — | concept ledger → one row per concept |
| `scripts/denominator.py` | 619 | denominator | claims, receipts, reviews | instrument registry → rate/population census |
| `scripts/facts.py` | 366 | fact, facts | facts | `evidence/facts.jsonl` → one row per fact |
| `scripts/knob_proofs.py` | 459 | knob-proofs, tip-audit | knob_proofs, registry | `knob_proofs.toml` + `selftest.toml` → per-number proof |
| `scripts/life.py` | 444 | life | — | claims + receipts + git log → lifecycle numbers |
| `scripts/measure.py` | 653 | measure, owns | — | measure index → which command prints a number for a noun |
| `scripts/owns.py` | 389 | owns | — | ownership index → which module owns a word |
| `scripts/report.py` | 507 | report | — | seven facts from artefacts → the report page; page vocabulary owner |
| `scripts/test_health.py` | 342 | test-health, test-taxonomy | — | taxonomy queue + goldens → test health |
| `scripts/test_taxonomy_report.py` | 475 | test-taxonomy | taxonomy | taxonomy queue → the deletion-queue page |
| `scripts/trial_report.py` | 603 | trial-report | receipts, registry | receipts lake → per-session trial rows |
| `scripts/upkeep.py` | 579 | upkeep | — | git log + import graph + lake → maintainability ranking |
| `scripts/verdict_answer.py` | 490 | verdict | — | verdict rows → the verdict page (split page module) |
| `harness/core/capacity_report.py` | 546 | capacity-report | receipts | receipts lake → per-command-class p50/p95 |
| `harness/session/report.py` | 398 | report, session-report | receipts | session lake → aggregate |
| `harness/bin/claims.py` | 626 | claims | claims | `claims.jsonl` → the claims page (blind spot) |
| `scripts/lanes.py` | 140 | lanes | — | shared lane claim ledger → lanes page (blind spot) |
| `scripts/reachable.py` | 329 | reachable, verify-static | — | module graph + pins → reachability table (blind spot) |
| `scripts/reds.py` | 692 | reds | reds, reviews | `evidence/reds.jsonl` → the failures page (blind spot) |
| `scripts/reviews.py` | 615 | crit, reviews | reds, reviews | `evidence/reviews.jsonl` → the reviews page (blind spot) |
| `scripts/toolbelt_card.py` | 202 | card, help | — | `explain_targets.PROVENANCE` → the toolbelt card (blind spot) |

### one-offs (10) — stay outside the layer

| Module | Lines | Targets | Why it is not a view |
|---|---:|---|---|
| `scripts/check_examples.py` | 679 | — (run by `report_facts.EXAMPLES`) | gate: documented commands run once; failure rows only |
| `scripts/cost.py` | 659 | cost, tests | prices one pytest command from the lake; a query |
| `scripts/mem_profile.py` | 455 | cost, tests | prices one selection's memory; a query |
| `scripts/ops_page.py` | 274 | ops | the five sections of one `make ops` night |
| `scripts/ops.py` | 623 | ops | one unattended night's run and page (blind spot) |
| `scripts/quick_page.py` | 85 | quick | one row per stage of one `make quick` run |
| `scripts/static_delta_page.py` | 73 | verify-static-delta | one static-delta run's per-check rows |
| `scripts/value_report.py` | 147 | test-value | test-value rows → the page a reader acts on |
| `scripts/verify_commit.py` | 565 | verify-commit | one line per proof for one commit |
| `harness/scenarios/run.py` | 321 | scenarios | the scenarios wall's own table of case results |

### different things (4) — not pages

`scripts/edition_reel/loop.py` (1 073 L, renders the browser reel) · `scripts/engine_ab.py`
(639 L, composes/shoots two editions) · `scripts/gen_schema_doc.py` (399 L, regenerates the DDL
block of `docs/schema.md`) · `scripts/quarantine.py` (315 L, writes a row into `quarantine.toml`).

## 4. The named views they really are (12)

The 22 view-orphans and 4 tools fall into **12 named views**; each is a query over one store (or
one index the tree already owns). Counts are modules folded per view.

| View | Reads | Modules (orphans + tool) | Folded |
|---|---|---|---:|
| `walls` | `tip_stamps.json`, `knob_proofs.toml`, `selftest.toml` | `knob_proofs` + **tip-audit** | 2 |
| `census` | `Makefile`, `selftest.toml`, `explain_*` tables | `denominator`, `measure`, `toolbelt_card` + **explain**, **selftest** | 5 |
| `failures` | `evidence/reds.jsonl` | `reds` | 1 |
| `reviews` | `evidence/reviews.jsonl` | `reviews` | 1 |
| `claims` | `claims.jsonl`, lane ledger | `claims`, `lanes` | 2 |
| `adoption` | `<runs>/receipts.jsonl` | `adoption`, `trial_report`, `capacity_report`, `session/report`, `life` | 5 |
| `taxonomy` | `harness/report/test-taxonomy-queue.json` | `test_taxonomy_report`, `test_health` | 2 |
| `index` | concept/ownership/reachability graphs | `concepts`, `owns`, `reachable` | 3 |
| `upkeep` | git log + import graph + lake | `upkeep` | 1 |
| `facts` | `evidence/facts.jsonl` | `facts` | 1 |
| `verdict` | verdict rows | `verdict_answer` | 1 |
| `report` | artefacts on disk | `report` + **scorecard** | 2 |

`adoption` is the clearest case for *views, not tools*: five modules read the same receipts lake
and print five different cuts of it. `census` is the clearest case for *data, not prose*: explain
and selftest both print the same registry from two tables.

## 5. The smallest read verb

One entry point, not a framework. A **view is a row of data**; the renderer is one function.

```
make view ARGS="<view>"              # brief: one screen, ≤ 512 B
make view ARGS="<view> --full"       # today's long page, byte-identical while it exists
make view ARGS="<view> --json"       # the rows as data, one object per row
```

- **Data:** `VIEWS: tuple[View, ...]` in one module (`scripts/view.py`), one row per view:
  `name`, `reads` (store paths), `query` (callable → rows), `brief` (≤ 512 B text), `full` (the
  existing renderer, unchanged), `json` (rows), and a pinned `full_budget_bytes`.
- **Shape reuse, no second contract:** default brief, `--full` long page, `--json` rows — the
  shape `scripts/explain_brief.py` and `harness/core/selftest_page.py` already implement. explain's
  `--map` stays accepted as an alias of `--full` while its full page stays byte-identical;
  `--brief` is accepted as a no-op for callers that spell it.
- **One renderer:** `report_facts.Cell` / `Row` already is the tree's page vocabulary (scorecard
  reuses it: "one page vocabulary and one renderer"). Views that are row-shaped render through it;
  the tool pages that are not (tip-audit's one-line-per-wall, selftest's table) keep their
  `--full` renderer behind the same verb.
- **Byte budget per view:** brief ≤ **512 B** (explain's today is 378 B — headroom), full pinned at
  its first measured size per view (`--map` 17 841 B, tip-audit 403 B, scorecard json 8 706 B today),
  json unbounded rows. The budget is a check in the view's test, not prose: a brief over 512 B reds.

**Where a view does not fit, it must not be forced.** The 10 one-offs keep their own command and
their own computed rows; at most they call the shared header/footer renderer. The 4 different
things are untouched. This is the answer to the falsifier: a view layer that absorbed one-offs
would be worse than no layer.

**What the build lane must register** (the harness refuses an unregistered module): the
`view` Makefile target is a non-gate row in `scripts/explain_non_gates.py` (or the census goes red
with `1 unclassified`); `scripts/view.py` needs a `harness/selftest.toml` row or a
`scripts/reachable_pins.json` row; `scripts/size_budgets.json` needs its ceiling if it grows past
its class; and a test per view pins `--brief` bytes, `--full` byte-identity, and `--json` rows.

## 6. What it replaces, what breaks, what it buys

### Output consumers per tool (`git grep -l`, patterns recorded in `census.json`)

Counts exclude `evidence/projection/*` and this document (not consumers); patterns: `evidence/projection/census.py::tool_caps`.

| Tool | Files naming it | code | docs | tests | records | Sites that parse the **printed page** |
|---|---:|---:|---:|---:|---:|---|
| explain | 74 | 37 | 11 | 17 | 9 | **2**: `scripts/report_facts.py:287` (`CENSUS` runs `--map`, parses the census line — the silent break fixed at `e201aa01f`) · `scripts/verify_commit.py:322` (parses `N make targets … M unclassified`); runners `scripts/land_gate.py:56`; data importer `scripts/toolbelt_card.py:35`; 2 seeds `scripts/fact_seeds.py:178,197` |
| selftest | 70 | 26 | 7 | 15 | 22 | **2**: `scripts/ops.py:227,367` runs `make selftest ARGS=--allow-dirty` and reads the last line through `scripts/ops_types.py:22-28` (`(\d+)\s+red`, `(\d+)\s+instruments`); runner `.github/workflows/nightly.yml`; data API `scripts/knob_inputs.py:52,317`; registry `harness/core/registry.py` |
| tip-audit | 27 | 19 | 1 | 5 | 2 | **0** stdout parsers; exit-code consumers `.github/workflows/verify.yml:112` (`--require-tip`) and the `Makefile` merge step; catalogue rows `scripts/explain_gate_instruments.py:50`, `explain_provenance.py:569`, `explain_shapes.py:122-123`; witness strings `scripts/knob_proofs.py:27,213,218`; 5 test files (141 hits: `test_tip_audit.py` 79, `test_tip_stamps.py` 46, `test_tip_inputs.py` 16) |
| scorecard | 42 | 17 | 11 | 2 | 12 | **0** external parsers; own `--check` compares committed md/html; runner `scripts/ops.py:254-259`; vocabulary consumer `scripts/report.py:92,169`; command-form regex `harness/session/utilization.py:43`; 2 test files (28 hits in `test_scorecard.py`) |

**How many consumers need editing:** because `--full` stays byte-identical, only sites that parse
the *default* page change — **4 parser sites in 3 files**: `scripts/report_facts.py`,
`scripts/verify_commit.py`, `scripts/ops.py` + `scripts/ops_types.py`. If `--full` were *not* kept
byte-identical the blast radius is the whole table: 74 + 70 + 27 + 42 = 213 file mentions
(deduplicated across the four tools: the Makefile, `selftest.toml`, `explain_provenance.py` and the
bulk of docs/tests/reviews name more than one).

### The `report_facts.py` precedent — why `--full` byte-identity is not optional

At `e201aa01f` a fix-forward recorded the class: `report_facts.CENSUS` ran `scripts/explain.py`
bare and read an empty `Cell` (`measured=False`) after explain's default became the brief; the
named census line only prints under `--map`. The same class was swept across **16 call sites**
read, 5 changed. That is the measured cost of changing a default page without keeping the long
page — the view verb must keep every existing `--full` byte-identical, and every existing parser
moves to `--full`/`--json` in the same commit.

### Deletion list the layer buys

| Item | Files | Lines | Condition |
|---|---:|---:|---|
| Pure page-half modules that fold into the view renderer | 8 | **1 774** | `--full` byte identity holds; their tests move to the view contract |
| View `render` functions that collapse into one renderer | 16 | **841** | the 16 name-rule views; the 6 blind-spot views add their page helpers, not counted |
| Page-tool renderers (`explain.py` 214, `explain_brief.py` 19, `tip_audit.py` 19, `selftest_page.py` 110, `scorecard/__init__.py` 85) | 5 | 447 | fold behind the view verb; their `--full` stays byte-identical first |

The 8 page-half modules, each whose whole docstring is "this is the page":

`scripts/explain_brief.py` 62 · `harness/core/selftest_page.py` 168 · `scripts/ops_page.py` 274 ·
`scripts/quick_page.py` 85 · `scripts/static_delta_page.py` 73 · `scripts/test_taxonomy_report.py` 475 ·
`scripts/value_report.py` 147 · `scripts/verdict_answer.py` 490 = **1 774 lines**.

Not deleted by this layer: the 10 one-offs (354 render-function lines) and the 4 different things
(223 lines) — they are not views. `scripts/engine_ab_page.py` (337 L) belongs to the A/B rig, not
this layer.

### Which walls' inputs a change would stale (measured from `tip_inputs.wall_inputs`)

The four validation walls and their derived+declared input sets at `52c5eb8ff`: sabotage 33,
knob-proofs 64, scenarios 123, parity 39 paths. A change to any file in a wall's set makes that
wall's certificate `STALE`; the lane that moves it re-reads and signs that wall (`walls-refresh`).

| File a P4 change would touch | sab | knob | scen | parity |
|---|:-:|:-:|:-:|:-:|
| `harness/selftest.toml` (rows for every tool) | ● | ● | ● | ● |
| `Makefile` (the new `view` target) | ● | ● | ● | ● |
| `scripts/explain_provenance.py` | ● | ● | ● | ● |
| `scripts/explain_non_gates.py` | | ● | ● | ● |
| `scripts/explain_gates.py` | | | | ● |
| `scripts/explain_targets.py`, `explain_queue.py` | | ● | ● | |
| `harness/core/selftest.py`, `selftest_page.py` | | ● | | ● |
| `scripts/knob_proofs.py` | | ● | | |
| `harness/knob_proofs.toml` | ● | ● | | |
| `scripts/explain.py`, `explain_brief.py`, `explain_shapes.py` | | | | |
| `scripts/tip_audit.py`, `tip_inputs.py`, `tip_stamps.py`, `tip_stamps.json` | | | | |
| `harness/scorecard/*`, `scripts/report_facts.py`, `scripts/report.py` | | | | |
| `scripts/reds.py`, `reviews.py`, `reachable.py`, `harness/session/report.py` | | | | |
| `harness/bin/claims.py`, `scripts/lanes.py`, `scripts/toolbelt_card.py` | | ● | | |

Also in wall inputs (not in the table above): `scripts/adoption.py`, `scripts/denominator.py`,
`scripts/trial_report.py`, `harness/core/capacity_report.py` → knob-proofs; `scripts/ops.py` →
scenarios + parity; `harness/scenarios/run.py` → scenarios; `scripts/edition_reel/loop.py` →
scenarios + parity.

**The trap, corrected against the live tree:** `tip-audit`'s *page definition* that the walls
watch is its `harness/selftest.toml` row (lines 115, 629; all four walls) and its catalogue rows in
the `explain_*` tables (parity / knob-proofs / scenarios) — **not** `scripts/tip_audit.py`,
`tip_inputs.py`, `tip_stamps.py` or `tip_stamps.json`, which are in **none** of the four input
sets today. `parity` is the wall that watches it because `parity`'s command includes
`harness/tests/test_selftest.py` (the registry agreement) and its declared inputs include
`explain_gates.py`, `explain_provenance.py`, `explain_non_gates.py`. So: adding the `view` target
to the Makefile stales **all four** walls before a single view exists; adding the selftest row
stales all four again; changing `report_facts.py` stales none of them and is exactly the silent
break class (`e201aa01f`). Plan the wall re-reads into the build lane, not after it.

## 7. Proofs and limits

- **Re-derivable by one command:** `uv run python evidence/projection/census.py` rewrites
  `evidence/projection/census.json` and prints the bucket counts, every orphan with class/targets,
  and the four consumer splits. It asserts nothing; it reports.
- **Counts without a count:** the raw buckets above are printed by that one command; the consumer
  splits come from `git grep -l -E <pattern>` (patterns in `evidence/projection/census.py::tool_caps`).
- **Proved here:** enumeration (36 = 22 + 10 + 4), 12-view grouping, four tools' shapes and measured
  page bytes (explain 378 / 17 841 / 1 200 B, tip-audit 403 B, scorecard json 8 706 B), 20 `--json`
  flags, 4 parser sites, 1 774 lines of page halves + 841 lines of view renderers, live wall-input
  membership (12 of 41 modules, plus Makefile/selftest.toml/explain_*).
- **Not proved:** that any named view's `--brief` fits 512 B for views whose page was never
  measured (only explain and tip-audit were); selftest's current brief/full bytes (recorded 5 108 B
  at `e201aa01f`, not re-measured — a `make selftest` run is 90 s); that the 12 views cover every
  row a consumer reads; that any deletion keeps `--full` byte-identical (no implementation yet);
  the exact set of 8 modules that grew the 21 → 29 since the earlier measurement (the tree moved
  and the earlier rule was never written down).

## 8. Build sketch (if approved — not this lane)

1. `scripts/view.py` with `VIEWS` as data and the brief/`--full`/`--json` shape; `make view` target;
   its catalogue row, selftest row and reachable row (the three registrations).
2. First two views with byte-identity proof: `census` (explain's brief 378 B + `--map` 17 841 B) and
   `walls` (tip-audit 403 B) — both already have a brief or full page to diff against.
3. Move the 4 parser sites to `--full`/`--json` (`report_facts.py`, `verify_commit.py`,
   `ops.py`/`ops_types.py`) and prove them red before / green after on the same input.
4. Add views one store at a time (`failures`, `reviews`, `claims`, `adoption`, `taxonomy`, …);
   delete a page-half module only when its view's `--full` diffs byte-identical.
5. Re-read the walls the change staled (`make tip-audit`, then `walls-refresh`) in the same lane.
