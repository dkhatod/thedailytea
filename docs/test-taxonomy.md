# The deletion queue, its denominator, and the ratchet over it

**TL;DR:** the deletion queue as a reviewed file, its headline read at its own denominator, and a ratchet over the queue; [Test value](test-value.md) owns the four-signal value model and five classes.

<!-- Ready for the manager to place. Linked from docs/README.md's task table. -->

[Test value](test-value.md) already owns the taxonomy and the rule: four measured signals — a
**unique kill**, a **defect catch**, a **refusal code** a reader is shown, and a `declare` reason —
sort every test into five classes. This page does not restate that model or add a sixth class. It
covers the three things the model cannot give itself: the queue as a reviewed file, the headline
read at its own denominator, and a ratchet over the queue.

```sh
make test-taxonomy                     # signals, classes, the headline, the queue, the controls
make test-taxonomy ARGS=--queue        # rewrite the committed queue (the only map-needing command)
make test-taxonomy ARGS=--check        # the ratchet alone; exit 1 on red
make test-taxonomy ARGS=--propose      # which modules to map next, with measured cost
```

**Nothing is deleted by any of this.** The queue is a list an owner rules on. `make test-value
ARGS=--deletion-queue` shows every redundant/unproven row from the live measurement *before* the
taxonomy's detector gate (501 today → 414 committed: 0 redundant + 501 unproven live, the 87
extra unproven rows are dropped by the gate) with their rule, evidence and candidate lead;
this page owns the committed queue, its pin and the ratchet over it.

## The five classes, and what the deletion rule does with each

| class | what it means | deletion rule |
|---|---|---|
| `load-bearing` | a unique kill, a defect catch, a refusal code, or a declared reason earns it | **never queued** — something measured names what it protects |
| `redundant` | a body-identical twin (same canonical AST body and kill-set) whose costlier/unknown-cost side is named | **queued** — the named body twin already holds the kill |
| `unproven` | inside a module a kill map covers, and no signal earned it; a kill-set subset or shadow with a different body is only a candidate lead in `unseen`, never a warrant | **queued** — this is the mirror of the code: it fails with the code, passes with the code, and no reader sees the difference |
| `declared` | exempted by a comment that states a reason | **never queued** — a declaration without a reason exempts nothing |
| `unmeasured` | no kill map reaches this file: the model is blind here, not exonerating | **never queued, and never pinned** — this class may fall only by measuring a module |

## The headline is `unmeasured`

The 14 Dec complete run read:

```
load-bearing 388 · redundant 9 · declared 0 · unproven 168 · unmeasured 6 602     of 7 167
```

Read alone, "9 redundant" suggests a lean suite. Read with its denominator it is the opposite: nine
known mirrors, and **92 % of the suite that no signal can judge at all** — because two of the app's
modules had a kill map. A value model's coverage is its bottleneck, not its arithmetic.

After six more maps were added on 16 Dec (11 modules, 114 mutants, 111 judged, 46 killed, 47
detector files), the live measurement on the 9 243-nodeid collection of that tree reads:

```
load-bearing 386 · redundant 261 · declared 0 · unproven 1 012 · unmeasured 7 584   of 9 243
```

Still **82 % blind**. That is the whole finding: the mirror count moved 22 → 34 → 208 → 417 → 416
→ 414 → 637 as modules were mapped (the last rise 414 → 637 is six maps landing together: 611
under `backend/tests` and a new root, 26 under `scripts/tests`), each rise because more tests became
*judgeable*, not because the suite got worse, and the falls because exact duplicates were deleted —
while the unmeasured share went 94 % → 90 % → 82 %, which is what "the queue is an upper bound"
means in practice. Quote these next to the map count, because the queue is a function of it.

`make test-taxonomy` therefore prints the mirror count and the unmeasured count together or not at
all, and a test pins that they cannot be separated. The queue is an *upper bound on known mirrors*,
never a measure of suite quality.

## The kill map is the bottleneck, and it is machine-local

**The map is reproducible, which is why its denominator can be quoted.** Two independent runs of
the `matte.py` probe — one at an older commit, one on this tree — produced identical verdicts and
identical killer lists for all twelve mutants (82.8 s and 88.7 s). Two of the twelve are excluded as
`invalid` because the mutant stops the module importing, so the denominator is **10 judged of 12
catalogued**. Every map records the sha256 of the file it measured, and a test asserts it still
matches: if `matte.py` changes and nobody re-probes, the queue's denominator becomes expired
evidence — which nothing else would notice, because the ratchet reads the queue without touching the
module.

`make test-value` exits 2 in a fresh worktree: no kill map was found. Mapping is deliberately not
automatic — `mutation_probe.py` writes files in place and restores them by sha — and the maps live
under `.cache/tdt-visibility/`, which git does not carry. The maps that *do* travel with the repo
are in `harness/report/sources/kill-map/`, and `make test-taxonomy` reads those by default so a
fresh clone measures something instead of refusing.

Today that is **eleven** modules (`matte.py`, `picture_quality.py`, `layouts.py`, `picture_scope.py`,
`source_tag_report.py`, and the six added 16 Dec: `main.py`, `services/compose.py`, `config.py`,
`worker.py`, `core/auth/service.py`, `api/v1/onboarding.py` — 111 judged mutants between them, 46
killed). `core/auth/service.py` and `api/v1/onboarding.py` judged 20 mutants and killed **none**:
detection holes, no queue row. What the queue therefore cannot see, stated precisely:

* every test in `harness/tests` — no map covers a module those tests assert, so all of them are
  `unmeasured`, and none is queued; in `scripts/tests` two files (`test_config_explain.py`,
  `test_kit_receipts.py`) import `app.config`, so the 26 judgeable rows there are pinned
  separately and the rest of the root is still unseen;
* every `backend/tests` file that ran a mutant of `matte.py` but never **killed** one — those files
  are unmapped in the only sense that matters, and `detectors` keeps them out. Without that gate
  the queue would be a function of which module someone happened to map;
* any break in a mapped module that its own mutants do not express — `matte.py` has 12 catalogued
  of which 10 are judgeable, because two stop the module importing.

**`detectors` is file-granular, and that is the loudest caveat here.** A file whose *one* test
noticed a break makes every test in it judgeable. One map made that concrete: adding
`backend/app/core/picture_quality.py` (8 judged, 4 killed) took the queue from **34 to 208**, because
**15 test files** killed one of its mutants.

**The queue size is a function of how many modules are mapped** — measured, not inferred. Removing
the `layouts.json` map returns the queue to exactly **208**; restoring it returns **417**. Mapping
`layouts.py` (6 mutants, 3 killed) doubled `redundant` 65 → 149 **without a single test changing**. A
rise after a new map is expected and is not a regression; a rise with no new map is, and that is what
the pin detects. The pin's own reason field says this, so the next lane does not read 417 as a
verdict on the suite.

**The evidence behind each row is thin, and the first number quoted here was too kind.** Every row
carries `judged by: <module>×N`, where N is how many *distinct* mutants of that map **its own file**
noticed. Counted correctly:

```
rows by how many distinct mutants their file noticed:
    >=1: 637   >=2: 411   >=3: 277   >=5: 207
```

**226 of the 637 rows (35 %) rest on their file noticing exactly one mutant** — a sibling noticed the
break, not the test — and 207 rest on five or more. Read a low-share row as *not contradicted*,
not as a proved mirror. **The subset-rule tightening makes `redundant` a body-identical twin
only:** the 261 rows that read `redundant` at 637 under the old rule (13 named kill-set twins and
248 `subset` rows) were a false warrant — in 82 of the subset rows the test's **own** distinct
kills are exactly one mutant (49 of them the keeper
`test_an_animation_is_measured_from_the_files_own_frames`, 19 `test_healthz_is_liveness`), the
generic-mutant pattern a `subset` row must not be trusted on — and are now `unproven`
candidates, with a kill-set subset or shadow reported as `candidate replacement only:` in
`unseen`. The queue re-derived at the merged tip is **0 redundant + 637 unproven** (both classes
queue, so the pin holds). An earlier revision of this page said 54, because `kill_share` counted
killer nodeids rather than distinct mutants: a mutant killed by three tests in one file added three
to that file's share, which inflated every number and hid precisely the weak rows an owner needs to
see first. The bug was found by printing the distribution and seeing a share of 97 against a map that
judged 44. A second implementation recounting from the raw maps agrees with the committed file on
every row. The recount at 637 rows keeps the same method: 226 weak, 411 at two or more.

Narrowing the rule from the file to the test needs per-test line ranges. That machinery **exists**
— `test_coverage(run_id, nodeid, source_file, line_ranges, sha, runner)` is in the lake, and
`mutation_probe` already prefers it over the importer fallback when a module has rows. What is
missing is data: the table holds **7 rows, all synthetic fixtures** (`t::one`, `ranges=[1, 2]`),
against 8 885 real nodeids, and three of the five `coverage_runs` failed. So 0 of 8 885 tests have
a recorded range and every map in this repo falls back to importers. Populating it is the cheapest
available upgrade to this gate:

```sh
TDT_COVERAGE_NIGHTLY=1 uv run python harness/bin/observe run coverage -- uv run pytest <files>
```

Do not add `-p no:cacheprovider` to that pytest call. It disables the plugin that defines
`cache_dir`, the repo's pytest config sets `cache_dir`, and the run dies in 0.6 s with
`ERROR: Unknown config option: cache_dir` — `exit 4`, 191 tests `not_run`, nothing measured. That
is how the first attempt here failed.

**They exist now, for 248 modules.** A coverage run over the fifteen `picture_quality` detector
files recorded **1 645 rows over 248 modules** — every test that executed a line of a module, which
is the map `detectors` was missing. The observer wrapping the run still reported `unknown`
(`observation_not_green`, exit 2) while all **191 tests passed** and the ranges landed: the wrapper
refused to certify its own observation, so read the table, not the exit code.

Consequence for this queue: a map taken *before* that run chose its tests by "every file that
imports the module"; a map taken *after* chooses the tests that executed the mutated line. Those are
not the same measurement, so a committed map whose module now has ranges is **stale** and must be
re-taken.

**What actually guards a stale or ambiguous map** — no test forces `source=lake`, because that
counter-rule was falsified by the very next measurement (see `matte.py` below, where the lake made a
map worse). The guards are about ambiguity and expiry, not about which source was chosen:

| guard | where | what it reds on |
|---|---|---|
| `map_drift` | `--check` | a map on disk the queue was not built from; a map whose `file_sha256` changed; a map the queue records that has since gone |
| `test_each_module_has_exactly_one_map_document` | `scripts/tests` | two documents for one module — one silently shadows the other |
| `test_the_committed_map_still_measures_todays_file` | `scripts/tests` | a map whose module's bytes no longer match the sha it recorded (skips while that module is being mutated in place) |
| `test_every_map_records_how_it_chose_its_tests` | `scripts/tests` | a map that does not say `lake` or `importers`, so a reader cannot tell a measurement from a neighbourhood |

A reader can therefore always see *which* source produced a map and whether it is current; deciding
that an importers map should be re-taken from the lake is a judgement, and this lane has one measured
case where that judgement was wrong.

**Re-taking every covered map was tried and is not automatically better.** `matte.py` was covered
too — incidentally, by the same picture tests — and a lake-based re-take produced **12 mutants, all
12 survived**, because the lake holds only the lines those unrelated tests happened to execute, so
`select_files` found no test for most mutant sites (`ran 0 file(s) green: none`). Its importers map
kills 9 of 10. `source=lake` is better exactly when the lake covers the lines being mutated, and this
lake does not for matte.

Worse, that bad re-take **shadowed** the good map: it landed at
`kill-map/backend/app/core/matte.json` while the committed one is `kill-map/matte.json`, and
`kill_map.maps` keeps one document per module and prefers the module-path layout. The report said
matte had no detection — false — while the good map sat there unread. Deleted the shadow; a test now
asserts one document per module, because a duplicate is not a duplicate, it is a silent vote.

Re-taking `picture_quality.py` measured the difference, and it was **not** the one predicted. The map
now reads `mapping from lake`, ran **191 tests per mutant** instead of every importer, and produced
**3 mutants killed by exactly one test** where the importer-built map had none — a real gain in
resolution, since those unique kills are load-bearing tests the old map could not see at all. But the
detector *file* set was identical: the same fifteen files, each of which does kill a mutant. So the
queue stayed at 208 and the pin did not move. Those fifteen files are genuine detectors; the `×1`
rows are tests sharing a file with the one test that noticed a single mutant.

Until the re-take lands, `×1` is deliberate and the pin carries the caveat rather than hiding it.

### Which modules to map next

`make test-taxonomy ARGS=--propose` ranks app modules by test files that name them × commits that
touched them in 180 days, and prints the mutation catalogue's size beside that priority. The cost
column is **measured**, never estimated, because the mapped modules differ by two orders of
magnitude — an estimate would be wrong for whichever one an owner picked first:

| module | measured cost | mutants judged | detector files |
|---|---|---|---|
| `backend/app/core/matte.py` | 82.8 s | 10 | 3 |
| `backend/app/services/picture_scope.py` | 22.3 s | 10 (8 killed, 80 %) | 1 |
| `backend/app/services/source_tag_report.py` | 14.2 s | 10 | 0 |
| `backend/app/core/weather_prefs.py` | 1.9 s | 1 | 1 |
| `backend/app/core/item_versions.py` | ~0 s | 1 | 0 |
| `backend/app/config.py` (59 importers) | 281 s / 344 s wall | 12 (10 killed) | 15 |
| `backend/app/main.py` (12 importers) | 157 s / 200 s wall | 11 judged (8 killed, 1 invalid) | 8 |
| `backend/app/services/compose.py` (37 importers) | 71 s / 113 s wall | 12 (1 killed) | 1 |
| `backend/app/worker.py` (15 importers) | 50 s / 89 s wall | 12 (3 killed) | 5 |
| `backend/app/core/auth/service.py` (10 importers) | 37 s / 76 s wall | 12 (0 killed) | 0 |
| `backend/app/api/v1/onboarding.py` (11 importers) | 47 s / 76 s wall | 8 (0 killed) | 0 |

**The baseline gate is the importers' runtime, not only their count.** On 16 Dec: 59 importers
(`config.py`) baselined green in 27 s; 70, 85, 132 and 185 (`pictures.py`, `composition.py`,
`editor/edition_plan.py`, `blocks.py`) timed out past 65 s, and `contents.py` (6 importers) also timed out —
so few importers are necessary and not sufficient. `main.py`'s map was built `source=importers`: the
shared lake held only the six synthetic `t::one` / `[1, 2]` fixture rows for it, so the probe read a
fixture-free copy of the lake (shared lake untouched) rather than mapping 0 files.

**Churn is not the whole ranking, and the catalogue is what corrects it.** 34 app modules have
*nothing the mutation catalogue can break*, so a probe on them returns `0 of 0 judged` and buys
nothing at any price — `backend/app/core/retention.py` is a `frozenset` of table names and measures
zero in 33 s. The sharpest example is `backend/app/composition/layout.py`: the highest churn × reach
in the whole tree (11 test files × 15 commits) and **0 mutable constructs**. `--propose` sorts those
last and labels them `CANNOT BE MEASURED`, so the top of the list is spent on modules a map can
actually judge.

A full pass at the top of that ranking is hours, not minutes, and a module that yields one mutant
buys almost nothing: the denominator is what a map is worth, so prefer fewer modules with denser
mutation sets over more modules with `--max 1`.

**And the baseline is the second gate.** A probe first runs every test that imports the module, to
prove the tree is green before it breaks anything. Two of the eight modules tried here never got
that far — `pytest exit 124`, the baseline timed out — so a map was impossible at any `--max`:

| module | test files importing it | outcome |
|---|---|---|
| `backend/app/core/weather_prefs.py` | 2 | green, 1.9 s, 1 mutant judged |
| `backend/app/core/picture_quality.py` | 10 | green, 91 s, 8 judged — then re-taken from the lake at 59 s |
| `backend/app/services/source_tag_report.py` | 1 | green, 14.2 s, 10 judged, **0 killed** |
| `backend/app/services/picture_scope.py` | 1 | green, 22.3 s, 10 judged, 8 killed |
| `backend/app/services/layouts.py` | 11 | green, 17.9 s, 6 judged, 3 killed, 7 detector files |
| `backend/app/core/matte.py` | 12 | green, 82.8 s, 10 judged |
| `backend/app/curated/flow/book.py` | 89 | **baseline timeout** (`exit 124`) |
| `backend/app/curated/contracts/facts.py` | 247 | **baseline timeout** (`exit 124`) |

Seven modules below thirteen importers went green; two above eighty-nine did not. Nothing between
thirteen and eighty-nine was measured, so "roughly a dozen" is a bracket, not a threshold.

`layouts.py` (11 importers) was first reported **unknown** here, because it was batched with
`picture_quality` by a command whose output was piped through a `grep` that hid both the exit code
and the reason. Re-run alone, unfiltered, it went green in 17.9 s and produced the last map —
6 mutants, 3 killed, 7 detector files. Do not pipe a probe through a filter that can hide its
refusal: redirect to a file and read the file. That mistake cost two diagnostics in this lane.

So a module is worth a map when it has something to mutate **and** few enough importers to baseline
green inside `--timeout` (default 60 s) — that is the flag `mutation_probe.baseline` is given;
`--deadline` bounds the mutation loop that follows, so raising it does not rescue a baseline that
overruns. The `exit 124` above is our own sentinel (`proc.TIMEOUT`, the value coreutils' `timeout`
uses), not a pytest exit code. Both failures restored their bytes and left no residue. The practical
target is a module under roughly a dozen importers — which is why every map that exists is a small
module: the modules with the most churn in this repo are the ones a line-mutation probe cannot
measure cheaply, and that, not the arithmetic, is why 90 % of the suite is unmeasured.

### The denominator breathes; the pin does not

Two things move the nodeid total, and neither is the suite changing. Both were measured here.

**A collection taken during a probe is short.** `mutation_probe` writes a residue marker, then
mutates a module **in place**, so a pytest collection running at that moment sees a repository that
is briefly not itself and the tests importing that module lose their cases. `scripts/tests` read
**1 488** and **1 507** while probes ran, against a clean **1 514** read four times — including once
with `.cache/` removed, to rule artefacts out. The marker is the only signal that says a collection
is untrustworthy in this way, so `make test-taxonomy` prints it as its own state and marks it
`ABSENT` while one stands.

**A per-root collection overwrites the whole-tree cache.** `value_signals.collect` writes one
`collected.json` per call with whatever roots it was given, and `read_collected` does not check
which. Collecting one directory — the cheap way to measure it — silently replaces the cache with a
partial one, and every reader after it judges a fraction of the suite without saying so. After three
per-root runs the cache held **1 514 of 8 885**. The roots are in the file, so the check is free:
the tool now marks a partial cache `ABSENT` and names the roots it is missing.

The queue count never moved through any of it — 34 at 8 859, at 8 885, and with the cache removed.
That is the right pair of properties, and it is why the pin is on the queue rather than on the suite:
`judged_tests` is recorded as context, and a number that moves with a cache or a running probe cannot
gate a commit.

## Absence is not a zero

* a row is queued only when its class is `unproven` or `redundant` — a kill map *reached* its file.
  `points == 0` alone would queue every test in the tree;
* each signal prints `MEASURED n` or `ABSENT` with the command that builds it, never `0`, and
  `--queue` refuses (exit 2) rather than writing a queue from a blind tree;
* the committed queue carries the map's own denominator beside the claim it supports, so "no unique
  kill among 10 judged mutants of one module" can never be read as "no unique kill".

**And `cost`, the fourth signal, is measured now too.** It was `ABSENT` early in this lane —
26 680 lake rows, none carrying a duration — so the queue could not be ranked by cost and every row
printed "cost unknown (never cheap)". The shared lake
(`.cache/tdt-visibility/visibility.duckdb` at the main checkout) now holds **143 612 rows, 4 411
tests with a duration**; **609 of the 637 committed queue rows carry `seconds`**, and the queue is
ranked dearest-first (4.10 s, 1.82 s, …) instead of alphabetically. The rest still print "cost
unknown", which is never treated as cheap. Regenerate with `--lake` **and** `--memory` pointing at
the shared cache: a worktree without the lake wrote `signals.cost.present: false` and 416
`seconds: null` rows while the pin still held. The recorded cost signal is now checked on its own —
`--check` reds when `signals.cost.present` is not true or 0 rows carry a duration, and `--queue`
refuses (exit 2) rather than writing a queue whose cost signal is absent.

The committed queue also records the sha256 of every map it was built from, and the ratchet compares
that against the maps that ship in `harness/report/sources/kill-map/`. Without it `--check` is green
on a stale file — it compares committed numbers with committed pins, and both stay put when a new map
lands. That is not hypothetical: `picture_scope.py` landed a second map, a fresh measurement read 34
mirrors against a pin of 22, and `--check` still said green until the audit was added.

**The pin has risen once by measurement and fallen twice, all on 16 Dec.** Six maps added 16 Dec
raised it `414 -> 637` (611 `backend/tests` + a new `scripts/tests` pin of 26; 67 more judged
mutants; `config.py` alone added 15 detector files and two of the six killed nothing). The two
falls: `417 -> 416`: the legacy-height duplicate in
`backend/tests/test_layout_height.py` was deleted as an exact duplicate of
`test_the_default_preset_is_valid` in `backend/tests/test_layout_service.py`
(both call `validate_layout(DEFAULT_LAYOUT)`), and its `KNOWN_UNASSERTED` census entry went with it.
Then `416 -> 414`: two more exact duplicates that the first pass left, both found only by reading
bodies rather than the kill-sets — the third `validate_layout(DEFAULT_LAYOUT)` copy in
`backend/tests/test_layout_look_width.py` (`test_a_legacy_block_with_neither_key_still_saves`, its
census entry went too; `test_the_default_preset_is_valid` stays), and
`test_a_photograph_like_ground_states_no_box` in `backend/tests/test_picture_facts_10.py`, whose
fixture (`photograph_like`) and assertion are byte-identical to
`test_a_plain_picture_states_no_baked_text` in `test_picture_facts_9.py` (that copy stays: set 10 skips
without the OCR model, set 9 does not). The pin in `scripts/test_taxonomy.py`, the committed queue and
`make test-taxonomy ARGS=--check` all moved together; the suite stayed green.

**A kill-set shadow is a candidate, not a redundancy warrant.** The 146 `redundant` rows that
rested on a single generic mutant (`negate` in `picture_quality.py` at line 213 for 49, `cmp` in
`layouts.py` at lines 174 and 198 for 79, `cmp` in `matte.py` at line 204 for 6, the 12 chained
rows, and the app-import mutants of `config.py`/`main.py` that any test importing the app kills)
were a false warrant and are now `unproven` candidates: a redundancy warrant is accepted only for
a **body-identical twin** (same canonical AST body and kill-set), and a kill-set subset or shadow
with a different body is reported as `candidate replacement only:` in `unseen`. The queue was
re-derived at the merged tip: **0 redundant + 637 unproven** (both classes queue, so the pin is
unchanged; the move is class honesty, not deletion).

## The ratchet, and what it refuses to pin

`PINNED` in `scripts/test_taxonomy.py` holds one number per test root for the **queue**, with the
reason it is that number. `scripts/tests/test_taxonomy.py` reads the committed queue, so it runs on
a fresh clone with no `.cache/`:

* **red when a root's queue grew** — a signal that used to rescue a test stopped rescuing it;
* **red when it shrank below the pin** — an entry healed, and the descent is a commit that lowers
  the pin and regenerates the file (and deletes the entry once it reaches 0);
* **red when the file and the code disagree about a pin**, so neither is treated as the measurement;
* **red on a queued row outside a pinned root**, or whose own evidence is not all four signals
  measured-absent — a hand-edit cannot smuggle a real test into the list;
* **never a pin on `unmeasured`**. A pin there would make blindness a budget, and the cheapest way
  to satisfy it would be deleting tests instead of mapping a module. `PINNED_UNMEASURED` names those
  roots and prints beside every pin, so a green ratchet is never read as a lean suite.

Five controls are pinned with it — one per rescue path (`unique`, `defect`, `code`, `unmeasured`)
plus a fifth that is `declared` when the tree declares anything and the detector gate otherwise —
and every one is asserted absent from the queue. A rule that cannot exclude is a delete-everything
button, and a queue of nine known mirrors is easiest to mistake for one.
