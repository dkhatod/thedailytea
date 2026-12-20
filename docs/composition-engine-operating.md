# Operating the engine: commands, proofs and the tests that keep it extensible

**TL;DR:** the operator's page for the composition engine — how to produce and read a paper end to end, what each command proves and cannot prove, how a corpus day resolves, and the `*parameter*` / `*second_consumer*` test convention.

| | |
|---|---|
| **Status** | Current (2 December 2026). The commands and conventions as the tree ships them. |
| **Audience** | A contributor who has read [`composition-engine.md`](composition-engine.md) and now wants to see, shoot or extend a paper. |
| **Source of truth for** | How to produce and read a paper end to end; what each command proves and does not prove; how a corpus day resolves; the `*parameter*` and `*second_consumer*` test convention and the gate that greps it. |

The engine is described in [`composition-engine.md`](composition-engine.md). The style author's
worked examples are in [`style-authoring.md`](style-authoring.md). This file is the operator's page:
what to run, what it tells you, and what it cannot tell you.

## The ways to see a paper

| Command | What it is | What it proves | What it does not prove |
|---|---|---|---|
| `uv run python scripts/page_png.py --day <day> --pages <n,n>` | One page of one night, composed by **this worktree's** engine, shot at the frame's own pixels through the real SvelteKit reader. | The page a reader would see from this code, and which pictures are missing by name. | The whole edition, the reader's chrome, or a night not in the corpus. |
| `uv run python scripts/edition_reel/reel.py warm` | The **network** tier: fills the picture cache from the nights' real picture addresses. | The cache can serve every printed picture offline. | Nothing about the paper: `warm` does not compose. |
| `uv run python scripts/edition_reel/reel.py run` | The **offline** tier: composes (or reuses) each night's bundle, shoots two sheets per night from the cache, diffs the plan against the previous reel, writes the index. | The tree's compose, the visual surface, and what moved since the last reel. | A night the corpus does not hold; anything the picture cache lacks. |
| `uv run python scripts/probes/engine_ab.py --day <day> [--also-desk-free] [--pin <step>]` | One day composed **two ways** (the ladder, and the same ladder pinned to one step or moved by one style parameter), every page of both shot through the reader, and an index that stands the pairs side by side with each change named. | That a change to the engine, the style data or the pin is safe or not *as pages a reader sees*, and what it cost in compositions, seconds and peak memory. | The product's default (nothing is landed); a second day or a second frame in one run; anything the picture cache lacks. |
| `/papers/<slug>/editions/<number>` | The product route: the reader, signed in, with the edition payload and its plan url. | The paper as the reader draws it, end to end, including the frame split and the article overlay. | Storage or scope (read [`auth-and-api.md`](auth-and-api.md)). |
| `GET /v1/editions/{id}/plan?frame=a4[&page=n]` (via `/api/editions/{id}/plan/a4`) | The adapted plan API: the reader projection of the stored plan (ADR-0197), one page or whole, with `Cache-Control: private, max-age=31536000, immutable` and 304 on `If-None-Match`. | That the wire drops judge fields, answers a page slice, and gives another reader 404. | That it draws: the route serves the bytes, the reader draws them; the judge view is the stored row. |
| `/dev/curated?fixture=<name>&pictures=proxy` | The walking skeleton: a plan file drawn by `PagePlanView`, no session, no chrome. | The drawing alone, including the real picture and cut-out proxies with `pictures=proxy`. | Product behaviour: the route is a 404 outside `dev` (`frontend/src/routes/dev/curated/+page.server.ts:32`). |

### `page_png.py`

```bash
uv run python scripts/page_png.py --day live-2026-11-16 --pages 9,10 --frames a4,phone
uv run python scripts/page_png.py --day 2026-11-30 --pages 2 --no-cache --out /tmp/pg1
```

It composes with the real engine and the reel's own cache key, writes the frame plans where the dev
route reads them, and saves each asked page at the frame's own pixels
(`scripts/page_png.py:1-22`). Flags: `--pages`, `--sections`, `--frames` (default `a4,phone`),
`--out`, `--no-cache` (compose into a throwaway directory), `--cache`, `--port`,
`--allow-missing-pictures`, `--fetch-pictures`. Offline by default the shooter serves only the warm
cache; `--fetch-pictures` fetches each missing plan address with up to 2 HTTP(S) GET attempts
(15 s timeout per attempt, so up to ~30 s for a retried URL; retries on timeout, reset, refused,
dns, fetch-failed and HTTP 5xx), a 32 MiB cap per image, and a ceiling of 600 missing addresses per
run (later addresses fail as `budget`). Only image content types with decodable bytes matching the
declared image kind are cached atomically: PNG/JPEG/WebP/GIF/AVIF require magic plus Pillow
`verify()` (a missing Pillow refuses raster bytes as `invalid-image`), and SVG requires a complete,
well-formed XML document whose root is `svg` (no DOCTYPE/ENTITY inside the 32 MiB cap). Loopback,
private, link-local, metadata (169.254.169.254), CGNAT, unique-local, unspecified, multicast,
documentation and reserved addresses are refused after parsing/canonicalizing IPv4
shorthand/octal/hex and DNS resolution; non-ASCII host labels and malformed numeric labels return
`invalid-url` before IDNA/DNS, every redirect target is revalidated through the same check, and the
socket re-resolves and pins an allowed address on connect. Each unavailable URL is printed as
`<name> <hash16> <cause>` (e.g. `http-404`, `http-403`, `timeout`, `content-type`, `invalid-url`,
`invalid-image`, `too-large`, `loopback`, `metadata`, `blocked-address`, `link-local`). The page plan is never composed with missing pictures withheld: a
truly unavailable address draws the reader's stated missing plate, is counted per page, and fails
the run unless `--allow-missing-pictures` is stated. A CSS mask is not in that count — see
[`composition-engine-gaps.md`](composition-engine-gaps.md).

### `engine_ab.py` — the same day, twice

```bash
make engine-ab                                    # the pin at the step the ladder chose
make engine-ab ARGS="--also-desk-free --pin 1"     # both day classes, and the step it did not choose
make engine-ab ARGS="--expect identical"           # an identity claim: red if a compared page moves
make engine-ab ARGS="--restyle fit.scale_steps=[-0.5]"
make engine-ab ARGS="--render-only"             # rebuild the row from costs.json + changes.json
```

It composes the day as the tree ships it (**A**), composes it again with one thing changed (**B**),
shoots every page of both through `page_png`'s own path, and writes `index.html` (pairs, highlighted
rows, the change named with its numbers), `costs.json`, `changes.json` and `README.md` beside the
sheets. The pair axes are the **ladder** (`--pin <step>`, or the step the ladder itself chose) and any
**style parameter** as data (`--restyle PATH=JSON`, validated against the field's type, never a mutation of
the shared style). Both day classes are in play because one corpus day composes into two different
papers: with desks honoured `live-2026-11-16` is 30 pages at step −0.5, desk-free 42 pages at +1 — so
no pair ever compares across them and every label states both axes.

Two independent readings, deliberately: each row's **kind** is read from the plan (`classify`, ordered
rules: page added, stories changed, order, type, text boxes, picture boxes, printed figures, identical) and the
reel's `pixel_changed` row is read from the **PNG bytes**, so a page the classifier calls identical is
checked against what the reader actually drew. The run shoots the same paper twice (the shipped
cache, then a throwaway one) and calls it a **control**: unless those two are byte-identical, "0 pages
differ" says only that the shooter is self-consistent. `--expect control` (the default) fails the run
if it is not, `--expect identical` fails it when any compared page moves, and `--expect none` records
evidence with no verdict. A picture missing from the warm cache is named with its page and fails the
run unless `--allow-missing-pictures`: a page is never silently holed.

What it does not decide: whether a moved page is *worse*. It prices a change and shows it; the
judgement is the reader's (see [`composition-engine-decisions.md`](composition-engine-decisions.md)).

**The row states a saving only with the pages it kept.** The pin at the step the ladder chose is
64 composes / 26.6 s against the fresh shot's 196 / 62.5 s, and it moved 0 of 30 pages; a wrong pin
costs the same 65 and moves seven, so *the saving is the walk, not the step*. A ratio without
`pages differ` beside it is not evidence, and the index prints both in one row.

**A page's space is three numbers, never foot slack alone.** `engine_ab_space.py` reads the
critic's own geometry and states, per page and per paper: **foot** (the empty page under the last
flow box, `measured_slack`), **air** (the sum of the positive gaps *inside* each column, with the
gap at a column's top and the page's foot both excluded) and **hole** (the largest such gap, with
the two primitives it stands between). The owner's ruling turned on exactly this distinction, and
[the table below](#set-11-reconciled) is the row it is made of. `--render-only` rebuilds the
index and the README from `costs.json` and `changes.json` alone — no composition, no shooting, no
measurement — and prints each pair's `foot · air · hole` row beside its `pages differ`, so a lane
quotes that line instead of re-deriving the geometry:

```
pair    desks honoured · 30 pages at step -0.5 vs a ladder pinned to +1 (a step it did not choose): 7 of 30 pages differ
space   A 1800 · 10324 · 492   B 1819 · 10287 · 492   (foot · air · hole px)
```

`--out` defaults to **the checkout the owner reads**, not the directory the script happens to sit
in: from a linked worktree it resolves the main checkout through `git rev-parse --git-common-dir`,
because a worktree's `harness-local/` is a private, gitignored copy where an index nobody opens
lands. `AB_OUT=<dir>` moves it.

### `compose_bench.py` — the bench (`make bench`)

```bash
make bench ARGS=--freeze-pool                    # once: copy the 16-source dev paper's pool (read-only)
make bench                                       # 1 warm-up + 5 issues, median compose span
make bench ARGS="--record --label baseline"      # also write harness/perf/bench.json
make bench ARGS="--dry-run"                      # validate the pool, create no database
```

It times the composer (`work_tick` → `ComposeService.compose`) on a **throwaway** database
`dailytea_bench_<pid>` (created, migrated by `scripts/migrate.py`, dropped unless `--keep`) seeded
from the frozen pool `harness-local/performance/bench/pool.sql` (gitignored; `--freeze-pool`
copies the profile's sources, profile, items and item_versions from the dev DB in a read-only
transaction, no secrets — the `users` row is a placeholder, see below — and no network on the
bench run). `profile_item_seen` is cleared and `next_compose_at` parked ten years out before
every issue (null lets `schedule_due` seed a slot and enqueue an ingest that steals the tick's
single claim); `TDT_TELEMETRY_DIR` points at `/tmp/bench/perf` so
bench spans never reach the lake or `compose-stages` (no `bench` label exists: job ids are
decimal).

**The clock is pinned to the pool, never raw wall time.** `load_pool` ages articles by
`published_at` and `event` items against the clock, and the composer reads the worker tick's
`now` (`worker.py:220`) for the edition date, freshness and the close. The pool's `snapshot_at`
header is the newest `fetched_at` it holds (the day the material was live), and the bench pins
the tick's `now` to it, so a pool copied from a dev DB that last fetched days ago prints the
day it was live and two runs on different days print the same paper. (Re-dating timestamps by
`run_now - snapshot_at` to the wall clock instead was measured flaky: two runs 15 minutes apart
moved every `page_plan` digest and issue 1's `edition_items` hash, because a shift across a
local-midnight boundary moves `age_days`.) A pool with no `snapshot_at` header is refused.

**Flake control:** one warm-up plus `--n` measured issues (default 5), **median** compose span,
never the mean; one bench per run; a **5 % band** (`band()`). `make bench ARGS="--record"` writes
`harness/perf/bench.json` with `schema: tdt.bench.v2`, `compose_ms` per issue, `compose_p50_ms`,
the eight `families` rows (a stage the tree does not record — lane A's `compose.<family>` spans —
is written `measured: false` with the reason, never a zero or a guessed share; a measured row is
`{measured, n, median_ms, share_pct}`, and `share_pct` is **100 × family median / compose
median**, one decimal — `reports_sql/families.py`'s own arithmetic, so the pin's share and the
lake's share are one number; families are nested phases, not a partition, so shares can add past
100 %), `edition_items` (`sha256` of the printed rows in order, `rows`,
`per_issue_sha256`), `page_plan` (`normalized_bytes`, `sha256`, `per_issue_sha256` — the plan
with `edition_id` and edition-derived `cut_id`s replaced by content digests so equality is the
paper's), `pool_sha`, `pool`, `n`, `warmup`, `commit`, **`profile`, `workers`, `cores`** and no
clock-derived field at all (the run's `wall_s` lives in the per-run JSON only). `profile` is the
capacity profile the run was on (`laptop-shared`, `laptop-solo`, `ci`); `workers` is the width
the `auto` worker knob resolved to under that rung — every core, capped by the profile's
`max_njobs`, the same resolution `pytest -n auto` gets — and `cores` is what it started from.
`validate_record` refuses a record missing `n`, `pool_sha`, `profile` or `workers`, so the pin can
never compare a hole across machines. The committed record is the input to C's pin
(`scripts/perf_baseline.json` mirrors these keys: `compose_p50_ms`, family `share_pct`s,
`pool_sha`, `n`, `profile`, `workers`); a changed `pool_sha` means **not comparable**, never green.
The per-run file `harness-local/performance/bench/<label>.json` also carries the per-issue detail
and the wall time.

**What the record's page-side numbers are, said where they are read.** `edition_items.rows` and
`page_plan.normalized_bytes` are the **last** measured issue's, not a sum or a mean:
`per_issue_sha256` carries every issue's digest beside them, and a gate that compares `rows` is
comparing issue N.

**Measured deviations from the design (§1b), kept because they were measured:** the clock is
pinned to the pool's `snapshot_at`, so the re-date delta is zero and `redate_sql` is a no-op in a
bench run (exercised pure in `test_compose_bench.py`); `next_compose_at` is parked **+3650 days**
before every issue rather than set to null (null let `schedule_due` seed a next slot and enqueue
an ingest whose id won the tick's single claim, leaving the bench's own compose pending). Both
are in `scripts/probes/compose_bench.py`'s docstring, which owns them.

**The frozen pool carries no credential.** `--freeze-pool` reads the `users` row for its identity
columns only (`id, timezone, role, onboarded_at` — never `username`, never `password_hash`) and
emits a placeholder name (`tdt_bench_pool`) and a placeholder digest (`!`) that no verifier
accepts, so the pool's `no secrets` claim is literal (`compose_bench_pool.USER_COLUMNS`).
`pool.sql` is gitignored; re-freeze it after this change (delete the old one first — the pool
changes with the tree's schema and with the profile's material).

**Refusals (exit 2, `NOT MEASURED`):** no frozen pool (prints the exact `--freeze-pool`
command); a pool without `snapshot_at`; `--record` with `n < 5`; and recording a summary missing
`n`, `pool_sha`, `profile` or `workers`. It decides nothing about the tree — the answer is the
JSON and the table — and it cannot see: frontend render time, or a difference the page-side hash
does not carry (findings and scores are not in the `edition_items` hash).

### The walk's speed levers (compose-walk-speed-1, 17 Dec 2026)

A compose request keeps one `MeasureMemo` (`backend/app/curated/flow/memo.py`) for its frames:
content-keyed composes, exact identity-keyed block/brief/band measures, one
`Candidate.identity()` per distinct printed shape, a bounded per-process facts memo, and a
bounded identity memo on `state_breaks`. The measured stores are true LRUs (oldest entry
dropped at `MAX_MEASURED`, never a whole-store clear). The content-keyed block render memo
and the pour prefix cache trialled in `compose-prefix-cache-1` were **dropped**: the paired
bench failed the decision rule (median paired per-issue delta +270.5 ms, 3 of 5 issues
regressing), so the tree keeps only the proven non-performance parts below. The critic's
`axis_findings` runs once per frame on the paper that prints (inside
`settle_winner`, before the walk's trace) and a hand-drawn frame's colophon is appended once, on
the settled paper. Independent trials (scale steps, fill rungs, axis trials, editor alternates)
fan out through `backend/app/curated/fanout.py` over forked copies of the warm worker process,
collected in the walk's order and reaped in `finally`; a child answers within `RECV_TIMEOUT_S`
(`TimeoutError`) and no child outlives the parent (daemons). Width cannot move the printed
paper (`test_curated_flow_fanout.py::test_width_invariance_is_an_invariant_for_the_walk`, widths
1/2/4/8 identical bytes). Width resolves explicit > `TDT_COMPOSE_WORKERS` >
`Settings.compose_workers` (a value in `.env`) > the capacity profile's rung
(`harness/harness.toml`). Peak RSS per worker is measured on the frozen bench pool
(`pool_sha 3227f638`, 17 Dec 2026, widths 1/2/4/8, n=1 warm issue, 50 ms poll): parent
428–469 MB, a fan-out child 297–302 MB at widths 2/4/8 (so the 8-worker cap bounds the product);
data in `records/studies/data/compose-prefix-cache-1/c5_rss.json`. The measured ladder and
proofs live in `records/studies/compose-walk-10x-2026-12-17.md`; the bench is unchanged.

**Anytime guard (`book.compose(..., deadline_s=...)`).** `flow/budget.py` carries an internal
deadline for one compose call. It is checked only at loop heads — a walk step, a settle pass,
a fill-ladder window start (and never inside a started fill window, so R10 holds: a below-target
rung kept by a window is never a mid-scan cut) — and a stop states one structured
`layout.budget_expired {stage, steps}` reason per stopped stage, with the best whole paper
completed so far. With no deadline (or one not reached) the result is byte-identical to the
full search; `test_curated_budget.py` pins both the identity and the forced-budget reason.

### Set 11, reconciled

The owner judged set 11, which is `changes.json` **pair index 2** (the index numbers it **3**),
`desks-ladder → desks-pin+1`: **7 of 30 pages differ**. Pair 0 is the accepted pin,
`desks-ladder → desks-pin-0.5`, where the two panes must be identical — that identity is the
point of the pair, not a property of the paper.

| pair | panes | foot · air · hole (A) | foot · air · hole (B) | pages differ |
|---|---|---|---|---|
| 0 · the step the ladder chose | identical by construction | 1800 · 10324 · 492 | 1800 · 10324 · 492 | 0 of 30 |
| **2 · the step it did not choose (set 11)** | **the judged pair** | **1800 · 10324 · 492** | **1819 · 10287 · 492** | **7 of 30** |
| 2 · page 11 of that pair | the two panes, one page | 12 · 91 · 19 | 1 · 108 · 36 | moved |

The rejected pane leaves **less** foot (1 px against 12) and **more** air and a **bigger hole**
(108 against 91; 36 against 19, the gap between `3? No, +, ++` and the body under it). That is the
ruling's own shape — foot slack alone recommends the page the owner refused — at the size it
actually has.

**Which of the two earlier readings was wrong.** The first report's *foot* pair (12 px against
1 px) is pair 2's page 11 and reproduces exactly; its air and hole (128 against 187; 15 against 83)
reproduce in **no** stored plan — 0 of the 1,148 cached plans of this corpus carry (foot 12, air
128) or (foot 1, air 187), under either the pairwise measure here or the earlier merged-ink one
(`evidence/slack/air.py`). Those two numbers were therefore never this page's. The landing report
was wrong differently: it measured the pin pairs, where both panes are the same bytes, and quoted
their `1800 · 10324 · 492` as the set-11 row — true of pair 0, false of pair 2, whose B pane is
`1819 · 10287 · 492`. Both readings are one mistake wearing two coats: **a row was quoted without
saying which pair it came from.** Every row above names its pair and its page, and
`--render-only` prints the pair line.

Reproduce it from the stored plans alone (`--render-only` needs no compose; the page row is in
`changes.json` under `pairs[2].rows`, `n: 11`):

```bash
make engine-ab ARGS="--render-only"       # the pair rows, foot · air · hole beside pages differ
```

### The reel

```bash
make reel REEL_MODE=warm   # the network tier
make reel                  # the offline tier
make reel REEL_MODE=serve  # open the latest reel
```

`warm` is the explicit network command; `run` is offline and never fetches. Two tiers exist so a
review never depends on the network (`scripts/edition_reel/reel.py:1-6`). `run` writes to
`harness-local/evidence/edition-reel/latest` by default.

### The edition route and the plan API

The product route loads the edition, the reader's prefs and — when a compose failed — the reason it
failed (`frontend/src/routes/papers/[slug]/editions/[number]/+page.server.ts`). A curated edition
carries only a `planUrl`; the plan itself is fetched after the reader mounts, from
`/api/editions/<id>/plan/a4`, which asks the internal API's `/plan/wire` endpoint as the signed-in
reader and streams the gzip-9 bytes stored at publish (`frontend/src/lib/server/editions.ts:112,137-140`;
`frontend/src/routes/api/editions/[id]/plan/[frame]/+server.ts`). The router asks `?page=1` first
and streams the rest per page; a frame switch is one whole-plan read. The reader asks for `phone`
instead when the viewport is narrower than 700 px (`frontend/src/lib/reader/state.svelte.ts:840,843`).

The wire is the reader projection (`backend/app/services/reader_plan.py`, ADR-0197), not the stored
row: the stored row stays the judge/critic artifact and is never re-validated. The writer's contract
gates what is stored; the wire drops judge fields and removed legacy fields instead of refusing the
read (`backend/app/api/v1/editions.py`).

## Corpus day resolution: the trap

A day can be named by a corpus name (`live-2026-11-16`) or by a bare date (`2026-11-30`), and the two
resolvers are not the same:

- `page_png.py` looks a name up in `real`, `refetched`, `measured`, `nightly`, **in that order**, then
  matches a date against `day-<date>` and `*-<date>*` in every directory. Exactly one match wins; two
  matches is an error that lists them, never a guess (`scripts/page_png.py:53,77-101`).
- `reel.py` reads only `day-*.json`, takes each file's **stem**, and a `--days` entry must equal that
  stem exactly. A hashed night is `day-2026-12-02@9d0c627befb1` — the date alone will not match
  (`scripts/edition_reel/reel.py:60-79`).

Consequences: a bare date that exists in both `measured` and `nightly` resolves to **measured** in
`page_png.py`; and a date argument copied from a `page_png` run may silently name no day in `reel.py`.
Print the resolved name — both tools print it — before comparing two runs.

## The tests that keep the engine extensible

Two test names are a **land gate**, not a style preference. When a lane changes the engine's forms,
style or contracts, `harness-local/agent-workflow/land.sh` reads the added test names and refuses
unless one contains `parameter` and one matches `second_(consumer|desk|source)` or `another_(desk|source)`
(`harness-local/agent-workflow/land.sh:46-55`). A byte-identical refactor or a pure bug fix may pass
with `EXT_WAIVER="<reason>"`, and the reason is logged.

- **The parameter test.** Change only data (one style row), and assert the composed paper changes. It is the
  falsifier for "choices are data": if the paper does not move, the value is still a constant in code.
  Examples: `backend/tests/test_curated_page_compositions.py:74`
  (`test_parameter_a_desk_row_chooses_its_page_composition`), `backend/tests/test_shot_consumers.py:68`
  (`test_parameter_shot_preference_changes_the_crop`).
- **The second-consumer test.** Another desk or source uses the same mechanism with data only, and the
  paper still composes. It is the falsifier for "the mechanism is general": if the second consumer needs
  code, the mechanism is a one-desk branch with a name.

Both are cheap to write and expensive to skip: they are the difference between a style system and a
pile of special cases. A lane that cannot honestly write one states the waiver; inventing a test to
satisfy the grep hides a hardcoded path.

## Extending the engine without code

The rule: a new desk, form, block, number or word is a **row**, not a branch.

| You want | Where the row goes | Then prove it |
|---|---|---|
| A new desk, or a desk's page compositions | `backend/app/curated/styles/magazine/desks.json` (`DeskRecord`, `DeskComposition`) | A parameter test on that row, a second-consumer test on another desk, and a `page_png` shot. |
| A new form for a route | `forms.json` (route, rungs, predicates), `blocks.json` (the blocks it draws), `effects.json` if it needs a new look | The same three, plus a fit refusal when the form does not fit. |
| A new house value | `tokens.json` (colour, grid, type role, floor, spacing) | The reference resolves; a missing reference raises with its path. |
| A new picture treatment | `rules.json` / the picture contract's rows | The parameter test moves the printed crop or tone. |

[`style-authoring.md`](style-authoring.md) has four worked examples and the error each mistake prints.
The contracts that gate a style are in `backend/app/curated/contracts/` (the `Style` model, `rules.py`,
`form_route.py`, `form_recipe.py`, `effect_recipe.py`, `desk_records.py`).

## What "green" means here

`make verify-fast` runs ruff, pyrefly, import-linter, the backend and harness fast tests and
svelte-check; `make verify-full` adds the slow tests, Vitest and Playwright; `make verify-docs` runs
the harness seam check, `scrub` and the harness tests (`Makefile::verify-docs`). CI runs the
Playwright `@smoke` subset on a pull request, and the full verification — the slow Python lane,
Vitest and the CI-eligible Playwright suite — nightly (`nightly.yml`); the files `testIgnore` drops
(reader, gestures, page geometry) stay local-only by design.

On this tip `make verify-docs` (BASE defaults to `origin/main`) is red on findings that are
pre-existing and not yours — read the finding before assuming your diff made it. Measured at
`c0ca5ef29`: the seam check's `uv run lint-imports` breaks *the curated flow pours with the
typesetter only* (`app.curated.flow` imports `app.curated.styles`); `uv run harness/bin/harness.py
scrub` prints 6 home-path findings, all in `evidence/worklogs/lanes/` and
`scripts/tests/test_arm_trace.py`; and `uv run pytest harness/tests -q` is 1 failed, 1087 passed,
1 skipped — `test_product_facts.py::test_the_product_fact_count_only_falls`
(`harness/bin/tdt_test_visibility` 99 occurrences against a pin of 96). The other steps
(`check_doc_citations`, `adr_index --check`, `harness_docs`, `vocab`) pass.

The suite is not all green on this tip. The known red tests, with node ids and the reason each is
expected, are listed in [`composition-engine-gaps.md`](composition-engine-gaps.md) under GAP-09. Do
not treat a red there as your regression, and do not fix it in a lane that does not own it.
