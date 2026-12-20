---
governs: harness/bin/tdt_test_visibility/ harness/bin/observe scripts/verdict.py scripts/verdict_base.py scripts/verify_shard.py scripts/run_drills.py
verified: 2026-12-20
---

# Test visibility — query the lake before rerunning suites

**TL;DR:** query the lake before rerunning a suite — [I need X → run Y](#i-need-x--run-y), the merge gate [§2b](#2b-one-block-that-answers-should-i-merge-this-change-make-verdict), the schema and retention [§11](#11-where-data-lives--retention). Values are owned by the live report output (`report --list`); this page owns tasks and rationale.

Task-first reference for the observer (`harness/bin/observe`): get the answer from the recorded lake before paying for another suite run. Every command was verified against the live CLI on an empty `VISIBILITY_HOME` (spellings, exit codes, empty-lake behaviour); gaps are flagged inline and in [Known gaps](#known-gaps-verified-live-not-guessed). Descriptions and budgets are owned by the live report output (`report --list` prints both); this page owns tasks and rationale, not copies of values.

```sh
OBS="uv run python harness/bin/observe"   # prefix used throughout, from the repo root
make test-visible                          # observed verify-fast lane
make visibility-ingest                     # = $OBS ingest
make visibility-report REPORT=slow         # = $OBS report slow
```

## Mental model

1. `$OBS run <stage> -- <command>` records one run (manifest, summary, events, native report, logs), publishes `CURRENT` and `last/<stage>.json`, then **auto-ingests** fail-soft: a lake failure warns on stderr, never changes the run's exit code. Ingest reuses the published verdict; it never re-derives one.
2. Reports/`sql`/`affected`/`digest`/`brief` only read the DuckDB lake beside the run dirs (§11). None runs a test.
3. Before the first ingest there is no lake file: reports and `sql` print `no lake data yet`. The **codes differ by who reads the page**: a report is for a human and exits 0, while `sql` prints a value a script branches on and exits **2**, so `$OBS sql … || fail` fires on a machine that measured nothing. One observed run or `$OBS ingest` creates the lake; after that the same query answers (0 runs is an answer, exit 0).
4. **No `--help` anywhere:** empty argv, `--help`, `-h`, bogus subcommands, bad flags all print USAGE to stderr, exit 2. This page is the help.
5. **A `run`'s exit code is its verdict:** red iff a test failed, and `2` when the tests passed but observation is untrustworthy (§10b) — read `2` as no evidence, never as a pass. A *usage* error also exits 2, but it prints USAGE and records no run. `make explain ARGS=observe` prints these three codes beside the other two meanings of `2` in this repo.

5b. **What every other surface may return** — a `COMMANDS` entry's allowed codes used to be knowable only by reading `harness/tests/test_visibility_honesty.py`, which drives every command bare against a missing *and* an empty lake:

| surface | 0 | 2 | 3 | 1 |
| --- | --- | --- | --- | --- |
| `report` | rows, or a named empty page | usage error, or measured nothing | — | only with `--strict` (a BREACH) |
| `sql` | rows, or an empty result from a lake that answered | rejected query, query error, no lake to read, or usage | — | — |
| agent routes (`digest`, `brief`, `quarantine`, `run-health`, `pr-comment`, `friction`) | measured | no lake, nothing filed, or usage | — | — |
| `mttc` | a measured report | measured nothing (no lake, or a lake with 0 runs) | `UNKNOWN — insufficient history` | the lake exists and could not answer |
| `attribute` | recorded | nothing matched, no lake, or usage | — | — |

`run`, `resume` and `scripts/verify_shard.py` keep their own contracts (§1b, `make explain ARGS=observe`). The rule the table encodes: **an empty measurement is never `0`** — which is why a verdict (`3`) sits above nothing-measured (`2`) instead of replacing it, and why `make` cannot carry `3`: make returns `2` for any failing recipe, so a `make` target prints the tool's own code on its last line. `sql` carries the rule's one distinction: *the lake did not answer* (no file, error) is `2`, while *the lake answered that it holds nothing* is `0` — an answer a script can use, unlike a page that says nothing was measured. The code is decided in `reports.sql_result`, where the lake's answer is known; no surface re-reads its own rendered body to pick a code.

## First evidence on a fresh checkout (verified)

```sh
$OBS ingest        # ingested=0 receipts=0 spans=0 pruned=0; creates the (empty) lake file + schema
$OBS sql "SELECT count(*) AS runs FROM runs"   # now a real table: runs = 0 (before ingest: "no lake data yet")
$OBS report slow   # 0 rows matched — the lake exists, it just has no runs yet
make test-visible  # first real evidence: observed verify-fast lane (auto-ingests on finish)
$OBS show current  # the claim for that run; $OBS digest for its failure clusters
```

If `show current` says `no CURRENT run`, no observed run has published yet in this home — check `VISIBILITY_HOME` (§11) before concluding the tool is broken.

## I need X → run Y

| Need | Run |
|---|---|
| Last observed run | `$OBS show current` (`--json` for the claim as data) |
| A killed run: what finished, what to run next | `$OBS resume [<run-id>|current]` — files per bucket, then a command for the rest; `scripts/verify_shard.py --cap 900 FILES…` runs a shard so this exists |
| Which runs were killed, by what cap, and how many seconds did they cost? | `$OBS report run-health` — every killed run row names the killer/cap/peak in `killer`/`issues` and carries `killed_s` (seconds lost) and `killed_count`; clean exits are not listed |
| Triage failures, fix-first | `$OBS digest`, then `$OBS report signatures` |
| Brief before touching files | `$OBS brief path/to/file.py …` |
| Did my compose change a page? | `uv run python scripts/page_hashes.py --check` — the canonical plan of three cheap nights, hashed per `(day, frame, style)` (baseline: `backend/tests/page_hashes.json`); red names the day and the first path that moved, exit 2 when there is no baseline |
| Did a doc lose a `##` section since the base? | `uv run python scripts/check_doc_headings.py` — every heading a change removed with no replacement anywhere in that file, with the `--allow '<file>:<heading>'` line that records a decision; a relevel or a move keeps the words and passes, a reword or a deletion fails; `--all` compares the whole corpus, exit 2 when there is no base or no tracked doc |
| Slowest / regressed tests | `$OBS report slow` / `$OBS report regressions` |
| Slow product route / N+1 (runtime, not tests) | `$OBS report product-latency` / `$OBS report n-plus-one` — on by default; see §3b to override or disable |
| Which family inside one compose job costs most | `$OBS report compose-families` — per `compose.<family>` over the last N compose jobs: n, median, p95, share % of the compose median, worst first (§3b) |
| Slow or N+1 route with thin tests (both halves joined) | `$OBS report route-risk` — per route: p95, queries per row, then the handler module's covered lines, tests touching it and their failures (§3b) |
| Product code no test covers | `$OBS report blind-spots` — handler modules with no covering test, most routes owned first (§3b) |
| Where to add tests next (churn × thin coverage × failures) | `$OBS report risk-heatmap` — `$OBS ingest` refreshes the churn it multiplies (§10) |
| Flaky / order-dependent | `$OBS report flakes`, `$OBS report order-dependent`, `$OBS quarantine` |
| Which refusals a reader can be shown, and which no test asserts? | `uv run python backend/tests/test_reason_coverage.py` — the census, exit 2 if it measured nothing (§10c) |
| Budget state | `$OBS report error-budget` |
| Debt by desk | `$OBS report desk-debt` |
| Unused / never-invoked surfaces (the prune queue) | `$OBS report surface-usage` — 90-day window, never-recorded first |
| Was the suite better at sha A or B? | `$OBS report release-ledger` (per-sha `delta` carries both endpoints) |
| Which area of the product breaks most? | `$OBS report defect-density` |
| Tests for a diff (shadow) | `$OBS affected --base <ref> --json` |
| Did `verify-changed` reuse a cached green? | Its receipt prints `verify-changed: cached … green at sha <sha> + env <fingerprint> · not re-run (measured: 0 tests)`. Reuse requires every currently collected nodeid of every selected file to be green at the clean HEAD sha and the same env fingerprint (`python/pillow/platform/corpus/model/parameters`), with no red/skip at that exact key. Every miss prints `verify-changed: cache miss: <reason>` — dirty tree, missing lake, sha/env mismatch, cached red/skip, new or uncached nodeid, collection failure, pending run(s) un-ingested (`lake ingest lag: N pending run(s) un-ingested; run observe ingest`), or `TDTOBS_VERIFY_CACHE=0` opt-out — and reruns the child; pending receipts/lag/unparsed lines warn beside a hit without invalidating it; see [ADR-0199](adr/0199-verify-changed-reuses-only-exact-lake-green.md). |
| What did my selection cost? | `$OBS report selection-cost` — per `verify-changed` `selection_runs` row joined to its observed test-bearing run's results: selected files/tests, selected ms vs the run's test ms, share, worst 3 files, pr; a row with no test-bearing run is shown *not measured* |
| Did the landing's selection miss a failure? | `make escape-rate` — per recorded selection: not-selected failure pairs (escaped / excused / pre-existing) and the over-selection against the `land-suite` truth run at its sha (§4) |
| Reviewer evidence brief at a lane sha/base | `uv run python scripts/review_verdict.py --brief <sha> --base <base>` — read-only lake+git brief: `TRUSTED` vs `PARTIAL`/`UNKNOWN` runs at the sha/content, env fingerprint, owner-test nodeids outcomes, gaps, and the exact observed backfill command; never 0 or trusted for missing data |
| Ad-hoc question | `$OBS sql "<SELECT …>"` |
| One pytest selection: one line, its exit, a lake row | `make tests FILES="a.py b.py" [WHY="…"] [MEM=4000]` — refuses an unexplained `--deselect`, prices the cap, folds a `receipt` row (§2c) |
| Backfill / merge a lake | `$OBS ingest` / `$OBS ingest --from <path>` |
| Env-gated proof | `make test-env-stripped` |
| Fallback proof under faults | `make drills` |
| Schema-drift DB failure | §7 — the error names the remedy |

## 1. Failure triage

```sh
$OBS show current [--json]        # published claim; re-render mismatch ⇒ verdict=unknown (chase that, don't repair it)
$OBS show <run-id>                # specific run dir; CURRENT/last are pointers
$OBS digest                       # last 20 runs clustered by signature (root cause), fix-first, top nodeids + first-seen run
$OBS report signatures            # signatures by seen_count, with their tests
$OBS report first-seen            # signature → git sha/subject of its first run
$OBS report dup-coverage          # same signature, many nodeids ⇒ shared cause (see --list)
$OBS report mttr                  # signature-level: first-seen → first later run without it; a resolved *proxy*, not a verified fix
$OBS report mttc                  # file-level: first red → the run that closed it (below). The speed claim reads this one
make mttc                         # the same page with a verdict: 0 measured, 3 UNKNOWN, 2 measured nothing, 1 broken lake
$OBS brief backend/app/services/compose.py   # scoped brief: active signatures, in-scope flakes, last verdict/stage, ≥5000ms tests
```

Ad-hoc (`sql` = one read-only SELECT/WITH; mutating keywords / multiple statements rejected with a `# SQL rejected` page, exit 2 — the page renders for a human, the code says a script cannot branch on it):

```sh
$OBS sql "SELECT signature, count(*) AS n FROM test_results WHERE signature IS NOT NULL GROUP BY signature ORDER BY n DESC LIMIT 20"
$OBS sql "SELECT run_id, stage, verdict, passed, failed, skipped FROM runs ORDER BY started_at DESC LIMIT 20"
```

## 1b. A killed run: resume, don't rerun

A run that dies leaves no `summary.json` (that is written only on the finalize path), so
`show` cannot answer for it. The events survive: `EventWriter.emit` is one unbuffered
`os.write` per event, appended as each test starts and ends. `resume` reads those events
alone and measures by **file**, because a file is what a shard re-runs.

```sh
$OBS resume                  # the newest run: done-pass / done-fail / done-partial / not-started,
                             # the observed files/s, and the command for everything not done-pass
$OBS resume <run-id> --write /tmp/rest.txt   # the file list, one per line
$OBS resume <run-id> --print-command         # only the command (nothing when all files passed)
uv run python scripts/verify_shard.py --cap 900 harness/tests/test_a.py …   # a shard that always prints this
```

Exit: `0` nothing to resume (every file done-pass), `1` files still owed, `2` the run was
unknown or measured no files — an empty measurement is never a pass. `done-partial` is the
bucket a plain "started / not started" reading loses: the process died inside that file, so
it belongs in the resume command. Failed files are named and included too. The printed
`files/s` is measured over the observed window, so a cap is computed from it.

`scripts/verify_shard.py` runs one shard through `observe run`, kills it at `--cap`
(default 900s), kills the pytest session with it, and prints the `resume` block on every
path: exit `0` green, `1` red, `3` did not finish (cap or Ctrl-C), `2` measured nothing.
There is deliberately no `make verify-shard` alias: `make` exits `2` for *any* failed
recipe, which would collapse `3` (did not finish) into `2` (measured nothing) — the two
answers a shard reader must never confuse.

### 1b-i. While it runs: `progress.txt`, and the line the kill leaves

`observe run` writes one line per busy worker every 30 s (`--progress-every SECONDS`, `0`
disables) to **stderr and `<run>/progress.txt`**. It is derived from `events.jsonl`, so it
names what the events name and nothing it invented:

```
[progress 12s] w0 call backend/tests/<file>.py::<test> 5/60 done 2 workers
[progress 42s] w0 call backend/tests/<file>.py::<test> 18/60 done 2 workers <- killed: SIGTERM
```

Fields: elapsed, worker (`w0`… under xdist, `master` without), phase (setup/call/teardown),
nodeid, and `done/total` — **distinct nodeids**, because every xdist worker collects the
whole selection and a count of events would double with the worker count. A phase that opens
with no nodeid prints `<unattributed>`, never a blank: an unnamed line is how a reader ends up
auditing the wrong file.

The second line above is the **SIGTERM handler's**: it prints the last observation, marked,
before the child is signalled, so `tail -1 <run>/progress.txt` answers "what was it doing"
without reading the event file. The observer then finishes normally (exit `143`), so the
summary and `resume` still work. A `SIGKILL` gives the handler no chance — that is the one
case `progress.txt` is up to one period stale, and a cap kill is exactly a `SIGKILL`.

**So a shard runs at `--progress-every 5`** (`scripts/verify_shard.py` does), not the 30 s
default: at a 900 s cap, 30 s of staleness is 30 s of a 12-minute shard the reader cannot
account for, while 5 s costs 127 B per busy worker per line (measured: one line naming a
long corpus nodeid is 127 chars). A 900 s 8-worker shard therefore writes **~179 KiB** of
`progress.txt` at 5 s and **~30 KiB** at 30 s — both far under the `events.jsonl` they were
derived from. Keep 30 s for an interactive run where a human is watching a terminal.

### 1b-ii. Who killed it: `killed:` / `ended:`

`observe show` and `observe resume` print one line above their report:

```
ended: exit 0, peak 812 MB, 12.4s                 # ran to the end
killed: signal:15 (SIGTERM), peak 812 MB, 42.0s   # asked to stop; the handler above fired
killed: cap 900s, peak 1188 MB, 900.4s            # memguard's timeout
killed: memory 4000 MB cap, peak 4123 MB, 34s     # memguard's memory cap
killed: unreported (no exit event and no guard receipt)
```

`observe run` records `termination` (`exit | signal:<n>`) and the peak RSS it reaped. A cap
and a memory kill are both `SIGKILL`, so they can only be named by the guard that sent it:
`run_core` writes `MEMGUARD_RECEIPT` onto the manifest at start, and `killer.py` reads that
file's last `MEMGUARD: KILLED FOR …` line when `show`/`resume` ask. **A receipt may only
refine a kill, never invent one** — a green run stays `ended: exit 0` however stale the
receipt beside it, because a receipt is appended across runs and never truncated.

The same kill record is persisted on the lake's `runs` row on ingest (`killer`,
`killer_reason`, `killer_cap_s`, `killer_cap_mb`, `killer_peak_mb`, `killed_s`,
`killed_count`) from `summary.json`'s `killer` and from each guard receipt row; a clean exit
stores `killer = exit`, `killed_s` NULL and `killed_count = 0`. `$OBS report run-health` lists
every killed run with `killed_s` and the cap/reason in `issues` (`killed: cap 900s`,
`killed: memory 4000 MB cap`, `killed: signal:15 (SIGTERM)`, `killed: unreported`), and
coalesces `killed_s` from `finished_at - started_at` for rows written before the columns
existed. A hard-killed run whose receipt is gone is `killed: unreported`, never clean.

### 1b-iii. A stuck test names itself

Two dumps, in this order, and neither is a duplicate:

| when | who | names the test? | kills? |
|---|---|---|---|
| 60 s, repeated every 60 s **within a phase** | root `conftest.py` watchdog | yes: `nodeid · phase · elapsed · sample`, then all threads' stacks | no |
| 120 s, once per test | pytest's `faulthandler_timeout` (`pyproject.toml`) | no | yes (`faulthandler_exit_on_timeout`) |

The 120 s one is C-level, so it dumps even while a C call holds the GIL — the one case a
Python thread cannot see. Before 13 Dec 2026 it was the only one, single-shot and unnamed,
which is why a lane spent 20 minutes auditing `page_end.py` from a dump reading
`dataclasses._replace` and `<invalid frame>`. `TDTOBS_FAULTHANDLER_SECONDS` overrides the 60 s
period (a probe parameter: a test uses `1` to prove the repeat cheaply; `<= 0` disables it).

Finally, at the end of a session the root conftest prints one line for the nodes that ran
with **no** per-test alarm:

```
timeout guard: 12 nodes ran with no per-test alarm (slow): backend/tests/<file>.py::<test> +9 more
```

The 300 s `SIGALRM` guard exempts `slow` items (and a disabled guard, and a worker thread).
Silently, until now: a reader saw "no timeout fired" and read "no timeout existed".
`slow` items carry root `conftest.py`'s 900 s `pytest-timeout` body-deadline marker, and the line says so.

Non-slow test bodies get a 300 s deadline (`pyproject.toml` `timeout = 300`,
`timeout_method = "thread"`, `timeout_func_only = true`), matching root `conftest.py`'s 300 s
SIGALRM alarm. `slow`-marked items get the 900 s marker (the same marker that exempts them from
the SIGALRM alarm): the slow order test in `backend/tests/test_curated_rhythm_corpus_order.py`
measured 334.1 s (audit), 433.72 s (lane), 504.81 s (pre-patch) and 566.19 s (reviewer under
load), and `test_curated_video_credit` 220.7 s; 900 s is 1.59× the worst measured. Outer bounds
are unchanged and still kill first: `make tests`/`verify-changed`'s 600 s memguard selection cap
(`Makefile` `TIMEOUT`), `land_check`'s 1200 s owner-tests cap, `land-suite`'s 3600 s pytest
child, and the CI jobs' 35/40 min. `-o timeout=1` overrides unmarked items, while a `slow`
item's marker overrides CLI/ini timeouts (including `--timeout=0`), so a 2 s slow probe passes
where a 2 s unmarked probe fails.

## 2. Slow, flaky, order-dependent

```sh
$OBS report slow --limit 20 --runs-window 20   # p95 total_ms/test, worst first (window default 20)
$OBS report regressions                        # latest median vs previous-5 median (flag thresholds printed by the report)
$OBS report flakes                             # flip rate + outcome string (. passed / F failed)
$OBS report order-dependent                    # fails in suite, passes alone/single-stage
$OBS quarantine                                # ≥2 flips or pass+fail mix, + co-fail hints; candidates ONLY — nothing is skipped by it
$OBS report near-timeout --threshold-ms 240000 # margin to assumed cap shown (cap assumed, not read — see --list)
$OBS report file-budget                        # total_ms by file, latest run
$OBS report suite-wall                         # wall seconds per test-bearing run vs the 600 s constant budget
$OBS report run-health                         # killed or untrustworthy runs; 0 rows = healthy. $OBS run-health adds last-verdict-per-stage
```

Every window that reads `runs` for test results excludes **receipt** rows (a receipt is one guarded
command with no per-test rows; 16 Dec 2026: 1 393 receipts starved every run-window report on a
lake of 28 real runs). One predicate owns that rule — `reports_sql/_shared.py::TEST_RUNS`, applied by
`reports_sql/windows.py`, `attribution.py` (MTTC), `routes.py` (route-risk) and `COMPLETE_RUNS` — and
`harness/tests/test_visibility_report_windows.py` fails if a window misses it or a copy appears.
`suite-wall` reads the wall `finished_at - started_at` per test-bearing run against its SQL constant
(600 s; measured 16 Dec: full `verify-fast` runs 122–161 s, one red 883 s, kill timeout 2 400 s).

A query never skips a test. Holding one is a committed decision with a deadline: `make flake-quarantine NODEID="<path>::<name>" WHY="one sentence" DAYS=14` writes `harness/quarantine.toml`, the suite skips it until that date with the ledger and the date in the reason, and `make verdict` prints the count (`docs/development-setup.md`, command table).

`order-dependent` limits: needs alone runs in the lake to answer at all (its empty note says so); polluters are co-failing tests in the same runs — the schema has no per-run sequence, and ambient env-diff attribution is folded in, not invented. Treat both reports as leads to reproduce.

## 2b. One block that answers "should I merge this change?" (`make verdict`)

**The merge question is not "is the suite green".** It is: *is there executed evidence for every
module this change touches, and did this change introduce a failure?* Six reds at `origin/main`
blocked lanes whose change was not their cause (14 Dec); a green-suite prerequisite answers a
question about somebody else's tree. `make verdict` is that merge gate, in four clauses, none of
them a judgement:

1. **Coverage of the change.** For every changed Python module (and Svelte/TS file where an owner
   test exists), at least one **owner test executed at this sha** appears in the lake. "Owner test"
   is `verify_tally.owners_of` — the import-name and file-stem mapping the tally's `--changed`
   selection already uses, one partition, never a second. A module with **no** owner test is named
   too, with the remedy (`write a test that names it`) — and it is **UNKNOWN**, not `NOT SAFE`:
   nothing could produce that evidence, and absence is unmeasurable, never unsafe (ADR-0194). The
   same goes for a module no recorded run measured: on a fresh branch every owner test reads
   `0 of N executed` because the lake holds no run for this content, and that is a gap in the
   *measurement*, answered by `make test-visible`. `NOT SAFE` from this clause requires a run that
   measured the module's content and skipped its owner tests — evidence, not absence.
2. **No introduced failure.** A failing nodeid is this change's only if the base's recorded results
   do not contain it — the differential rule `static_delta` applies to lint, at test-name level.
3. **Escalation is data.** `scripts/escalation_paths.json` (a review artefact beside
   `scripts/size_budgets.json`) lists five families — migrations, auth, concurrency, the composition
   core, the lake — whose change **means this gate cannot answer**: it prints
   `escalated: <path> — run verify-fast` and exits 2 rather than pretending coverage is enough.
4. **Missing evidence is named, never averaged.** One line per module,
   `<module>  0 of N owner test(s) executed  ->  make test-visible`, capped at twelve with the rest
   counted; a line that cannot block says `not a block` under it, so absence cannot be skimmed as a
   fault. A gate whose failure is a paragraph is a gate people route around.

Exit codes: **0** evidence complete, **1** a gap a recorded run left or an introduced red, **2**
unmeasurable (no lake, no run at a qualifying sha, no run recorded for a touched module, a red with
no base run, or an escalated path), **3** usage — its
own code, because `make` returns 2 for any failed recipe and a mistyped flag must never read as
"could not measure". **The join key is the blob, not the sha** (ADR-0192): a run's evidence applies to a
module when the blob id it measured equals HEAD's blob id for that module's file (`git cat-file`), one module
at a time — the sha is only the locator — so a commit that leaves a module's content alone leaves its evidence
standing, and one that touches a module refuses that module and nothing else. A run made from a dirty tree
measured the *recorded* content in `run_blobs` instead of any commit's; a dirty row that recorded none predates
the table, so it proves nothing and the block says so.

The blob set is **printed on every run's own line**, e.g. `20261214T213344-055ccf9c4c green 231895ms blobs: 4
recorded`, in four distinct forms because they are four different facts: `blobs: N recorded`; `blobs: 0
recorded (clean tree)` (the set is legitimately empty: nothing differed from HEAD); `blobs: none (N paths
differ, over the cap of 5 000)`; and `blobs: unknown` (git could not answer; never `0`, because a failed probe
is not a clean tree). Over the cap the set is recorded as *not recorded*, never as the pairs that fitted: the
reader falls back to the run's sha for a path the overlay omits, so a truncated overlay would prove a path the
run had edited. The empty set was invisible for 116 runs before this line existed — every run since the probe
landed was clean, and nothing on screen said so.

It runs no suite: it runs the two cheap gates (`static_delta` and `check_sizes --changed`, about five
seconds) and the ownership pass (0.08 s for seven modules; 2 s for this branch's 220), reads what the
lake already recorded at this sha, and decides. **A change with zero modules is answered, not
refused:** when no changed file is `.py`/`.svelte`/`.ts` (docs, config, images — the most frequent
change class here), clause 1 has no subject, so the lake question is vacuous rather than unanswered
and the answer is `SAFE` with `0 modules touched (docs/config only)` in the block. `ARGS=--json` for
a machine, `ARGS=--slow` to add the mutation (`sabotage`) guard set — about 50 s for its 26 entries
(measured 15 Dec), and it quotes sabotage's own closing line (`26/26 guards bit (26 BITE)`), because
a total with an unproven guard is not a fully proved set. Since 15 Dec that set runs with
`--strict-coverage`, so a guard with no mutation — or a stub saying why one cannot be written —
fails the run instead of being counted as named debt.

**The base is the sha the lane's claim recorded, not a ref git could derive.** On a stacked branch
`git merge-base HEAD origin/main` *is* `origin/main`, so a lane inside one diffs against its
siblings' commits — 646 files on 14 Dec, none of them its own — and a count without its base is the
defect this gate exists to catch. `scripts/verdict_base.py` owns the choice and prints it beside the
verdict on the first line:

    VERDICT: SAFE TO MERGE   base 4f2a1c9d (recorded when lane "cover" claimed these paths, 42m ago)

`make lanes CLAIM="…" LANE=cover` records that sha (`scripts/lanes.py`), and widening the claim keeps
it: the sha is a fact about a moment, and a verdict already counting against it must not have the
ground moved. A claim more than 20 commits behind HEAD is still the base — the content join forgives
a module that did not move — and prints its distance instead of pretending to be current. With no
claim (CI, a fresh clone, a merged branch) the base is the merge base of HEAD and `origin/main`, said
in the same sentence. `make verdict BASE=origin/main` or `ARGS='--base …'` still overrides, and when
two lanes claim in one checkout both are named and `LANE=<name>` picks one: identity by process is
not an identity, since ten live claims shared one pid on 14 Dec.

**A lane's size answer is two lines, and the second is not the lane's.** `check_sizes --changed
origin/main` used to print one count for the whole branch — `544 changed files, 15 over ceiling` — which
never said whether one of those files was the lane's own. It now splits on the same base rule as the
verdict above: yours is the change set of `--base` when a caller gives one, else the sha the claim
recorded, and the branch's numbers follow as debt that never enters the exit code.

```
size: 1 changed file(s) of yours · 1 over budget (backend/tests/mine.py) · 1 over ceiling
      branch: 544 changed · 0 over budget · 15 over ceiling · yours since 4f2a1c9d (recorded when lane "cover" claimed these paths, 12m ago)
size: 15 file(s) over the hard ceiling at their recorded budget on the branch — named debt, not yours: …
```

A file grown past its budget since that base, or a changed code file in no scope, still exits `1` and is
named on the first line; a file already over budget at the base is debt, named as such and never fatal.
With no claim and no `--base` there is no change set to split, so the tool prints
`size: cannot split: <why>` and keeps the branch's verdict instead of guessing a narrower one.
`static_delta`'s sizes row asks the same question (`check_sizes --changed BASE --base BASE`), so a
neighbour's standing debt can no longer arrive there as *introduced*, and
`scripts/check_sizes_delta.py` is that answer as a table (`make check-sizes-delta BASE=<ref>`).
Every caller names one base for both flags through `verdict_sources.sizes_argv(base)` — the
landing floor's sizes stage, `verify_commit`, `land_train`'s per-branch step, `land_gate`, `quick`,
`ops_queue`, `verdict`, `static_delta`, `sabotage_catalogue` — and `make check-sizes-changed
BASE=<ref>` / `verify-static-changed` carry the same pair (pinned by test; the Makefile cannot
import). The sweep in `scripts/tests/test_land_check_sizes.py` refuses any new script or Makefile
caller that spells `check_sizes --changed` without `--base`, so `make land-check BASE=<tip>` at an
empty diff (`HEAD == BASE`) reads the vacuous green instead of the tool's "name a base" refusal.

The first line is one of four, and the fourth exists so the other three cannot lie:

    VERDICT: SAFE TO MERGE
    VERDICT: SAFE TO MERGE  (nothing in scope to check: check-sizes, verify-fast measured nothing)
    VERDICT: NOT SAFE: ruff F401 in scripts/probe.py
    VERDICT: UNKNOWN: no verify-fast run in the lake at 9152c466

UNKNOWN is reachable by design and is never a variant of SAFE: a required gate with no evidence,
a suite run that covered none of the test files reaching this change, a changed file outside every
scope, a red with no run at the base to attribute it, a module no recorded run measured (absence,
not a fault — ADR-0194), and a gate whose output the readers could not parse all say UNKNOWN. An
introduced failure outranks all of them. **A gate that ran vacuous is reported, not answered:** "green
(vacuous: nothing changed, so nothing was checked)" means there was nothing in its scope, so it
inherits the answer the rest produced and appears in `WHAT RAN` and, for a SAFE, on the first line —
it may not manufacture a block, because a documentation-only change would then be unpassable by
construction (5 of main's 20 newest revisions, ADR-0194). Under the verdict: what ran with its
command and exit, what did not run (every catalogue gate, named with its command), what was already
red at base (attributed, not blocking), what sits outside every scope, and the named debt.

Coverage is measured, not assumed: a run counts as suite evidence only if it executed a test file
`verify_tally` names for the fast gate, and the bar is the test files that reach this change —
with the suite-wide fraction printed beside it, so a green that is about 2 of 611 files says so.
Exit 0 SAFE, 1 NOT SAFE, 2 UNKNOWN, 3 usage. **`make` returns 2 for any failed recipe**, so `$?`
cannot tell NOT SAFE (1) from UNKNOWN (2): the target prints the tool's own code on its last line,
`verdict: exit 2 — 0 = SAFE; 1 = NOT SAFE; ...`, to stderr so `ARGS=--json` stays parseable — the
same rule `make mttc` follows. A caller that needs the code as a code runs `scripts/verdict.py`
directly.

**Measured on merged history, before and after the fixes.** S2b transplanted the gate into the 20
newest revisions `origin/main` had already accepted: 13 of 20 blocked, **0 reached `SAFE`**, and 3 of
the blocks were absence answered as a block. Re-run on the same 20 with the fixed gate
(ADRs [0192](adr/0192-evidence-qualifies-by-content-not-by-sha.md) and
[0194](adr/0194-absence-is-unknown-and-vacuity-is-not-a-block.md), table and commands in the ADR):
**10 blocked, 5 `SAFE`, 5 `UNKNOWN`, 0 false alarms among the 10 clean changes.** The two blocks that
remain among non-artefact rows are the gate being right: both trees were red by their own recorded
size budgets. The gate is still **advisory** until the owner promotes it on a larger n.

**`verify-fast` is advisory for a change, and nothing was deleted.** The suite is not less run: CI
(`verify.yml`) still runs the observed backend cut on a pull request and on a push to `main` (a
branch push with no PR runs nothing); the nightly job runs
`backend/tests -m "not slow"` with coverage, `backend/tests harness/tests -m slow`, and vitest —
the full verification is nightly's (16 Dec ruling), and `make verify-full` is its local
one-command equivalent. *Advisory is about blocking a merge, not about running* — the suite is what turns
a real assertion red (14 of the 19 replayed defects are caught by a test the fix had to write);
this gate is what stops a merge that has no evidence at all, and what keeps somebody else's red
from stopping yours.

**`mttc` supersedes `mttr` for the speed claim.** `mttr` times a *signature* until some later run no longer carries it, so a run that never executed that test counts as resolution — a proxy for "someone fixed it". `mttc` times a *test file* from its first red to the run that **closed** it: green there with the file observed at least as widely as when it failed, or a failure recorded as pre-existing (`$OBS attribute <run-id> <file>`, INSERT-only; `test_results` is never mutated). A red nobody closed is counted in `never_attributed` and never folded into a median; until the lake holds enough runs **and** enough closed episodes — the page names both floors, which are constants in `reports_sql/attribution.py`, not parameters — the answer is `UNKNOWN — insufficient history`, never `0`. The page states both rules, and prints the run count beside every duration: wall clock moves with the machine, counts do not.

## 2c. `make tests`: a suite run that reaches the lake

**The command lanes type, fixed once.** `make tests FILES="a.py b.py" [WHY="…"] [TIMEOUT=600]
[MEM=4000]` runs that selection under `scripts/memguard.sh` and prints one line —
`tests: 62 passed, 0 failed, 0 error, 2 deselected, 0 skipped · 41 s · peak 604 MB · exit 0` — then
exits with **the child's own code**. It replaces the shape `memguard.sh … > /tmp/x.log; grep -E
"passed|failed" | tail -5`, whose status was `tail`'s (a red suite read green), whose grep did not
match `error` (a collection error printed nothing), whose `--deselect` carried no reason, and whose
run never reached the lake.

**Three refusals that are the point of it.** The counts come from pytest's own buckets
(`scripts/pytest_counts.py`), so `error` is a number and a run that recorded none says `counts not
recorded` rather than printing zeros; a `--deselect` with no `WHY=` is refused by name; and the cap
is priced from the memory lake when the files have recorded peaks, or printed as **guessed** with
the `make cost` line that would price it (`scripts/tests_cmd.py`). The deselected count is what
pytest really took out (`pytest_deselected`), not how many flags asked: a `--deselect` whose
node id matches nothing is **silently a no-op** in pytest, so the line says
`--deselect matched nothing … those tests RAN` rather than reporting a skip that never happened.

**A receipt is evidence that something ran, never evidence of what passed.** The guard appends one
JSON line per run to `<runs>/receipts.jsonl` (`$VISIBILITY_HOME`, default on), and `observe
ingest` or `make tests` folds it into the lake as a `receipt` run row carrying peak, seconds,
command, exit and sha. It has **no per-test rows**, so `make verdict` names it in `WHAT RAN` and
cannot read it as an executed owner test: an absence of evidence stays UNKNOWN, and a receipt
never pretends to fill it.

**Kit-guarded make targets fold their own receipt.** When `MEMGUARD_KIT` names the target, the
default `receipts.jsonl` path is in use (no `MEMGUARD_RECEIPTS` override) and a lake already
exists beside the runs root, `scripts/memguard.sh` runs a best-effort receipts-only catch-up
after appending its row. A missing lake is not created — the row stays in the JSONL for the
next `observe ingest` — and a fold failure warns on stderr without changing the guarded
command's exit code.

**When `verify-changed` runs the selection, the pytest child is also observed.** The gate sets
`TDTOBS_TESTS_OBSERVE=verify-changed` for its guarded `make tests`, so the child becomes `observe
run verify-changed -- uv run python scripts/pytest_counts.py …` and the lake gets a
**test-bearing** run (`test_results` included) beside the receipt. A bare `make tests` keeps the
receipt-only contract; only the gate asks for the observed run, because its `selection_runs` row
must join one.

**The receipt can be priced in CPU (capacity lane).** `seconds` alone conflates a run asleep on IO
with one that took four cores for the same wall time, and that conflation is how a profiler would
recommend the wrong rung. `scripts/memguard.sh` now writes, beside `peak_mb` and `seconds`:
`cpu_s` (`ru_utime + ru_stime` of the child, from `wait4` — the shell's `wait` cannot see it),
`nproc`, `njobs` (the pytest worker count actually run, `null` for anything else), `load1_start`,
`load1_end`, `nice`, `wait_s` (whole seconds the capacity queue held the run: `scripts/memguard.sh`
times the gap between the helper's `capacity=pending` plan and the plan that answers admission,
because its `seconds` clock starts only after the queue -- `0` when the run never queued, absent
when no helper ran), and the admission verdict `weight` · `label` · `gate` · `bypass` · `capacity`
(`held` · `gate` · `bypass` · `inert` · `off` · `refused`). The fields are **additive**: the schema
version does not move for a new key, and every row written before them still parses (`cpu_s` is
then absent, and the profiler says `tier from ram (no cpu_s in these rows)` rather than treating
the absence as zero). `capacity=inert` is a read-only checkout that could not write a lock file and
`capacity=off` is `MEMGUARD_CAPACITY=0`: a guard that failed because it could not get a core would fail
instead of measuring, so the run happens and the row says which kind of unguarded it was.

**The receipt says which kit verb ran, and which lane.** `<runs>/receipts.jsonl` held **92 rows
and 0 named a kit target**, so "are lanes using the toolbelt, and when" was an attestation read
by hand. The eight guarded targets (`quick`, `selftest`, `lane-start`, `law-check`, `log-lint`,
`harness-docs`, `lanes`, and `verify-fast`) now run under this same guard: one `KIT_GUARD` in the
Makefile sets `MEMGUARD_KIT=$@` (not `TDT_`-prefixed: `Settings` refuses unknown `TDT_` names and
the guarded child builds the app — 16 Dec, `TDT_KIT` made the gate's suite stage uncollectable for
every lane; the guard's own caller parameters are `MEMGUARD_LANE`, `MEMGUARD_CLASS`, `MEMGUARD_WEIGHT`,
`MEMGUARD_LABEL`, `MEMGUARD_CAPACITY`, `MEMGUARD_CAPACITY_NOWAIT` and `MEMGUARD_CAPACITY_POLICY`
for the same reason, so a nested guard keeps them — and personal policy rungs are
`MEMGUARD_<RUNG>` env vars, tabled in [CAPACITY.md](harness/CAPACITY.md)), so the row carries **`kit`** — the target make
actually ran, `null` for a plain guarded command — and **`lane`**, derived so that a lane never has
to remember to name itself: `MEMGUARD_LANE` (`lane_source: env`), else the branch (`lane/<name>` → the name, any other
branch → its own name, `lane_source: branch`), else a detached head as `detached:<short-sha>`
(`lane_source: detached`), because `HEAD` is not a lane. The source is recorded because an
explicit id and an inferred one are different facts. This is the join the adoption trial reads: its
first blind lane ran real guarded commands and `make trial-report LANES=blind-01` printed `0 of 0
measured`, because `lane` was only filled when the guard was handed one and no brief mentions it.
The guarded child's environment is scrubbed of every `TDT_` name the tree's non-test sources
mention (`scripts/`, `harness/`, `backend/app/`, root `conftest.py` and `Makefile`) minus the
`TDT_` names `Settings` declares: a name the app reads directly (`TDT_API_HOST`) is removed, a
mis-typed setting still reaches `Settings`, and an identifier such as `OBSERVER_OWNED_TDT_ENV`
mentions no name.
`verify-fast` is the gate rather than a kit verb, and it is the one guarded target whose own cost passes the kit's caps
(a measured suite peaks at 2 053 MB), so it raises `KIT_CAP`/`KIT_TIMEOUT` **target-locally**: the
row proves the gate ran, and the guard may not become the gate's new way to fail. Both fields are
additive, like `cpu_s`. The default lake is `home.run_root()`, the resolver every reader uses: the old
`${top}/.cache` was the **worktree's** file, so a lane that ran where lanes run recorded rows that
died with the worktree (measured 15 Dec). What the row still cannot see: a lane that types
`uv run python scripts/quick.py` directly (no recipe, so no `MEMGUARD_KIT`), a run whose
`MEMGUARD_RECEIPTS` points elsewhere, and a checkout whose lake belongs to another clone — the row
is written, but not in the file the reader counts.

**The row now says what it printed and what kind of run it was — and the lake is audited.**
Receipt rows are **never pruned** by `prune_lake` ([decision](../decisions.md)): an `observe ingest`
pruned 794 of 994 receipt rows on 16 Dec and the adoption denominator fell from 89 sessions to 34
while the append-only JSONL still held all 89. Retention bounds what a run *wrote*; a receipt is
~600 bytes and the index of a record nothing prunes. `receipt_sources.runs_indexed` records how many
runs an ingest left in the lake, and the report refuses if `rows_stored` ever drops below it — so
the policy can change back only loudly. Two
fields the guard writes at the call site, because no later reader can know either: **`class`**
(`lane`/`review`/`gate`/`build`; `MEMGUARD_CLASS` when a caller sets it, else `gate` when the capacity
policy put the run behind the gate rung, else `lane`) and **`bytes_out`** (the child's stdout length,
measured as the redirect target's growth through a copy of fd 1 — `null`, never `0`, when stdout is a
terminal or a pipe, because wrapping the child's stdout would change what it sees). `gate` as
"which make target ran, or `manual`" is **not** a new field: `kit` already owns that fact and the
row's `gate` is the capacity rung's boolean, and a third owner for one fact is the defect this page
keeps recording. An intermediate `gate_target` (`kit` or `manual`) was written and then deleted —
the eight rows the gate rung actually touched all carry `kit: null`, so calling them "manual" was a
second name for a fact `kit` owns, and the wrong question. `gate` is stored as the boolean it is.

The audit itself: **`make adoption ADOPTION_ARGS="--since <iso> --until <iso>"`** prints the fraction and
its denominator for a *stated* window — rows and their period, sessions, sessions with a
corroborated guarded run, sessions that used a scoped command, the denominator and the **`unparsed`
count, printed even at 0**. Both bounds must be ISO-8601 UTC (`2026-12-15T00:00:00Z`); anything
else is exit 2 by name, because `--until not-a-date` sorts above every stamp and so discarded
*nothing* — it printed the all-time rate as if it were the window asked for. The page echoes the
window it was given, and the fraction is printed beside the three other populations it could have
been a fraction of (invocations, sessions with a corroborated `kit`, sessions that used the guard),
because any one of them alone is a rate among lanes that already ran under the guard. The same fraction is a canned report over the lake
(`make visibility-report REPORT=receipt-adoption`), which **refuses itself** — every count `—`,
`trusted: REFUSED: <why>`, exit 2 — when the index holds receipt rows that predate the verdict, or
no rows at all. A refused page is not a smaller number: it is the statement that this lake cannot
answer. Computed from the verdict the ingest stored in
`env_snapshots.extra` (`scoped`, `bypass`, `kit_corroborated`, `session`, `class`, `gate`, `bytes_out` +
`bytes_out_state`, `schema_version`) by
the one classifier in `tdt_test_visibility/commands.py`. Two stores, one rule: agreement is a fact
about the lake, and a disagreement names a defect in it — which is why the pair is tested
(`harness/tests/test_visibility_receipt_adoption.py`) and not just printed. A new
`receipt_sources` row records each `receipts.jsonl` an ingest read (path, bytes, sha256, rows,
**unparsed**), because the lake only ever saw the rows that parsed: an index of the read, not a
second copy of it. When `unparsed` grows, ingest warns once on stderr (`visibility: receipts: N
unparsed line(s) skipped in <path>`); the corrupt line is skipped, never rewritten, because
`receipts.jsonl` is append-only. The lake file is `.cache/tdt-visibility/visibility.duckdb` beside the run dirs
(`run_root()`; `VISIBILITY_HOME` moves both), it is gitignored and rebuildable from the JSONL with
`make visibility-ingest` — so a fresh clone states no number until it has run something, which is
the honest answer and not a green zero. **Schema version 3** (`schema.SCHEMA_VERSION`) renamed `env_snapshots.knobs` to `parameters`: a
writable connect (any ingest or merge) applies a guarded `ALTER TABLE … RENAME COLUMN` to an
existing v2 lake, and merging an older lake reads its `knobs` into `parameters` instead of
dropping the column. Reads never migrate a lake: an unmigrated v2 lake renders the binder error
naming `parameters` until the next writable ingest (or delete the gitignored lake file and re-run
`make visibility-ingest` to rebuild it). To reproduce the adoption page without a real lake, point
`VISIBILITY_HOME` at the committed synthetic sample,
`VISIBILITY_HOME=evidence/adoption-sample make adoption ADOPTION_ARGS="--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z"`
(see [ADOPTION.md](harness/ADOPTION.md)).

**Admission is CPU, and the rungs are data.** `harness.toml` `[capacity]` holds `cpu_budget` (5
cores of 18, owner rung 18 Dec), `wait_s`, `max_njobs`, `nice`, `gate_slots`, `gate_priority`,
`load_ceiling` and `tier_overrides`; `harness/core/capacity.py` reads them, defaults the ones the
file omits, prints which file they came from, and lets a person override any scalar rung from the
environment (`MEMGUARD_CPU_BUDGET=5`, table and precedence in [CAPACITY.md](harness/CAPACITY.md)).
Admission and `conftest.py` both read the active profile through `load_profile(...).policy`. A reservation takes `flock` slot files under `<runs>/.capacity/`
and holds them for the child's life, so the kernel — never the metadata inside the file — decides
whether a core is free, and a `kill -9` frees it. `load_ceiling` ships **off** and that is a
measurement, not a preference: this machine measured load1 31.13 at 18 cores, so `0.35 × nproc`
(6.3) would have refused every guarded run.

**`make capacity-report`** (`ARGS=--json` for the queue) prices `<runs>/receipts.jsonl` per command
class from a printed mapping — n · peak p50/p95 · `cpu_s` p50/p95 · seconds p50/p95 · kills — and
then prints the weight the queue books: `cpu_s p95 / seconds p50` cores at n ≥ 5, the named RAM
tiers for classes whose rows predate `cpu_s`, and `tier unknown (0 receipts) — assuming 1 core` for
a class with no rows, because an unmeasured class that is omitted reads as free. p95 appears only
at n ≥ 5 (`n<5, not reported`); a row with a null peak is excluded from every column **and
counted**; a kill is exit 124/137 or `seconds` within 2 s of the cap, and the page names which rule
fired; a class whose runs all died of their cap says `p95 is a lower bound (all runs killed)` rather
than presenting the cap as the work's duration. It exits 2 when it measured nothing.

## 3. Budget state

```sh
$OBS report error-budget --runs-window 20
$OBS report error-budget --runs-window 20 --strict                              # exit 1 on any BREACH (renders first)
$OBS report error-budget --runs-window 3  --strict-metric flake_rate,failure_rate
$OBS report desk-debt --runs-window 20                                          # worst desk first; clean desks last, visibly
```

| Metric | Budget | Definition |
|---|---|---|
| `flake_rate` | printed by the report | nodeids with both pass and fail / tested nodeids |
| `failure_rate` | printed by the report | failed / decided (pass+fail); unknowns excluded |
| `duration_drift` | printed by the report | p95 `total_ms` vs prior window |

- Windows count only **complete** runs (≥1 decided, ≥80% decided, ≥25% of largest run) so truncated/tiny probes can't manufacture drift; <3 runs (or no prior p95) ⇒ `insufficient history`, never breaches.
- `--strict-metric` scopes BREACH to listed metrics (only valid names above); combined with `--strict`, the metric list wins. On other reports / unknown metrics the report still renders, then exit 2 with the reason (and valid list) on stderr. `--strict` on non-budget reports is a no-op exit 0.
- Budgets are SQL constants — no budget parameter exists; changing one is a reviewed `reports_sql` change.
- **Status: warn-only, not gating** (current wiring and threshold values live in `nightly.yml`/`verify.yml` and the report's own `budget_pct` output — this page deliberately doesn't copy them). `duration_drift` (pooled, noisy) is do-not-gate until matched-nodeid p95 exists; flake/failure may gate after enough evaluated windows with no unexplained breaches, separate change. A BREACH is a loud log line today.
- `desk-debt`: failing results, flaky nodeids, p95 ms, skips by desk (heuristic: `test_curated_<topic>_*.py`→`curated/<topic>`, other `test_<desk>_*.py`→`<desk>`, else basename).

## 3b. The product's own runtime (not only the suite)

Telemetry is on by default. `Settings.telemetry_dir` defaults to
`<repo>/harness-local/performance` — the private `0700` directory the recorder
creates, the path the worker and API both write and `lake._performance_dir`
already falls back to. `TDT_TELEMETRY=false` (or an empty `telemetry_dir`)
disables it: no directory, thread, middleware or SQL listener. Override the
path with `TDT_TELEMETRY_DIR` — the one env name — and narrow the kinds with `TDT_TELEMETRY_KINDS`
(`jobs,http,resources`, empty = all). Every request appends one `product_spans`
row: route *template*, status, `duration_ms`, `query_count`, `rows_returned`,
`response_bytes`. `$OBS ingest` copies it into the lake beside the worker's job
spans.

```sh
TDT_TELEMETRY_DIR=~/.dailytea/performance make dev-api   # optional override; default needs none
$OBS ingest                                       # spans=<n> now counts request spans too
$OBS report product-latency                       # per route: p50/p95/p99, queries, p95 vs prior window
$OBS report n-plus-one                            # routes over 10 queries/request, with queries_per_row
$OBS report compose-families                      # per compose family: n, median, p95, share of compose median
$OBS report route-risk                            # per route: p95, queries/row, covered lines, tests, failures
$OBS report blind-spots                           # handler modules no test covers, by routes owned
$OBS sql "SELECT route, count(*) AS n, quantile_cont(duration_ms, 0.95) AS p95 FROM product_spans GROUP BY route ORDER BY p95 DESC"
```

- `route-risk` and `blind-spots` join the two halves through `route_owners`: the
  `(route template, method) → handler module` map derived from the FastAPI app
  when an ingest has product spans to explain (no hand-kept table, no product
  app import in a report). Three states stay distinct: no map row is `unmapped`
  (renamed or removed route — unknown, never "uncovered"); a lake with no
  coverage rows at all says `no-coverage` and `blind-spots` renders empty
  ("not collected" is not "untested"); a mapped module with no covering test is
  `uncovered`. Both reports' thresholds are SQL constants in
  `reports_sql/routes.py` — reviewed code edits, not parameters; `failures` counts
  the module's failing tests over the newest `--runs-window` runs, while
  coverage itself is read over every retained run.
- `compose-families` reads the worker's one aggregated row per compose family per job
  (`compose.facts`, `.editorial`, `.arrangements`, `.templates`, `.crowns`, `.axes_trials`,
  `.settle_pinned`, `.critic`; the vocabulary is `backend/app/compose_families.py` and the
  recorder refuses anything else) joined to that job's `compose` span over the newest N
  compose jobs. Families are nested phases, not a partition — the critic runs inside the walk
  phases — so shares can add past 100 %; share is of the window's compose median and a family
  with no row is absent, never a measured zero. One compose job is one `job_id`: a reaped job
  keeps its id and can run again, so one job can hold two attempts' `compose` spans and family
  rows; the window keeps the latest span and each family's latest row, counting the job once.
  `compose-stages` stays the all-spans table.
- A window is *requests per route* (`--runs-window`, default 20) — the product
  has no test runs. Widen it (`--runs-window 500`) before trusting p99, and keep
  in mind that each window is each route against itself, so a rare slow route
  cannot hide a 3x regression on a fast one.
- Empty means **not measured** (the API never ran with the setting, or nothing
  was ingested), never "fast".
- Ids never reach the lake: `route` is the template the code owns, so a group-by
  answers "which route" rather than "which request"; unmatched requests share
  `/{unmatched}`.
- `duration_ms` runs to the last body chunk, so a streamed response is measured
  rather than timed to its first byte.
- Cost with it on (loopback `uvicorn`, one machine, measured 2026-12-13): the
  middleware and SQL counter are indistinguishable from zero (below the ±60 µs
  run-to-run spread); the DuckDB writer costs roughly **80 µs of CPU per span**
  in-process (≈16 % of one core at 2 000 req/s, ≈0.2 % at 20 req/s), and nothing
  was dropped at 1 100 req/s.

## 4. Affected-test selection (shadow)

```sh
$OBS affected --base origin/main              # nodeids, one/line, pipeable
$OBS affected --base <ref> --json             # + mode, per-nodeid reasons, uncovered_changed, stats
$OBS affected --base <ref> --record --pr 123  # also log selection_runs (--pr default: local; --base REQUIRED, --help is a usage error)
make escape-rate                              # the landing's escape rate: selection vs the truth run at the same sha
make land-suite BASE=<integration tip>        # the landing: records its shadow selection, then the observed truth run
```

**Shadow only: no runner enforces it; nothing is skipped because of it.** `--json` reasons are the audit trail (`direct:<src>:<lines>`, `neighbour:same-desk:<desk>`, `fallback:same-desk:…`, `import:<module> (depth N)`, `history:…`, `new-test:<file>`, `core:seam_checks:…`, `safety-valve:selection-too-broad`).

- `mode=coverage` — direct changed-line hits in the latest ok pytest coverage run (≤7 days old) + same-file/same-desk neighbours of direct hits + previously-failing non-flaky tests on changed desks.
- `mode=fallback` — no usable/stale coverage (cold start): same-desk only, and `uncovered_changed` lists every changed code file. Gaps are reported, never dropped.
- `mode=all` — **safety valve:** selection >60% of the known universe ⇒ select everyone known. The universe is the tests the lake knows, *not* that set plus the nodeids the import closure discovered on disk — a valve must not judge a denominator the answer inflated. Cold-start lakes hit this trivially (verified: empty lake → `mode=all`, core tests only); read it as "not yet meaningful".
- **Import closure (any mode):** a test is selected when its own AST imports reach a changed file through `selector_closure.ModuleGraph` — `C <- B <- A`, resolved to repo *files* so `scripts/lanes.py` is found whether a sibling calls it `lanes` or `scripts.lanes` (relative imports resolved). The reason names the changed module and the depth (import edges from the test), because an impact that went through two modules is not a one-hop fact. `MAX_TEST_DEPTH = 4`: deeper reach is **not** selected, and `stats.import_closure_cap_hit` names the files that fell past it. An unbounded closure selects everything and therefore says nothing. **Importer identity is the file, and a package is imported by its directory name** (`from app.comp import x`), so a package `__init__.py` has real importers; its fan-in used to read 0 for 13 of 50 packages and the closure lost 9.2 % of its selections — never filter candidate importers by the literal basename `__init__` again. **And importing a submodule imports every package above it:** `from app.schemas.editions import FacetView` names no package, but python executes `app/schemas/__init__.py` before it, so the package is an importer at one hoisted edge and the package's tests sit one hop closer than the module count suggests. Measured on this tree (60 `backend/app/**` files, `random.Random(7)`): the pre-fix graph selected **5 759** nodeid pairs over that sample and the submodule edge brings it to **6 440** — 10.6 % of the answer, with `fan-in 0` + `nothing imports this; a change here cannot reach a consumer` printed for `backend/app/schemas/__init__.py` (19 importers) and `backend/app/onboarding/__init__.py` (6) before it. Re-measured 15 Dec 2026 against the same sample with the importer prefilter switched off — the graph's own "true" side — both read **6 440**, so the closure now loses **0.0 %** of its selections to a missing edge; the 681 pairs are recovered, not lost. Only *runtime* imports hoist: nothing under `if TYPE_CHECKING:` executes. The printed line carries the closure's breadth (`import closure: depth 3 of cap 4 · 131 of 8579 nodeids (1.5 %) + 4 the lake has never run`) because a depth without a breadth reads as a complete answer.
- **Fallback honesty:** desk-name matching misses tests whose filename desk differs from the source desk they exercise, except tests that reach a changed file through the import closure. Plain mode prints four stderr lines — `mode=… stale=… coverage_usable=…`, `graph:`, `escapes:`, and `import closure:` when it reached anything or hit the cap — because a 1.4 %-built graph is a sample, not a verdict. Read them before trusting a pipeable list. **Backtests are invalid:** selection reads the whole lake regardless of cutoff (universe leakage), so historical replays overstate quality; escape evidence counts only forward-recorded selections.
- Always, any mode: changed/new test files run themselves; always-core seam checks (`harness.toml`) never expand neighbours. Check the path taken via `--json` → `stats.coverage_run_id/coverage_usable/stale_coverage/import_closure_*` and `graph`/`escapes`.
- `graph:` line (`impact_numbers.graph_size`): source files with coverage edges against the files a coverage run *could* record (`coverage_collect._SOURCE_PREFIXES` + the frontend suffixes), and coverage nodeids against the test files the lake has observed. Measured 15 Dec 2026: `17 … of 1241 recordable (1.4 %) · 75 nodeid(s) of 744 manifest tests`.
- `escapes:` line (`impact_numbers.escape_report` over `selector.compute_escapes`): escaped failure pairs over not-selected failure pairs, summed over the last 20 recorded selections and scored only against a **truth run** — a trusted (`green`/`red`) observed run of the landing's own stage, `stage='land-suite'` (`escape_scoring.TRUTH_STAGE`; written by `make land-suite` through `observe run land-suite`), whose clean `git_snapshots.sha` equals the selection's `head_sha`; a run at another sha, on a dirty tree, or of another stage at the same sha (a partial fast run — tests it never executed would read as "no escapes") never counts. The base-failure exclusion reads any clean observed run at `base_sha`; only the truth run owes the stage. **Three states, never a bare `0 %`:** `NOT MEASURED (n=0 selections judged …)` when there is no recorded selection or none with a truth run at its sha (the line names the command that would produce one); `judged — 0 not-selected failure pairs` when a truth run judged the selection and every failure it had was inside the selection (zero escapes, a measured fact); and `K/N not-selected failure pairs (R %) · excused E · pre-existing P · J selection(s) judged · over-selection X/Y` when pairs exist, where `N` includes excused (flaky or signature seen before the selection) and pre-existing (failing at the `base_sha`) pairs, and `X/Y` is selected nodeids that passed over selected nodeids the truth run contained.

### The inverse question: `make impact FILE=<path>`

```sh
make impact FILE=backend/app/composition/walk.py
```

Fan-in (files importing it), fan-out (files it imports) and the tests that reach it through the same closure, each with its depth. It reads the same graph as the selector, so the two answers cannot drift; `scripts/seam_impact.py` stays the *diff* receipt (what a branch touched, which seams) and is deliberately a separate script — a git range and a path are different inputs with different questions. When nothing static imports the file it says so in a sentence: nothing static imports this, so a change here cannot reach a consumer — the answer that makes a deletion safe, and the reason fan-in is the graph read backwards. **Five cases print instead of that sentence:** a `conftest.py` (`loaded implicitly by pytest for every test under <dir>` — no import statement exists to find); a module a test loads from its own directory (`from impact_fixture import …` after `sys.path.insert(0, str(HERE))`): python puts a script's directory first on `sys.path` and pytest prepends a test file's, so the **sibling is the module** and `fan-in` counts the edge instead of calling it unreachable; a file whose only importers are `if TYPE_CHECKING:` imports (`fan-in 1 (1 typing-only)`, then `no runtime consumer`), and a file a **declared load site** opens by path (`fan-in 1 (declared load site): backend/app/plugins/host.py — loaded by path (host.py:105 spec_from_file_location), not by an import`). **A consumer that is not an import must be declared in `selector_closure.LOAD_SITES`, and a declared row is printed as declared — never inferred.** The graph's contract is static imports only, so a path edge would be a guess, while a row naming the loader, the glob it opens, the file the loader itself requires beside the folder, and the line that does it can be checked in one look. The nine plugin packages are why the table exists: `backend/app/plugins/host.py` finds a folder with `sorted(root.iterdir())` (:63) and executes `<folder>/<manifest.id>/__init__.py` through `spec_from_file_location` (:105), so no import statement and no path constant names them; they read `fan-in 0` and printed the sentence until the row was declared (15 Dec 2026: 9 of 9 print the declared line, 0 print the sentence). A row holds three things, each pinned by a test: the folder must carry the manifest the loader requires (a stray directory is not claimed), the loader is checked against the tree (a copy without `host.py` prints `declared load site … is a file this tree does not have` rather than a consumer), and the glob is matched in full (`Path.full_match`, not `Path.match`, whose right-anchoring claimed the fixture package from the shipped row as well). The fifth case is a file a **declared data edge** names (`harness/harness.toml [[visibility.data_edges]]`): a data file a test opens by path (`evidence/projection/census.json`) or a python writer it launches (`evidence/projection/census.py`), where the row names the glob, the test files and why — `selector_closure.data_edges` reads it, `scripts/impact.py` prints the row as declared, and `scripts/tests/test_blind_inventory.py` fails on a row whose test is missing or whose glob matches no tracked file. Two limits stay: a declaration is data a human reviews, so a new loader that nobody declares is still invisible; and the closure counts imports only, so the tests that open a plugin by path hang off `host.py` — run `make impact FILE=backend/app/plugins/host.py` for them. Limits printed on every receipt: string/`importlib`-bound modules and fixture-mediated dependencies are invisible unless a row declares the site, which is what the table is for.

**The branch answer is a ladder, and it names its rung.** `make impact-base BASE=<ref>` prints the same selection `make verify-changed` runs, and each rung is named on the verdict line: **`imports`** — the reverse closure, depth-capped at 4; **`pytest`** — a `conftest.py` covers every test under it, a changed test file runs itself (pytest loads that very file, and nothing has to import a leaf), and a helper no test names covers the tests in its directory; **`deletion`** — a removed file has no edge left to follow, so the import statements that still name it are read from the tree, and the files that named it at `base` are read from the base tree (one `git show` for the base `harness.toml` and one `git cat-file --batch` for the candidate texts: `touched` plus the head-tree namers when the layout is unchanged, every graph file when the layout changed); the tests that reach either are selected, and the clause reads `deletion (N importer(s) named it)` and/or `deletion (K base-tree importer(s) named it)`. A rename is mapped old -> new from git's own rename detection (`git diff -M --name-status --diff-filter=R`): the new path is in the changed set, the statements still naming the old path seed beside it under `rename (N moved path(s))`, and a true removal with no namer keeps the deletion fallback (`scripts/impact_deletion.py::renames`); **`declared`** — a changed file matched by a `[[visibility.data_edges]]` row selects the test files the row names (`declared (N changed file(s), M declared test(s))`), covering the data files and python writers no import statement names. The path-opened plugin packages (`plugins/<id>/**` -> the tests that load them) and `backend/vulture_whitelist.py` (on vulture's argv) are declared the same way, so a plugin-path diff selects its owning tests instead of the whole suite; a load site with no declared row still falls back loudly (`load site:`). A blind non-test python file (no importer, not a conftest/helper/load site/declared edge) still hands the whole suite back and names the file and both exits (`[[visibility.data_edges]]`, or a reason in `scripts/blind_pins.json`); the 14 remaining blind files are pinned there, `scripts/tests/test_blind_inventory.py` reds on a new one, and the list may only shrink. The same verdict line carries the cap's cost (`depth ≤ 4 dropped N file(s)`) and the dropped files are listed, because a bound printed beside a selection is a measurement and a bound hidden behind one is a proof nobody made. The cap is measured, not guessed: a forward walk from all 753 test files on 15 Dec 2026 found 3 of 1 752 files reachable *only* through more than 4 edges (`backend/app/core/highlight_capture.py`, `backend/app/models/item_versions.py`, `backend/app/repositories/highlight_marks.py`), so a cap of 5 would buy those three and nothing else measured. What the ladder cannot place still hands the whole suite back and names the file; one of those causes is about the tree rather than the change — a checkout whose `harness/harness.toml` declares no `[visibility] path_roots` resolves no import name at all, and prints `no layout: …` instead of `nothing imports this` (20 of the 30 commits measured on 15 Dec 2026 sit in such trees). A helper in a test directory that no test names is the other side of the same coin: the single-file answer prints `no import statement names this, and it sits in a test directory …` and the branch answer selects that directory's tests.

**The landing records its own selection, and `make escape-rate` reads it.** `make land-suite BASE=<integration tip>` (`scripts/land_check.py::run_suite`) first runs `observe affected --record --base <BASE> --head <sha> --pr <sha> --json` at the tree's head sha and then runs the full `scripts/tests` suite through `observe run land-suite`, so the selection's `head_sha` and the truth run's clean `git_snapshots.sha` are the same sha in the same lake (a landing in a linked worktree reads the clone lake via `shared_checkout`). The green receipt `evidence/suite_green.json` takes `passed`/`failed`/`skipped`/`xfail`/`tests` from that truth run row — `skipped` excludes xfails and `tests` is `passed + failed + skipped + xfail` — and refuses exit 2 with no receipt unless the run's `git_snapshots` row is this tree's head sha with `dirty = false`. Recording is telemetry: a refused selection prints its line and never changes the suite's exit code; without `BASE` no selection is recorded and the line says so. `make escape-rate` (`scripts/escape_rate.py [--last N] [--from <visibility.duckdb>] [--json]`) prints one line per recorded selection (judged with pairs/escaped/excused/pre-existing and the over-selection, or `NOT MEASURED` with the reason) and the same `escapes:` summary line, from `impact_numbers.escape_scores`/`escape_totals` over `escape_scoring.compute_escapes` — one scorer, one denominator. It is a reader: exit 0 on every answer including NOT MEASURED, exit 2 only for an argument it cannot honour. **What it cannot see:** federation cannot carry `selection_runs` (`schema.TABLES` leaves it `travels=False`), so nightly's "Compute selector escapes (shadow)" step over the accumulated `nightly-lake-*` chain is dead by construction — it prints "no recorded selections yet" every night and its raw `compute_escapes` call is unfiltered by mode. The wiring stays; the landing's own lake is the only place the join exists. Consumers today: verify.yml records per-PR (`--record --pr <n>`, continue-on-error, after ingest); nightly scores the latest recorded selection; and **`make verify-changed` logs its file-level selection itself** — `selection_runs.run_id` is the **observed test-bearing run** the gate performed (`observe run verify-changed` via `TDTOBS_TESTS_OBSERVE`; the fallback joins the inner `observe run verify-fast`, whose run id `TDTOBS_RUN_ID_OUT` publishes to the gate's private file), `selected_nodeids` carries the selected test *files* with their rule, and `mode` is `verify-changed:selected` or `verify-changed:fallback` (the escape score reads only the shadow selector's `coverage`/`fallback`/`all` rows). A stage whose observed run never started (the frontend floor has no observer) records a `sel-…` selection id instead: no `runs` row carries it, so the report shows it as *not measured*. `observe affected` prints the escape line on every run (read-only scoring by default, written back only under `--record`):

```sh
$OBS sql "SELECT run_id, pr, mode, len(selected_nodeids) AS selected, len(escaped_nodeids) AS escaped FROM selection_runs ORDER BY created_at DESC LIMIT 5"
```

Thresholds reported, not gated (values in the `nightly.yml` comment); gating after enough evaluated windows, separate change.

**What a selection cost:** `$OBS report selection-cost` joins each verify-changed `selection_runs` row to its **test-bearing** run (`_shared.TEST_RUNS`) and its `test_results` on `run_id` and the selected file (nodeid-shaped and `./`-prefixed entries normalised to a bare path), emitting `run_id`, `pr`, `mode`, selected files, timed tests, results, selected ms against the run's summed test ms, share, worst 3 files — plus `status` `measured` / `not measured`. **What it cannot see:** a row whose run is a receipt (`make tests` lands a receipt with no per-test rows by contract), a `sel-…` selection id (the frontend floor has no observer, so its row is recorded unmeasured), or a run with no `test_results` is shown **not measured** with NULL metrics, never dropped and never zero; shadow-selector rows (`mode` `coverage`/`fallback`/`all`) store nodeids and are not part of this report.

## 4b. Is this red mine?

The repo-wide static gate is honestly red for reasons that predate your change. Do not hand-build a clean worktree to find out — ask:

```sh
make verify-static-delta                      # ruff, format, pyrefly, sizes: origin/main vs here
make verify-static-delta BASE=origin/dev      # any other base; never rely on the old HEAD default
make verify-static-changed                    # scoped over the python files this branch touched
make verify-static-changed BASE=origin/main   # ... against any base; default is this checkout's claim
make verify-static-changed BASE=HEAD          # uncommitted edits only (the form it used to always use)
make verify-static FILES="a.py b.py"          # scoped by hand
```

`verify-static-delta` runs the same four checks at `BASE` and here, compares failure *signatures* as sets, and fails only on failures this tree **introduces**; pre-existing reds are reported, not fatal. A signature is a tree-relative path, so a base checked out under another spelling of the same directory (`/var/…` on macOS for `/private/var/…`) yields the same keys as this tree. Every summary line carries the tool's own exit code — `format: 0 failing (ruff format exit 1)` — because a bare `0` cannot be told apart from a parser that quietly stopped matching its tool's output (the `format` check was blind to ruff 0.16's output and said `0 failing` on six red files). `verify-static-changed` includes untracked and renamed python files, so a new test file cannot slip past. The size gate has no path filter, so it stays repo-wide — `make check-sizes-changed` is the scoped form, and `make check-sizes-delta BASE=<ref>` the table beside it: one row per changed file with `now N  budget B  ceiling 700`, the growth since BASE, and `debt, unchanged` for a file already over its budget at BASE and not grown (`development-setup.md`, command table).

**The same target carries a fifth row: the import contracts** (`scripts/import_contracts.py`, `uv run lint-imports` as CI spells it). Until 16 Dec no lane gate ran import-linter at all: the tree's contracts were red (`app.curated.flow.pages.page_air -> app.curated.styles`) and `make verify-changed BASE=<sha>` was green on a diff that broke one. The row is **selected** — `pyproject.toml` itself, or a changed `.py` in a package that holds a module a contract names in `pyproject.toml` `[tool.importlinter]` (`backend/app/**` here, so a transitive chain through a non-contracted module such as `app/config.py` still selects it). The 0-python branch of `verify-static-changed` and `quick`'s static stage (`make verify-contracts`) call the row too, so a `pyproject.toml`-only contract edit is checked; a docs-only or scripts-only diff prints `import-contracts: skipped, not passed`. It is **attributed**, like the size gate: the contracts run here and in a worktree of `BASE`, and only a break the base does not already have is red, so the floor's pre-existing breaks (`The curated engine imports no app layer`, `The curated editor imports facts and contracts only`, `The curated flow pours with the typesetter only`) read as pre-existing and do not blind the row. A signature is `<contract>|<forbidden module from the full chain>`: ANSI escapes are stripped (Rich keeps bolding headings under `NO_COLOR=1` on a tty), the `(N ignored imports)` suffix floor contracts' `ignore_imports` print is not part of the contract name, and only the final module of the chain is kept so lint-imports' varying representative chain (`flow.book` vs `flow.fill_ladder`) cannot flip the gate; a new chain to an already-broken forbidden target under the same contract keeps the same signature. What it cannot see: a contract broken by a *runtime* import path (`importlib`, a string in a fixture) that import-linter's static graph never reads, and a change outside the top-level package a contract names — a rename that leaves a contract naming nothing widens the selection to "runs" instead of skipping, and `backend/tests/test_architecture.py` keeps the contract block itself non-empty. Cost measured 18 Dec at `08386e4eb`: 0.32 s on a clean tree that skips, 1.14 s selected and green here (`BASE=08386e4eb`), 7.03 s when it measures the base worktree (with a broken probe); at the tip raw `NO_COLOR=1 uv run lint-imports --no-logo` exits 0 with `15 kept, 0 broken`. The size gate has no path filter, so it stays repo-wide — `make check-sizes-changed` is the scoped form, and `make check-sizes-delta BASE=<ref>` the table beside it: one row per changed file with `now N  budget B  ceiling 700`, the growth since BASE, and `debt, unchanged` for a file already over its budget at BASE and not grown (`development-setup.md`, command table).

When the red is already saved as a log, read it instead of rerunning it:

```sh
make explain                                  # the counts, the four exit codes, and these doors
make explain ARGS=--map                       # every gate: the decision, proof, cost, when
make explain ARGS="--from-log <saved.log>"     # every rule and code it contains, with counts
make explain ARGS=--list                      # id<TAB>kind or id<TAB>rule
```

`make explain ARGS=--map` ends with the catalogue's census: how many gates name the decision they
change, the two that declare `no call of their own` (with what keeping them costs — a delete list
for the owner, not a deletion), and how many `make` targets have no entry at all
(`100 make targets · 34 with an entry · … · 0 unclassified` — a target nobody can ask the question
of). Two numbers there look alike and are not: the census's **named** line ("N of N name the
decision they change") is the catalogue audit, and only `--map` prints it; `0 unclassified` is the
**target drift**, the number the default brief keeps (`44 gates · 100 make targets · … · 0
unclassified`). It exits **3** in either mode when a gate's decision is missing or only restates the
tool, so the field cannot rot; `ARGS=<id>` prints that gate's decision above what a green run
proves.

The reader strips ANSI and OSC-8 colour first — the escapes that once made a red ruff tree read as clean (`9e4ea688`) — and a log with no signature it knows says so and exits 1 instead of staying silent. Each rule it does know prints every distinct code or file it matched with its count (`--all` prints past the first 8), worst rule first, then that gate's failure, false causes, smallest honest fix and the command that reproduces it locally.

## 5. Env-gated tests

```sh
make test-env-stripped     # env -i: only PATH+HOME survive (no DATABASE_URL/SECRETS_KEY/TDT_*)
$OBS report hermeticity    # per-run plain vs ambient (%absent%/%corpus%/%model%) skips + env flags
$OBS report skip-census    # skips/xfails by reason, stage, host
$OBS report env-attributed # fail rate per corpus_present / model_files_present / pillow_version bucket
$OBS sql "SELECT corpus_present, model_files_present, pillow_version, count(*) AS runs FROM env_snapshots GROUP BY corpus_present, model_files_present, pillow_version"
```

`test-env-stripped` proves the env-sensitive subset (matte/picture files) with **no inherited environment**: model-gated tests must skip cleanly (exit 0, `-rs` shows reasons), never error. Its corpus-absent segment points `TDT_CORPUS_DIR`/`TDT_REFETCHED_CORPUS`/`TDT_MEASURED_CORPUS` (exempt from conftest's scrub, §8) at **nonexistent** paths — an existing empty dir makes `is_dir()` true and the tests would run. A test failing only in the absent bucket of `env-attributed` is env behaviour, not a regression.

## 6. Drills

```sh
make drills                                       # D4 needs reachable Postgres (actual timings land in summary.json)
uv run python scripts/run_drills.py --only D1,D4  # [--no-memguard] [--keep]; logs+summary: /tmp/drills/logs/summary.json
```

Environment/process-level faults only, each asserting the *stated* fallback (not just "doesn't crash"), fully restored; exit 0 = no FAIL (`PASS_WITH_FINDING` = pass with documented defect).

| Drill | Fault → stated fallback |
|---|---|
| D1 | corpus parameters absent → clean SKIPs with corpus reasons, exit 0 |
| D2 | `MATTE_MODEL_DIR` empty → `model_absent`, not `over_budget` |
| D3 | `EDITION_PAGES_MAX=2` → resolver probe live; in-pytest trio passes by fixture pin (finding: env parameter inert under conftest strip) |
| D4 | scratch DB at head's parent → `TestDatabaseDriftError` fast, remedy names `upgrade head` |
| D5 | hung child → watchdog `SIGUSR1` stack self-dump, no macOS crash report |

## 7. Schema-drift DB failures

Symptom: DB tests stop at fixture setup with `TestDatabaseDriftError` (`backend/tests/db_server.py` head-revision guard: one `SELECT` per DB per process; refuses any DB not at this checkout's Alembic head, so drift failures can't point at the wrong thing). The message names DB (never password), actual revision, expected head, and the remedy for that case:

- **Behind / empty / never migrated** — from repo root (or point `TEST_DATABASE_URL` at a fresh DB, same command):

  ```sh
  DATABASE_URL="$TEST_DATABASE_URL" DATABASE_DIRECT_URL="$TEST_DATABASE_URL" uv run alembic upgrade head
  ```

- **Ahead of this checkout** (revision unknown here): `upgrade head` cannot fix it — check out the code that migrated it, or recreate the disposable DB and migrate fresh with the same command.
- **Multiple heads in this checkout:** merge them into one head first; no env remedy.
- **Unreachable:** message says so + expected head (check Postgres up, `TEST_DATABASE_URL` right). Successes cache per-process; failures re-prove next attempt, so mid-session fixes work.

Drill D4 (§6) proves this end-to-end. Never "fix" drift by repointing tests, skipping the guard, or editing `alembic_version`.

## 8. Parameter rules

- **Pin the parameter; never size to today's default.** The `page_ceiling` fixture (`backend/tests/conftest.py`) patches the `edition_pages_max` resolver in each consumer namespace (`sheet`, `page_check`, `layouts`, `editions_api`) — deliberately not env (`load_settings()` needs `DATABASE_URL`/`SECRETS_KEY`, which unit tests lack). Tests state `page_ceiling(2)` + small inputs instead of building against the default (it moved 24→100 and silently broke sized oracles). A **new consumer** of `page_bounds.edition_pages_max` must join the fixture's list or the pin silently misses it.
- **Guard:** `harness/tests/test_parameter_guards.py` fails any new test file naming `EDITION_PAGES_MAX` unless it pins via the fixture (without naming the symbol) or has an allowlist reason a reviewer can argue with; the allowlist must stay exact/live.
- **Deliberate exception:** corpus parameters (`TDT_CORPUS_DIR` etc.) survive conftest's autouse scrub (strips ambient `TDT_*`/`DATABASE_*`, chdirs to tmp so no `.env` leaks) — absence is explicit test config (§5/D1). Conversely `EDITION_PAGES_MAX` env is inert under that strip (D3 finding): pin the fixture, not the env.
- Lake-side view: `$OBS report parameter-flips` — tests failing only under non-modal recorded parameters, differing keys named.

## 9. Federation

```sh
$OBS ingest                                     # backfill pending run dirs + sync spans + prune (normally a no-op: runs auto-ingest)
$OBS ingest --from ../other/.cache/tdt-visibility/visibility.duckdb
$OBS ingest --from ../other/.cache/tdt-visibility     # dir with visibility.duckdb, else <dir>/runs/*/events.jsonl copied+ingested (--from=VALUE ok)
```

Output: `merged=<path> runs=+N results=+M conflicts=C` — conflicts are PK collisions (`runs`, `test_results`) with differing payload; reported, never silently overwritten. Travels: `runs`, `test_results`, `signatures`, `env_snapshots`, `git_snapshots`, `spans`, `test_coverage`, `coverage_runs`. Excluded by design: `friction_filed`, `selection_runs`, `red_attributions` (operator-local: whether a red is ours is this clone's triage, and another machine's answer says nothing about this one). Missing path → exit 2, `observer error: ingest --from path not found: …`.

**Ingest health is printed and warned, not inferred.** A local `$OBS ingest` prints `ingest-health: lag_s=… pending_receipts=… pending_runs=… unparsed_lines=…` (plus `last_error=…` when the last auto-ingest failed) and writes `observer warning: lake ingest lag: …; run observe ingest (or make visibility-ingest)` to stderr when receipts/runs are pending, lag reaches 600 s, unparsed receipt lines exist, or the last ingest failed. `scripts/review_verdict.py --brief` prints the same `ingest-health:` line and `INGEST LAG:` when warning; `run_cache`/`verify-changed` refuse a cache hit on pending runs (`cache miss: lake ingest lag: N pending run(s) un-ingested; run observe ingest`) and print pending-receipt/lag/unparsed warnings beside a hit or miss. A pruned run directory recorded in the ingest index (`_pruned`) is neither pending nor re-ingested; lag is measured from lake `runs`, parsed receipts, run dirs and that index (its `_auto_ingest_ok`/`_auto_ingest_at`/`_auto_ingest_error` attempt record).

## 10. Coverage nightly + shadow status

- Collected **only** in `nightly.yml` under `TDT_COVERAGE_NIGHTLY=1` (`$OBS run nightly-coverage -- uv run pytest backend/tests -q -m "not slow" -n auto --dist loadfile -p no:randomly`); the pytest plugin is inert otherwise so PR runs pay nothing. Completeness is data: a `coverage_runs` row exists only when worker files were found; `ok=False` = collector broke fail-soft (degrades evidence, never the verdict):

  ```sh
  $OBS sql "SELECT run_id, ok, runner, collected_at FROM coverage_runs ORDER BY collected_at DESC LIMIT 5"
  ```

  **The parameter is renamed on the way to the child** (`TDTOBS_COVERAGE_NIGHTLY`, 15 Dec). The
  child is the app too: `backend/app/config.py` refuses any unknown `TDT_`-prefixed name, so
  every module that builds `Settings` at import died with `unknown environment variable(s):
  TDT_COVERAGE_NIGHTLY` — 18 collection errors, 0 tests executed, `not_run: 6569`, and a lake
  that never filled. Type `TDT_COVERAGE_NIGHTLY=1` as before (`coverage_collect.coverage_requested`
  reads either spelling); the backend contract is unchanged, and a `TDT_`-prefixed parameter cannot
  reach an app-building child again without failing loudly (below).

- **A collection error is `NOT MEASURED`, not a red and not a zero.** A file pytest could not
  import made the run measure nothing; the page used to read `failed: 18`, `passed: 0`,
  `not_run: 6569` with no sentence, which is indistinguishable from an empty selection. Now
  `pytest_collectreport` emits `collection.error`, the summary publishes `collection_errors:
  {count, first}`, and the runner prints
  `NOT MEASURED: k collection error(s), first: <file>: <reason>` with **exit 2**. Check it before
  trusting a `covered k/n` number:

  ```sh
  $OBS show current --json | jq .collection_errors,.issues
  ```

- Pytest rows = per-test nodeids; vitest nightly = file-level. The selector consumes only the latest ok **pytest** run (mixing would select file paths as nodeids) — verify via §4 `stats`. Nightly serializes per-ref lake accumulation (concurrency, no cancel) and merges the previous artifact — retention/GC mechanics live in `nightly.yml`.
- **Churn** rides the same ingest: `$OBS ingest` (and the post-run auto-ingest, throttled to once a day) rebuilds `file_churn` from one `git log` over the `CHURN_SINCE` window — delete-then-insert, because it is a materialised view of the window and not history, and only for paths that still exist so a deleted file cannot top `risk-heatmap`. No git is a skip, never an error.

## 10b. The frontend half: observed vitest runs

The same lane exists for Vitest, from `frontend/` (the adapter needs a
`vitest` token in the command, so `npm run test:unit -- --run` is spelled
`npx vitest --run` — the same binary that script resolves):

```sh
cd frontend
uv run python ../harness/bin/observe run fe-smoke --runner vitest --vitest-mode execute -- npx vitest --run src/lib/paper/types.test.ts
```

The adapter stacks the json, junit and our observer reporters onto that
command and collects discovery first by re-running it as `vitest list`;
nothing is parsed from a run that is already red. `--vitest-mode discovery`
lists without executing. Rows land in `test_results` keyed by `unit_key`
with a durable `name_fingerprint`, durations in `total_ms`, and the
reporter's skip notes/attempts beside them, so `digest`, `report flakes` and
`affected` read the frontend the same way they read the backend. Verdict
semantics are the backend's: red iff tests fail, and rc=2 when tests passed
but observation is untrustworthy.

Discovery has three properties of `vitest list` (5.1.2), not of the lake:
- A config with `test.projects` prefixes every line `[<project>] ` (the
  frontend declares one, `server`); the adapter turns that into the row's
  `projectName`, which is part of the unit key.
- Title text is the title **as written, JSON-escaped**, not as run: a quoted
  title arrives as `\"Log In\"` (decoded back to the run's name) and a
  template literal arrives as `${name}` once for the whole loop.
- A parameterized or template literal title is listed **once as its
  template** while the run renders one row per case. `reconcile` lets the
  template claim exactly the rows whose file and title it fits — never a row
  another discovery line already names (a trailing `%s` fits any suffix) — so
  a green parameterized suite stays green. Two caveats, both properties of
  the list output: **how many rows a template should expand to is not
  knowable** (a case vitest itself drops stays invisible), and identical
  rendered titles (two params with one name, `%j` of NaN/Infinity/null all
  print `null`) are told apart by occurrence index in `unit_key` while
  `name_fingerprint` stays the title, so they cluster as one signature.
  `vitest list --json` would close the first caveat but is broken on this
  config (5.1.2: "No test suite found in file").

Nightly coverage only (PRs pay nothing, same opt-in as the pytest lane). The
caller stays plain — the run dir does not exist until the observer makes it,
so the adapter injects `--coverage`, `--coverage.reporter=json` and
`--coverage.reportsDirectory=<run>/native/coverage` from the env:

```sh
cd frontend
TDT_COVERAGE_NIGHTLY=1 uv run python ../harness/bin/observe run nightly-fe-coverage \
  --runner vitest --vitest-mode execute -- npx vitest --run
```

The istanbul report lands in the run dir as `native/coverage/coverage-final.json`;
`test_coverage` stores file-level rows for `frontend/src/**` (test files and
other trees are filtered) with `source_file` resolved against the **repo
root**, so a run started in `frontend/` lands the same keys as one started at
the top. The selector still consumes only pytest coverage runs (§10).

## 10c. Refusal codes: every reason a reader can be shown, and the test that asserts it

Line coverage says a function ran; it cannot say a **refusal** was exercised, because a refusal is
the branch a happy-path test never takes. The repo already makes them enumerable (`AGENTS.md`: a
reason is `{kind, code, params}`, never prose), so this census counts them per code — the same
shape as `harness/tests/test_parameter_guards.py` (`EDITION_PAGES_MAX`) and
`backend/tests/test_test_architecture.py`.

```sh
uv run python backend/tests/test_reason_coverage.py   # the table by area; exit 0 clean, 1 a new uncovered code, 2 measured nothing
uv run pytest backend/tests/test_reason_coverage.py   # the same measure as the ratchet
```

- **Universe**: every code stated under `backend/app` — the value of `code` in a `{kind, code,
  params}` dict, in a `code=` keyword (a `Reason`, a `Cut`, a `BreakReason`, a `Violation`, an
  `InvalidConfigError` detail), the first argument of a `reason(...)` factory, or the why of a
  `return None, "<why>"` (both branches, when conditional) — plus every member of a declared
  `Literal` vocabulary (`CutoutAbsent`, `PictureRefusal`, `UnmeasuredReason`, `Why`, `ArtMoveCode`).
  Each uncovered code is marked `declared` or `bare`: 90 of today's 98 are bare strings, which is
  the finding, not the excuse.
- **Covered** = a test asserts it: the literal sits inside an `assert`/comparison, in a
  `pytest.raises(match=...)`, or in data bound to a name an assert compares. A comment or a
  docstring is not a witness — the three matte refusals the mutation probe found had shipped with
  none, and `test_curated_furniture.py` still documents `fit.cover_row` in prose without asserting
  it.
- **Red** means a code nothing asserts and the allowlist does not name. Fix it by writing the test
  (assert the code **and** the params that make it true), or by adding one allowlist line with the
  reason it has none yet. `test_the_allowlist_is_live` fails when an allowlisted code gains a test,
  so the list can only shrink.
- **A code the product cannot reach** is a finding, not a pass: `native.absent` is allowlisted as
  UNREACHABLE, and a canary in the same file reds if that branch becomes reachable.
- **Its blind spot, named**: a test that asserts a code's *absence* also counts as coverage, because
  the measure reads literals and not intent. `backend/tests/test_refusals_stated_to_the_reader.py`
  is where the sentences themselves are pinned; the census only proves somebody read them.

Measured on 13 Dec 2026: **339 codes in 129 modules, 241 asserted, 98 uncovered** (8 declared, 90
bare), each of the 98 named in the allowlist with the test that would remove it. One use costs ~5 s:
a static scan of `backend/app` and `backend/tests`, no database, no browser.
## 11. Where data lives + retention

| Thing | Path |
|---|---|
| Run dirs | `$VISIBILITY_HOME/<run-id>/` — `events.jsonl`, `manifest.json`, `summary.json/.md`, `native/`, `logs/` |
| Default home | `.cache/tdt-visibility/runs/` (repo root; `make test-visible` sets it explicitly) |
| Lake (+ index) | sibling of runs root: `visibility.duckdb` (+ `visibility.duckdb.ingest-index.json`) |
| Product request spans | the API's `telemetry_dir` (default `<repo>/harness-local/performance`; `*.duckdb` per process) → `product_spans` on `$OBS ingest`; pruned by the same age rule as job spans |
| Pointers | `<runs>/CURRENT`, `<runs>/last/<stage>.json` |

### Which table answers which question

One row per table: what it holds and which report reads it. `memory.jsonl` is a *file*, not a
table — it sits beside the lake and the lake never ingests it.

| table | one row is | read by |
|---|---|---|
| `runs` | one observed run or guarded receipt: stage, exit, pass/fail counts, host, killer/cap/peak, `killed_s`, `killed_count` | `$OBS report` (incl. `run-health`), `scripts/verify_tally.py` |
| `test_results` | one test in one run: `nodeid`, `file`, `line`, `outcome`, `total_ms`/`total_us`, `attempt`, `signature` | failure triage (§1), flake (§2), **`scripts/test_value.py` cost** — median `total_ms` per nodeid, flake from outcome counts |
| `test_coverage` | one test's executed line ranges for one source file (`TDT_COVERAGE_NIGHTLY=1`) | `scripts/mutation_probe.py` selection (which test file ran the mutated line), `reach` |
| `coverage_runs` | one coverage collection, and whether it was ok | freshness of the above |
| `git_snapshots` | the sha/branch/dirty flag a run ran at | `verify-static-delta`, provenance |
| `run_blobs` | one path a run's worktree had edited: the blob id it actually measured (`NULL` = deleted), at most `MAX_WORKTREE_BLOBS` = 5 000 pairs per run | `make verdict`'s content join (ADR-0192); `verified.jsonl`'s closure (`INCREMENTAL.md`); the flake detector's "same inputs" key (`FLAKES.md`) |
| `selection_runs` | one selection decision: shadow selector nodeids + reasons + escapes, or a `verify-changed` file-level selection joined to its observed test-bearing run (or a `sel-…` id when none started; `mode` = `verify-changed:*`) | `reach`, selector backtests, `make verify-changed`, `report selection-cost` |
| `file_churn` | commits per path in the window | "hot" is a number: `test_value` picks modules to mutate from it |
| `signatures` | one normalized failure text and how often it was seen | triage dedupe (§1) |
| `spans` / `product_spans` | one job stage / one HTTP request with duration | §3, §3b |
| `memory.jsonl` (file) | one test **file** under `scripts/mem_profile.py`: `seconds`, `peak_mb`, `cpu_s` | `test_value` peak MB per test; `scripts/mem_profile.py` writes it under `scripts/memguard.sh` (the `make mem-map` wrapper was retired 14 Dec) |

`VISIBILITY_HOME` *is* the runs root; the lake is always its sibling (every home gets its own lake — a mistyped value ⇒ empty sibling lake ⇒ "no lake data yet"). It is deliberately **not** `TDT_`-prefixed: `backend/app/config.py` fails the app on any unknown `TDT_*` name (`unknown environment variable(s)`), so a `TDT_`-named home killed every child that exported it and then imported the app. Observer-owned env (`TDT_OBSERVER`, `TDT_RUN_DIR`, `TDT_RUN_ID`, `TDT_BINDING_ID`, `TDT_STAGE`, `TDT_ATTEMPT`) is stripped from the child; other `TDT_*` pass through, and `VISIBILITY_HOME` is not policed at all because it is outside that namespace. Retention: run dirs and the lake both prune on auto-ingest (bounds in `common.py`/`lake.py` prune defaults — this page doesn't copy the numbers; newest run always kept, signatures refreshed). Schema is only ever ensured on writable connects (ingest), never on read: a stale local lake is reset (`rm .cache/tdt-visibility/visibility.duckdb*`) then re-ingested, while CI lakes upgrade via `ensure_schema` on ingest. No daemon/server exists to start.

## 12. Catalogue + write routes

`$OBS report --list` prints this live. Params (any report): `--limit N` (≤200 shown), `--runs-window N` (default 20), `--threshold-ms N` (near-timeout); unused params accepted+ignored.

Prune review (quarterly): a `cold` verdict on `$OBS report surface-usage` after the report's 90-day window is the trigger — `expected=yes` with no timestamp is a surface in code nobody invoked, `expected=no` a recorded name the code no longer has.

The catalogue is deliberately not copied here — `$OBS report --list` is the single owner for names/descriptions (adding a report touches code + its exact-set test only):

```sh
$OBS report --list
```

Agent-loop routes (same binary, no `report` prefix): read-only `digest`, `brief [files…]`, `quarantine`, `run-health`. Write routes: `$OBS friction [--dry-run] [--min-seen N]` (one harness entry per signature seen ≥N runs, default 3; agents file only — never read the inbox back) and `$OBS pr-comment [--dry-run|--post] [--pr N]` (upserts the marked PR comment; verify.yml uses `--post`; dry-run prints the exact body).

## Known gaps (verified live, not guessed)

- No `--help` per subcommand; USAGE now names every group, flag detail lives here. Unknown report / non-integer `--limit` ⇒ same USAGE, exit 2, offender unnamed — check spellings with `report --list`.
- Empty lake ≠ zero: pre-first-ingest `sql` says `no lake data yet`; after `$OBS ingest` on an empty home, same queries return real 0-row tables.
- Escape scoring (§4/§10) has no CLI *subcommand*: `observe affected` prints the line (§4) and nightly records the same numbers; inspect `selection_runs.escaped_*` afterwards. It scores only the shadow selector's nodeid-level rows (`mode` `coverage`/`fallback`/`all`); `verify-changed` rows are file-level and stay unscored.
- Constants, not parameters: budget thresholds, the assumed timeout cap, coverage staleness age, retention bounds, `--strict-metric` metric names — values live in code/SQL (`reports_sql/budget.py`, `selector.py`, `lake.py`); this page names them without copying numbers. Changing any is a reviewed code change.
- No per-run sequence in schema ⇒ polluter hints and `mttr` are correlations/proxies: reproduce before acting.
- CI does not `observe ingest` API traffic, so `product_spans` is empty in CI
  lakes by construction: the product reports are a local/operator tool until
  something schedules product traffic (a compose smoke run would do). A long
  `TDT_TELEMETRY_DIR` also fails silently — the recorder binds a Unix socket
  there and macOS caps that path near 100 characters.

## Owners

Gates/strategy: [testing-and-deployment.md](testing-and-deployment.md) §1. Code: `harness/bin/tdt_test_visibility/` (start at `lake.py` SCHEMA for `sql` column discovery); tests: `harness/tests/test_observer.py`, `test_cli_split.py` (laziness + CLI-shape contracts), `test_visibility_*.py`. Guards: [test_parameter_guards.py](../harness/tests/test_parameter_guards.py), [conftest.py](../backend/tests/conftest.py) (`page_ceiling`), [db_server.py](../backend/tests/db_server.py) (drift), [run_drills.py](../scripts/run_drills.py). Wiring: `.github/workflows/nightly.yml`, `.github/workflows/verify.yml`.
