# lake-feed — work log

**Wall clock:** 2026-12-15T00:51:58-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 21d9bc448   **Tip at end:** 21d9bc448   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-15T00:51:58-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T01:20:00-05:00", "stamp": "observed", "why": "red at base in a clean worktree: /tmp/lf-red-base.log, 1 failed, 0.02 s, rc 1"}
{"t": "2026-12-15T01:32:00-05:00", "stamp": "observed", "why": "green here: 19 passed in 2.04 s, /tmp/lf-green3.log"}
```

## 1. Where I started, and why there

At the caller the brief named: `coverage_collect.py:30`'s tuple, then the three places its
consequence is printed (`scripts/quick.py`'s footer, `Makefile:784`'s legend, `scripts/ops.py`'s
quick step). The brief's third read (`git show origin/land/final5:docs/harness/LAW-QUEUE.md`) fails
as promised; the queue was read from `origin/lane/law-track` instead. **§81 is not in it** — 43
rules, 38–80 — while `lane/quick-honest`'s own commits and briefs cite §81 three times.

## 2. The recon that paid, and the recon that did not

Paid, in order:
- `git ls-files 'scripts/**' 'harness/**'` classified by the intended predicate: **144** test files
  sit *inside* the two roots the brief wanted to add (`harness/tests/**`, `scripts/tests/**`,
  `harness/devx/tests/**`), and **0** paths under `backend/app/` or `frontend/src/` would be
  dropped. So the brief's literal four-tuple is the same defect mirrored: it records test files as
  source. One command, and it decided the shape of the change.
- `git log -S'_SOURCE_PREFIXES'`: one commit introduced it, `423a8ba25` (13 Dec), whose message
  argues the lake's schema and never the horizon; the tuple carried the comment's intent and the
  product's horizon. No test asserts the narrow set — `test_ingest_merges_workers_restricts_sources_and_hashes`
  asserts only the *other* half (a `backend/tests/` key and an out-of-repo path are dropped), which
  is the half that must survive.
- `sed -n '98,190p' .github/workflows/nightly.yml`: the coverage job runs `pytest backend/tests`,
  so the tuple was never a cost decision — the nightly only ever measured the backend. That reason
  is gone in two ways: `make test-visible` runs `backend/tests harness/tests`, and the ingest filter
  was never what made the run expensive (coverage.py measures every file either way; only the row
  count moves).
- `make lanes CLAIM=…`: raised `harness/tests/test_visibility_source_roots.py` and the two legends
  before touching them.

Did not pay: reading `docs/harness/HEAD.md` through the read tool (9899 B → a `Cut, N B, stored
whole` stub that looks like EOF three times before I routed it through `ctx_execute`); grepping for
`§81` across seven branches (0 hits, 3 minutes).

## 3. Decisions, and what decided them

- **One module, not a longer collector.** The tuple plus its predicate plus the test-file half
  pushed `coverage_collect.py` to 307 lines against a 290 budget — `check_sizes` said so, not my
  taste. `source_roots.py` now owns "which path may the lake record": four roots as data, one
  `is_test_path`, one `relative_source`. The collector drops to **271/290** and the guard costs no
  growth.
- **The brief's `2 = cannot be trusted — unmeasurable, or the tree is dirty` is half true.**
  `quick.py` reports a dirty tree and exits 0/1 (`main()` computes `code = 2 if unmeasurable …`);
  it has never exited 2 for dirt. Forcing the brief's sentence in would have recreated the defect
  it was written to kill — a legend naming a cause the run did not measure. Both sites now say
  `2 = cannot be trusted — nothing was measured` and name the clock/the lake; the dirt sentence
  stays where it is true (`selftest`, `law-check`, `reds`).
- **The reason goes on line 1**, `render()`'s header, because `ops.status_of` reads `ran.tail(2)`:
  the old Makefile echo was *downstream*, so `2 = dirty tree` travelled into the night's page.

## 4. Dead ends, with their price

- `/tmp/lf-red1.log` (0.67 s) is real but not the receipt I kept: it lived in
  `test_visibility_coverage.py`, which is pinned at its budget (766 = 766 after my +66). Reverting
  it and putting the assertions in a new file cost ~4 minutes and bought a clean red in
  `/tmp/wt-lf-base` instead — the §74 form.
- First version of the new test tried to reuse the collector test's `_worker_file`/`_load_fake_coverage`
  helpers by importing them from a sibling test module; there is no shared conftest and the fake is
  a 60-line string. Dropped the ingest-level duplicate: the fed lake is the end-to-end proof and it
  is cheaper and stronger than a fake.

## 5. What I could not find

- **§81** in any `LAW-QUEUE.md` on `origin` (38–80 on `lane/law-track`, `final2`–`final5`), though
  three shipping pages and one landed commit (`515159031`) cite it as the rule for the sample row.
  A rule that is not in the queue is a rule that will be re-derived.
- No seam the *tree* already declares for "source roots": `concept_scan.SOURCE_ROOTS` is import
  roots and includes `""` (everything); `scripts/size_budgets.json` is a 300-key registry with 28
  conflicts; `pyproject.toml` declares packages, not roots. So `SOURCE_ROOTS` is a new four-string
  constant, which is the honest cheapest answer.

## 6. Where I waited

**The fed run.** `TDT_COVERAGE_NIGHTLY=1 make test-visible` (~284 s, one run, backgrounded while I
wrote this).

## 7. What I would delete, and what I would keep

Delete: the `2 = dirty tree` legend (done) and the sentence in `quick.py`'s footer that claimed
`scripts/` and `harness/` can *never* have an edge (done — the claim was load-bearing for two lanes'
decisions). Keep: `relative_source`'s one-`None` answer for three different reasons, because the
selector only ever asks one question.

## 8. What I would tell the next lane, in three lines

1. A filter with two facts from two different owners is a module, not a tuple: the roots are the
   repository's, the noise is the tests inside them, and they drift apart.
2. Widening a horizon does not make a run *execute* the new files: `scripts/tests` is not in
   `make test-visible`'s selection, so a `scripts/` module has an edge only when a fed test imports it.
3. `ops.status_of` reads the child's last two lines; that makes every legend a machine input, not copy.

## 9. The measurement, and the two runs that cost the most

**The fed run the brief prescribed cannot complete on this tree.**
`TDT_COVERAGE_NIGHTLY=1 make test-visible` (memguard 8000 MB, cap 900 s): rc 2 in **255 s**, and the
reason is not a test failure — `harness/tests/schemathesis_app.py:91` builds `Settings`, whose
validator refuses unknown `TDT_`-prefixed names (`Value error, unknown environment variable(s):
TDT_COVERAGE_NIGHTLY. Known TDT_-prefixed names: TDT_ALLOWED_ORIGINS`), so 18 xdist workers die in
collection and `-x` stops the run at 233 s having executed **0** tests (`not_run: 6569`). CI never
meets this because the nightly's selection is `backend/tests` only. So I fed the lake with the same
mechanism on the selection that imports the module this lane changed:

```
TDT_COVERAGE_NIGHTLY=1 .venv/bin/python harness/bin/observe run lake-feed-probe -- \
  .venv/bin/python -m pytest harness/tests/test_visibility_coverage.py \
  harness/tests/test_visibility_source_roots.py -q -p no:randomly
→ 20261215T061654-afc027a359 green 2831ms blobs: 2 recorded   (rc 0, 4 s, 336 B)
```

That one run is enough to answer the lane's question because `make quick` reads the lake, not the
selection: **117 rows over 10 `harness/` source files, 0 rows for any test path, 0 for `scripts/`**
(`48` (nodeid, file) pairs were skipped by the filter — the test files it exists to drop).

Re-ingesting that run dir to price the guard: **117 rows in 33.6 ms**, 3 478 rows/s. The filter runs
at *ingest*, after coverage.py has measured every file anyway, so the collection cost is unchanged
by construction; the delta is rows. Even a night that wrote 100× these rows would spend ~3.4 s on
them, well inside the brief's 60 s stop-line (extrapolated, not run).

The row the brief asked for, same seeded change, before and after:

```
before  affected   0.2 s of 15 s  NOT MEASURED  partial 0/1 (time)  ordered: alphabetical
        affected: from the manifest (1 of 734), not from the lake (0 covered)
        quick: exit 2 — unmeasurable, 2 red(s), 8.3 s of 60 s

after   affected   2.5 s of 15 s  green  full 19/19  ordered: alphabetical
        coverage_collect.py — 19 node(s) from the lake, measured this content
        source_roots.py   —  9 node(s) from the lake, measured this content
        ran 19 selected test(s) — 19 passed in 2.04s
        quick: exit 1 — red, 1 red(s), 9.9 s of 60 s      (raw-runner, pre-existing)
```

`covered 0/7` → `covered 2/7`. The five still `unknown` are the two `scripts/` modules, the
`scripts/` test file, the new test file and `scripts/explain_gate_lane.py`: the probe's selection
imports none of them, which is the horizon the filter cannot widen.

The second cost: the first `make test-visible` attempt was 255 s to prove 18 collection errors — the
price of *not* knowing that a nightly-only env var is refused by the product's own settings
validator. The cheap probe (4 s) would have told me the same thing about the filter.

## 10. Tools I did not use, and why

- `make lanes` — `not_used` as a second call: one claim of five paths covered the whole change
  (collector, both legends, the new test, the explain page).
- `make explain` — `not_used` to learn what the tool does; used as evidence, and it was a finding:
  `make explain ARGS=quick`'s "common false causes" carried the same stale claim (`nothing under
  scripts/ or harness/ can carry a coverage edge`), so the page a lane reads before `make quick`
  was wrong for the same reason the tool was. Corrected here.
- `make find` — `not_needed`: `git ls-files 'scripts/**' 'harness/**'` + `grep -rn` answered the root
  question, and `make lanes`'s `discover` block had already named the importers.
- `make cost` — `not_used`: every command carried `memguard.sh <MB> <s>` or
  `perl -e 'alarm shift; exec @ARGV'`, and the one long run's price was the brief's own figure
  (`test-visible` ~284 s).
- `make verdict` — `not_run`: its answer needs the lake edge this lane is building; `check_sizes
  --changed`, `static_delta --base 21d9bc448` and the owning test files answered "did I break
  anything" in seconds, and the one red I could not explain was proved pre-existing in
  `/tmp/wt-lf-base` @ `21d9bc448` instead.
