---
governs: scripts/test_value.py scripts/value_report.py scripts/mutation_probe.py scripts/defect_replay.py
verified: 2026-12-16
---

# What is a test worth? — the value model that makes pruning a measurement

**TL;DR:** the four-signal test value model behind `make test-value` — green means all four signals were read and every row names its rule; it prints candidates and never deletes.

Run `make test-value` (or `uv run python scripts/test_value.py --report`). **Green means all four
signals were read and every row names the rule that classified it.** Exit 2 means a signal is
missing and the message names the command that builds it — an absent signal is never a zero.
Nothing is ever deleted by this tool. It prints candidates; a deletion is a separate, reviewed act.

## The principle (this is the enforceable part)

A test earns its place by one of four things, and a fifth case is *not an accusation*:

| it earns its place because | measured by | how it can be wrong |
|---|---|---|
| (a) it kills a mutant **no other test** kills | `scripts/mutation_probe.py <module> --keep-kills <dir>` | the map is only as good as its sample, and `-x` makes every kill look unique — the flag runs without `-x` and records every killer |
| (b) it catches a **shipped defect** replayed from an old fix | `scripts/defect_corpus.json` (`defect_replay.py`) | corpora go stale: a nodeid that no longer exists is counted as `stale`, never as a catch |
| (c) it asserts a **refusal code** a reader is shown | `backend/tests/test_reason_coverage.py` (reused, not copied) | two tests asserting one sentence are two witnesses; a literal outside every test function belongs to the file and is labelled `file` |
| (d) it **declares** itself smoke/perf/oracle with a reason | `# test-value: declare smoke — why`, read from a real `tokenize` comment | the reason is a claim, not proof; a declaration inside a string literal is not a declaration |

A test with none of these, **inside a module a kill map covers**, is *unproven*. A test none of
these reach **because no kill map covers its module** is *unmeasured*: the model is blind there,
and calling it unproven would build a deletion list out of blindness. Every unproven and unmeasured
row carries `unseen`: the sentences stating what the model could not see.

Classes, one per row: `load-bearing` · `redundant` (a body-identical twin — same canonical AST
body and same kill-set — whose keeper is chosen by known-and-lower cost) · `declared` · `unproven` ·
`unmeasured`. A strict-subset or same-kill-set test with a **different body** is only a *candidate
replacement* in `unseen`, never a redundancy warrant: a shared generic mutant killed incidentally
by 9-90 tests is a lead to read, not proof it catches the same break.

## What one report prints

```
measured: tree 03e6e9ff2 · window 2026-12-13T20:19:50..2026-12-16T04:53:54 · kill maps 2026-12-16T04:48:27+00:00..2026-12-16T04:53:54+00:00 · kill maps built at 2755e4631 · lake runs 2026-12-13T20:19:50..2026-12-15T06:55:21 (128 run(s) in the lake, 0 recorded at this tree)
           window edges compare kill maps (UTC +00:00) with lake runs (the recorder's local clock, no offset): treat an edge as +-the local offset
kill maps: 3 module(s), 36 mutants, 297.8s of mutation, 47 test files inside them; every killer recorded (no -x); 3/3 source=importers (no per-line coverage rows read); killed/survived[/invalid]: api/v1/editions 0/12 (10 files selected) · main 8/3/1 (12 files selected) · services/compose 1/11 (37 files selected)
defect corpus: 14 caught / 19 replayed; 45 nodeid(s) in this tree, 41 no longer collected
refusal codes: 246 asserted (243 owned by one test); census: backend/tests/test_reason_coverage.py
cost: 5049 known / 8885 tests, 14 file(s) with peak MB; flake: named for 8089 test(s)
classes: unmeasured 8093 · redundant 20 · load-bearing 380 · declared 0 · unproven 392   of 8885 tests

THE FINDING
unmeasured: 8093 of 8885 tests — the model is BLIND, not exonerating: 3 app module(s) have a kill map
redundant: 20 of 8885 tests — an identical-body twin covers every sampled break they notice; read it against the unmeasured count above, never alone
unproven: 392 of 8885 tests — inside the modules a kill map covers, and no signal earned them
  their cost: 0.2s known for 47 of them; 345 have no measured duration (never counted as cheap)
  a survivor is bounded by the map's reach: in the 3 module(s) mapped source=importers the whole importer set ran for every mutant, so 0 killed there says those importers notice none of these breaks — never that the module's tests are worthless
```

**The headline leads with `unmeasured` and `redundant` is second, and the denominator is on the
same line.** Any sentence that says "only 9 tests are redundant" without "of 7 167, 6 602
unmeasured" is the failure this page exists to prevent. The classes line and `THE FINDING`
carry the total for that reason, and a test pins the order.

The 14 Dec full run (7 167 tests) read `load-bearing 388 · redundant 9 · declared 0 ·
unproven 168 · unmeasured 6 602`. **The unmeasured count is a function of the map set (and the
tree), not one "newer" number.** On the 8 885-nodeid collection of 16 Dec, three map sets, each
proved with `--kill-maps <dir>`:

| kill maps | mutants / detector files | unmeasured of 8 885 |
|---|---|---|
| the 3 in the sample above (`services/compose`, `main`, `api/v1/editions`) | 36 / 47 | **8 093** |
| the taxonomy lane's 5 (`picture_quality`, `layouts`, `picture_scope`, `source_tag_report`, `matte`) | 46 / 36 | **7 995** (its recorded figure; **7 998** when its committed files are read on this tree) |
| these 5 + the six maps of 16 Dec (`main`, `services/compose`, `config`, `worker`, `core/auth/service`, `api/v1/onboarding`) on the 9 243-nodeid collection | 114 mutants (111 judged, 46 killed) / 111 measured files (47 detector files) | **7 584** (82 % of 9 243) |
| these 3 + `layouts.json` + `matte.json` | 54 / 65 | **7 766** |

Each is right for its own map set; the taxonomy lane's `7 995` is its measurement on its own tip,
not a correction of `8 093`, and the three-test drift between 7 995 and 7 998 is the detector set
breathing between tips. Quote the map set — and the tree — whenever you quote the count.

**The `measured:` line names the tree, the window and the lake's provenance.** The kill maps and
the lake are machine-local (`.cache/`), so a saved report is the thing that outlives a run;
without a commit and a date span it is a number with no tree and no time. `window` is the span of
the evidence it read (kill maps' `at`, the lake's first/last run), `unknown` when absent — never
blank, never a zero. It also says how many of the lake's runs were recorded **at this tree**: the
lake is shared across worktrees, so `cost: 5049 known` can be timings from other lanes' trees, and
the line prints `128 run(s) in the lake, 0 recorded at this tree` rather than implying they were
made here. The two frame clocks differ — a kill map stamps UTC (`+00:00`), a lake run carries the
recorder's local clock with no offset — and the window compares their wall-clock text, so a
second line says to treat an edge as ± the local offset.

**`--deletion-queue` prints the rows a reader can act on, and nothing else.** It lists only the
`redundant` and `unproven` rows with their rule, their kill-set evidence (`kills`, `unique`, and
what the model could not see) and the named body twin where the redundancy rule names one;
`replacement: none named` is printed, never guessed, and `(itself queued)` marks a replacement that
is itself in the queue. A kill-set shadow appears only as a `candidate replacement only:` line in
`unseen` — never as `rule: subset:` and never as a named keeper; the chain is followed by reading
that row, not by taking the batch. Load-bearing, declared and
`unmeasured` rows are never queued — `unmeasured` is blindness, not a deletion list. The committed
queue file, its
per-root pin and the ratchet live in [test-taxonomy](test-taxonomy.md):
`make test-taxonomy` prints the headline and top rows, `ARGS=--queue` rewrites the reviewed file,
`ARGS=--check` runs the pin. Nothing here deletes a test.

## Cost, and where it goes

- A kill map is the expensive part: one coverage run over the module's importer files, then each
  mutant runs only the test *files* that executed the mutated line. Measured on this tree:
  `matte.py` 12 mutants in 47–50 s; `api/v1/editions.py` 12 mutants in 54 s with **0 killed** (the
  ten files that import the app never execute those endpoints — a real finding, printed).
- A second `--report` is ~4 s: the maps are JSON under `.cache/tdt-visibility/test-value/kill-map/`
  and the collection is cached (8 885 nodeids on 16 Dec: 139 s to collect the first time,
  0.9 MB on disk); `--refresh-collect` re-measures it.
  **One file per module, at the module's own path** — `kill-map/backend/app/curated/editor/plan.json`,
  not `kill-map/plan.json`. The document's identity is the module path, so three `plan.py` modules
  are three maps; keyed by stem they were one, each overwriting the last. A stem-keyed map from
  before that rule is still read (the document says which module it measured) and named once, but
  a path-keyed map of the same module wins, because two maps of one module are two numbers for one
  fact.
- The hint `source: importers` in a map means the lake had no per-line rows for that module and the
  probe fell back to the import graph: **every mutant then runs the whole importer set**, so a
  survivor is bounded by that set's reach, not a verdict on the module's tests (`0 killed` in a
  module whose importers never execute those endpoints says nothing about the endpoints). The
  `kill maps:` header line prints the reach beside the count — `3/3 source=importers (no per-line
  coverage rows read); killed/survived[/invalid]: api/v1/editions 0/12 (10 files selected) ·
  main 8/3/1 (12 files selected) · services/compose 1/11 (37 files selected)` — with the selected
  file count and the `skipped` tail per module, and `THE FINDING` adds one line saying so. Prime
  per-line coverage with `TDT_COVERAGE_NIGHTLY=1 uv run python harness/bin/observe run <stage> --
  uv run pytest <files>`.
- **A map's `source` can change under it without a word.** `has_lake_rows` is true as soon as the
  lake holds **one** row for the module, so a partial coverage run (or a copied lake with a
  fixture's rows — measured 16 Dec: `main.py`'s four rows in a sibling's lake) flips the next map
  from `importers` to `lake`, which then selects only the tests those rows recorded and reads as
  `0 files selected` / `0 killed` (seen live: `main 0/12 (0 files selected)`). The reach in the
  `kill maps:` line makes the flip visible; check `source` in the map (and its `file_sha256`)
  before comparing two counts.

## What this cannot see, and will not pretend to

- A test that protects a **promise** rather than a line — accessibility, determinism, copy tone,
  time and memory — earns none of the four signals. It looks unproven. That is why every such row
  says so, and why declaring is allowed but is not proof.
- **Sampling**: `--max 12` of a module's mutants (the default is 24). "Unique" means unique among
  the mutants we generated. The report says `36 mutants`, never "all of them".
- **Stale corpora and hop distance**: 41 of the corpus's nodeids no longer exist; a mutant on a line
  no recorded test executes is a survivor *by construction*, and the probe says so.
- **A twin is not a duplicate in the world**: an identical kill-set can hide layered assertions
  (recon, composition cluster: coverage overlap overstates redundancy). That is why the rule
  requires an identical canonical body as well as an identical kill-set; and why a kill-set
  subset with a different body is only a candidate lead. The prune-2 lane measured the cost of
  forgetting this: all 146 queued `redundant` rows rested on one generic validation mutant killed
  incidentally by 9-90 tests (134 non-chain plus 12 in chains), and their named replacements
  asserted other behaviour and would not catch the break. The evidence here is
  stronger than coverage — the same mutants failed — but it is still only the mutants we generated.

## The nightly record, advisory until `unmeasured` is a minority

`.github/workflows/nightly.yml`'s `coverage` job (the one that builds the accumulated lake, so
the cost signal exists) primes **both** signals a fresh runner lacks, then runs the report:

```sh
# Prime kill maps (advisory, never blocks) -- the maps are machine-local by design, so a
# fresh runner has none; the lake this job just built carries per-line coverage, so each
# mutant runs only the test files that executed the mutated line (source=lake).
for module in backend/app/services/compose.py backend/app/main.py backend/app/api/v1/editions.py; do
  uv run python scripts/test_value.py --kill-map "$module" --max 12 --deadline 240 --timeout 30 || true
done
# Prime memory rows (advisory, never blocks) -- one bounded shard of the test files:
# without a peak_mb row the report exits 2 on `cost`, not on `kill-map`.
uv run python scripts/mem_profile.py --globs 'backend/tests/test_*.py' --shard 1/60 --cap-s 45
# Worth report (advisory, never blocks)
uv run python scripts/test_value.py --report --out harness/report/test-value.md
```

Why two primes: with maps present and no `memory.jsonl` the report **still exits 2** — `signal:
cost … has no peak_mb row` — because nothing else in the job writes one (`.cache/` is gitignored;
the lake artifact carried only `visibility.duckdb`). Measured on 16 Dec from a fresh state: the
kill-map loop took 163 s (compose 37 importer files, editions 10, main flipped to `source=lake` on
four fixture rows and read `0 files selected`), the memory shard took 156 s for 10 files (3 killed
at the guard's 45 s cap, still measured), and the report then exited **0**. The memory rows ride
the `nightly-lake-*` artifact (`memory.jsonl` beside `visibility.duckdb`) and the merge step
restores them, so peak MB accumulates instead of starting from zero each night.

The kill-map prime's `--deadline 240` covers `main`'s measured **174.82 s** of mutation (211 s
wall, one mutant hung past two 60 s attempts) — at 120 s a fresh runner would have truncated it;
the outer timeout is deadline + 120 s and `--timeout 30` caps a retry at 60 s, so the step stays
bounded. A cold runner that still runs past the deadline gets a smaller map, and the report's
`skipped` count in the reach line says so.

`--out PATH` writes the same page it prints to a path that outlives the run (the missing-signal
page too — which signal was absent is that night's finding). The workflow uploads that file as
the `nightly-test-value-<run_id>-<run_attempt>` artifact (90 days). All three steps are
`continue-on-error: true` and write no `*_RC` variable: **a failure here is a report, not a merge
gate.**

**Why advisory.** `unmeasured` is still 82 % of the suite (7 584 of 9 243 with the eleven maps of
16 Dec; 7 995 with the taxonomy lane's 5; 8 093 of 8 885 with the nightly's 3): a blocking gate over
18 % coverage would be a lie with a check attached. What would justify blocking: `unmeasured` below
half the collected tests — which needs kill maps over far more than the three modules the nightly
primes — *and* the report green on two consecutive nightly runs, which the two primes make reachable (before them a fresh
runner exited 2 on `kill-map`, and after a map prime alone it exited 2 on `cost`); even then the
gate may only fail on a **regression in the count**, never be a deletion tool.

The kill maps are machine-local by design (`.cache/tdt-visibility/test-value/kill-map/`), so a
fresh CI runner has none until the priming step builds them; if that step fails for a module, its
map is simply missing and the report says so — an absent signal is not a zero. Locally, a
`--keep-kills` directory or a per-line coverage run does the same job.

## The ratchet

The report is the ratchet. A new test that asserts nothing unique appears in `unproven` by name the
next time a kill map covers its module, and the count is in the header. No gate fails on it yet, by
design: the first step is that the number exists and nobody can say it is taste.

## Validity and freshness: `make test-health`

Worth answers *does this test prove anything?*. It cannot answer *is what it proves still true?*, so
a test can be `load-bearing` and still be lying. `make test-health` joins the classes above with
four signals the value model cannot see, and ranks two decisions apart. **Report only: nothing is
deleted and no gate fails on it yet.**

| signal | what it reads | where it can be wrong |
|---|---|---|
| `stale-golden` | a module constant pinned with `pytest.approx` that is the **mean** of a declared sample, when the pin is tighter than one draw's own standard error (`sd/√n`) | a mean of `n=5` spread `0.313..0.644` is pinned ±0.0005 although its standard error is 0.064: one composition change moves it. The report prints a band re-derived from those samples, `mean ± 2·se` |
| `orphaned` | imports from `app.` that resolve to no module or name (`type X = …` counts as a name), and `client.get/post/…` paths absent from `openapi.json` | it is the docs citation checker pointed at tests: static imports only, HTTP verbs only, and no field names |
| `never-killed` | `test-value`'s `unproven` rows the lake does not name as failing | decidable only where a kill map covers the module; a single recorded run reads `unknown`, so the claim is "the lake names no failure", not "it never failed" |
| `aged-fixture` | a module-level constant holding a corpus day (`2026-11-10`), older than the lifetime, with no `expires:` in its comment block | a date in a test body is input data, not a fixture; the lifetime is a policy, not a measurement |

```sh
make test-health                                  # must-update, delete candidates, the five sections
make test-health ARGS='--today 2026-12-14'        # the day a pin's age is measured from
make test-health ARGS='--lifetime-days 30'        # how long a dated pin may be trusted
```

Exit **0** = at least one test file was parsed and every signal was read · **2** = no test file was
found. An empty scan is not a clean tree. Worth is `test_value.measure`, not a second opinion: with
no kill map the report prints `worth: UNMEASURED` and the command that builds one, and a missing
lake prints `cost: UNKNOWN` — an absent signal is never a zero. It never runs the nodeid collection
itself (measured over this tree: killed at a 3000 MB cap while `--collect-only` imported the suite);
`make test-value` pays that once and caches the nodeids, and this report reuses them. One run of the
static report costs 2 s and 36 MB, with or without the lake. **Delete candidates** are tests
that earn nothing on a *measured* module and have a measured cost, ranked by that cost; `unmeasured`
is excluded, because a deletion list built from blindness is the one thing this report must not
print. **Must update** is the opposite: worth keeping (or worth unknown) and asserting something
that is no longer true.

### The rule for a fixture

A test pinned to a captured corpus day, or to a recorded file, states both in the comment block
above the constant it pins:

```python
#: provenance: captured from corpus/2026-11-10 (six days, owner's laptop)
#: expires: 2026-12-10   # the last day the pin may be trusted (≤ 30 days, as harness/quarantine.toml)
DAYS = {"quiet-2026-11-10": 0.333, ...}
```

A dated pin with no `expires:` is **aged** once it is older than the lifetime; an `expires:` already
past is **expired** and belongs to whoever owns the fixture. A re-measured pin keeps the capture
date it was recorded from, not the day it was edited — the number moves, the provenance does not.
The lifetime matches the quarantine ledger's `MAX_DAYS` (30) so there is one policy, not two.

## Prove it can be wrong (do this before trusting a class)

Take one `unproven` row, break every line that test executes, and run the selection with and without
it: if the verdicts do not change, the report was right about that row; if they do, the row was a false
`unproven` and the signal needs fixing. The first hand-check (14 Dec 2026) took four mutants on the two
lines one test executes and found **0 verdict changes**, with the other killer named — it was a one-off
measurement, kept here as the method rather than as a script, because a script in a gitignored evidence
folder is a command nobody else can run. When you find a row where the model was wrong, fix the signal
in `scripts/test_value.py` and add the failing test to `scripts/tests/test_test_value.py`; do not
soften the report.

## If the run is killed: the marker and `--restore`

`scripts/memguard.sh` ends a runaway probe with `kill -9`, and a `finally` does not run under
SIGKILL — so before the first mutation the probe writes one small JSON beside its cache
(`.cache/tdt-visibility/mutation-probe/residue.json`: ignored, per worktree, never a tracked file)
naming the file, the original sha256, the mutant and its sha256, the pid and the start. It is removed
only after the last restore has been proved. Any later run in that checkout refuses at **exit 2**
and prints the file, both shas and the command; it never repairs silently. Then:

```sh
uv run python scripts/mutation_probe.py --restore
```

writes HEAD's bytes back only when the file on disk is still the recorded mutant and those bytes
still hash to the recorded original, clears the marker, and prints the sha it proved. A marker whose
pid is gone, or that is older than the run's own `--deadline`, says `this looks abandoned` and still
refuses.

It cannot see: a file edited on top of the mutant, or a mutant someone committed — `--restore`
refuses and keeps the marker, because those bytes are a human's call; and a marker inside a worktree
someone deleted (or a cleared `.cache/`) is gone with it, so `--restore` is only ever the repair for
the checkout that was killed.
