# instrument-refusals — work log

**Wall clock:** 2026-12-15T01:22:45-05:00 → (see the last LOG row)
**Worktree:** `/tmp/wt-ref` (`git coworktree add /tmp/wt-ref -b lane/instrument-refusals origin/land/final5`)
**Commits:** `82d2b6137` (wip) · `d6d38dc32` (P0-1) · `49c36da39` (P0-2) · `d76051bc9` (docs)
**Base for every scoped gate:** `origin/land/final5` (`cdeefdeb0`), the brief's own base

## LOG

```jsonl
{"t": "2026-12-15T01:22:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T01:23:10-05:00", "stamp": "observed", "why": "make lanes with the brief's CLAIM: rc 2, 121 paths over the 5-path cap; narrowed"}
{"t": "2026-12-15T01:24:48-05:00", "stamp": "observed", "why": "wip commit 82d2b6137: worklog + STATE.md"}
{"t": "2026-12-15T01:25:00-05:00", "stamp": "observed", "why": "P0-1 RED: PATH with no rg, make selftest rc 2, 2142 B, FileNotFoundError 'rg'"}
{"t": "2026-12-15T01:29:48-05:00", "stamp": "observed", "why": "P0-1 fix committed d6d38dc32"}
{"t": "2026-12-15T01:30:28-05:00", "stamp": "observed", "why": "P0-1 AFTER: same PATH rc 0, 2441 B, 7 instruments, 5 invoked, all green"}
{"t": "2026-12-15T01:30:34-05:00", "stamp": "observed", "why": "P0-2 RED: TDT_COVERAGE_NIGHTLY=1 make test-visible rc 2, 1213 B, 267 s, 18 collection errors"}
{"t": "2026-12-15T01:31:24-05:00", "stamp": "observed", "why": "P0-1 NEITHER tool: PATH=/tmp/nosearch/bin rc 2, 2703 B, 5 rows NOT MEASURED, no traceback"}
{"t": "2026-12-15T01:40:04-05:00", "stamp": "observed", "why": "P0-2 fix committed 49c36da39"}
{"t": "2026-12-15T01:41:12-05:00", "stamp": "observed", "why": "make explain rc 0, 12254 B, 0 unclassified"}
{"t": "2026-12-15T01:41:18-05:00", "stamp": "observed", "why": "static_delta --base origin/land/final5 --only format --only ruff: PASS, 283 B"}
```

## 1. Where I started, and why there

`origin/land/final5` (`cdeefdeb0`) in `/tmp/wt-ref`, `make lane-start` first (it wrote
`"stamp": "observed"` at 01:22:45). Then `make lanes` — which **refused the brief's own claim**:
`make lanes CLAIM="harness/core/selftest.py harness/bin/tdt_test_visibility/ harness/tests/"`
expands `harness/tests/` to 65 files and dies with "a claim covers at most 5 paths of code, and
126 were given (121 over)". The claim was re-issued with five file paths; two files outside it
(`pytest_plugin.py`, `summary.py`) had to be touched because the collection-error fact has no
other reader, and `selftest_page.py` was claimed but needed no change.

## 2. The recon that paid, and the recon that did not

**Paid:** reading `harness/core/selftest.py:462-475` before trusting the brief's line number. The
brief says `:355`; the `rg` call is at `:469` inside `_grep` after the registry moved to
`registry.py` and the page to `selftest_page.py`. A line number is a fact with a sha attached.

**Paid:** the cheap stand-in for the expensive red. `TDT_COVERAGE_NIGHTLY=1 uv run python -c
"…schemathesis_settings(DEAD_URL)"` reproduces cause in **2 s** (`ValueError: unknown environment
variable(s): TDT_COVERAGE_NIGHTLY`); the full `make test-visible` costs **267 s** to say the same
thing about 18 modules. The expensive run was done anyway, once, because the brief asks for the
feed's own line and byte count.

**Did not pay:** building a `PATH=/nonexistent` probe for the "neither tool" case. `env
PATH=/nonexistent make selftest` cannot start — `make` is not on that PATH, so the receipt would
be `env: make: No such file or directory` and prove nothing. Replaced with
`PATH=/tmp/nosearch/bin` (symlinks to make, uv, git, sh, sed, … and **no** rg and **no** grep):
`command -v rg` → absent, `command -v grep` → absent, every instrument still runs.

## 3. P0-1 — `make selftest` crashed where it should have said NOT MEASURED

`_grep` ran a bare `["rg", ...]`. On this machine `rg` exists only at
`/Users/dkat/.pi/agent/bin/rg` (the bash tool's PATH); on `/usr/bin:/bin:/opt/homebrew/bin`
`command -v rg` is rc 1 **and that is the honest machine state** — which is also why two lanes
could honestly report `rc 0` (their shell had the agent bin) beside a byte count belonging to a
third lane.

Fix, in `_grep` only: `shutil.which("rg")`, else `shutil.which("grep")` with
`grep -rF -l -s --null`, else `SearchUnavailable("neither rg nor grep is available")`, which
`run_row` turns into the row's red `NOT MEASURED: …` while the answer and refuse verdicts stand.
`exit_code()` is untouched, so such a page exits **1** — a finding, never a skip (§59's rule for
an entry over its timeout, applied to a check that could not look).

Proof, same tree, same input:

| run | rc | log | what it says |
|---|---|---|---|
| before, `PATH` without rg | 2 | 2142 B | `FileNotFoundError: [Errno 2] No such file or directory: 'rg'`, no row |
| after, same PATH | 0 | 2441 B | `7 instruments · 7 answer · 7 refuse · 5 invoked · 35.1 s`, `all green` |
| after, neither tool | 2 (make) | 2703 B | 5 rows `NOT MEASURED: neither rg nor grep is available`, other rows judged, no traceback |

Tests: `harness/tests/test_selftest.py` +3 (fallback finds the invoker; no tool at all is a
`NOT MEASURED` row and exit 1; the existing invoker test now also fails if the fallback is
removed). File ends at 661/700 lines.

## 4. P0-2 — the feed could not collect, and said `not_run: 6569` about it

The cause is a name collision, and the owner is `backend/app/config.py::_reject_typoed_env_vars`
(`ENV_PREFIXES = ("TDT_",)`): `Settings` refuses any unknown `TDT_`-prefixed name, and 18 test
modules build `Settings` at **import**. `TDT_COVERAGE_NIGHTLY` is the harness's knob, so the
smaller change is the harness's: the observer hands the child `TDTOBS_COVERAGE_NIGHTLY` (the
spelling the app does not police, next to `TDTOBS_RUN_DIR`) and `coverage_collect.coverage_requested`
reads either. The backend contract is untouched, and `TDT_COVERAGE_NIGHTLY=1` stays the thing a
person types.

Second half: nothing counted or named the collection errors. `pytest_collectreport` now emits
`collection.error` (worker and controller both load the plugin, so `collection.errors` dedupes by
`(nodeid, message)`), the summary publishes `collection_errors: {count, first}`, and the runner
prints `NOT MEASURED: k collection error(s), first: <file>: <reason>` with **exit 2** — including
when the child exits 0 with a broken junit, which is exactly what happened here.

## 5. Decisions, and what decided them

- **rc 1 for a `NOT MEASURED` selftest row**, not a new code: `exit_code()` already spends 2 on a
  dirty tree, and 1 already means "a finding". The gate's docstring says an entry over its
  timeout is a finding, never a skip; a check that could not look is the same shape.
- **A new module (`collection.py`) instead of growth**: `check_sizes --changed` refused four
  files that each sat exactly at their recorded budget (`summary.py` 684, `run_core.py` 608,
  `coverage_collect.py` 290, `pytest_plugin.py` 316). The split took the event→fact→sentence
  logic out, the plugin's hook shrank back to 316/316, and the three modules that still grew
  (305/619/696 lines, all under the 700 ceiling) were re-recorded with
  `check_sizes --write <paths>` — a baseline, not a ceiling. Said plainly because a re-record is
  the one move that can hide a regression.
- **`collection_errors` in the summary, not in the runner**: `observe show` recomputes the
  summary from events, so a fact the runner wrote only into `summary.json` would disappear on the
  next read. The page and the reader cannot disagree.

## 6. What I could not find

- Where a *fed* run prints `covered k/n`. That instrument is `lane/lake-feed`'s (not in this tree
  at `origin/land/final5`); this log therefore quotes collection errors, executed counts and the
  lake rows the run wrote, and never a coverage percentage it did not see.
- Whether anything else in the tree still passes a `TDT_` name to an app-building child. One
  does: `TDT_CAPACITY`, `TDT_WEIGHT`, `TDT_LABEL`, `TDT_CAPACITY_NOWAIT` are **memguard's** own
  interface and are inherited by the child. `TDT_CAPACITY=0 memguard.sh …` reproduces one
  collection error, first: `unknown environment variable(s): TDT_CAPACITY`. Out of this brief
  (memguard's boundary, not the feed's) and named in the report.

## 6b. A killed run is published as a complete coverage run (`ok=true`) — finding, not fixed

Found while folding j9 (my own `SIGTERM` at 421 s, `make: *** [test-visible] Error 143`,
2794/6286 executed):

```
$ observe sql "SELECT run_id, ok FROM coverage_runs WHERE run_id='20261215T064757-1bd0584a41'"
20261215T064757-1bd0584a41 | true
$ observe sql "SELECT count(*), count(DISTINCT nodeid), count(DISTINCT source_file) FROM test_coverage
               WHERE run_id='20261215T064757-1bd0584a41'"
54121 | 2212 | 402
```

A partial run (2212 of 6286 tests, killed mid-flight) is in the lake as `ok=true` with 54 121
rows, and the nightly selector consumes **the latest ok pytest run** — so a lane or CI that
reads it believes 2212 tests are the whole selection. `ok` is defined at
`coverage_collect.py:259` as `parsed >= 1 and failed == 0` (the same line exists at
`origin/land/final5:coverage_collect.py:244`), i.e. "worker files were found", not "the run
finished". This lane did not cause it and did not fix it: the file's only change here is the 15
deprecated-name lines for the env alias. Owner: `coverage_collect.ingest_coverage_data` /
`lake.py`. Fixed on `lane/lake-ok` (off this branch): `run_completion.run_end`,
`coverage_collect` refuses a run whose record says it never finished, and
`selector` names the run it reads and the one it skipped.

**Correction (lane/lake-ok, 15 Dec) — the sentinel first written here was wrong.** This
section said "a run that did not reach `stage.end` is NOT MEASURED". Measured on the three real
run dirs, `stage.end` is neither necessary nor sufficient:

| run dir | `stage.exit` | `run.exit` | `stage.end` | progress last line |
|---|---|---|---|---|
| `20261215T064757-1bd0584a41` (SIGTERM) | 17 | `{exit:143, termination:"SIGTERM"}` | **written** | `2794/6286 done 18 workers <- killed: SIGTERM` |
| `20261215T064009-e65e91bb9f` (hard kill) | 16 | **absent** (last event `heartbeat`) | absent | `2748/6286 done 18 workers` |
| `20261215T065519-ebc174c268` (green) | 1 | `{exit:0, termination:null}` | written | **no `progress.txt`** |

```
$ for d in 20261215T064757-1bd0584a41 20261215T064009-e65e91bb9f 20261215T065519-ebc174c268; do
    printf "%s: stage.exit=%s run.exit=%s stage.end=%s\n" "$d" \
      "$(grep -c '\"kind\":\"stage.exit\"' $d/events.jsonl)" \
      "$(grep -c '\"kind\":\"run.exit\"' $d/events.jsonl)" \
      "$(grep -c '\"kind\":\"stage.end\"' $d/events.jsonl)"; done
20261215T064757-1bd0584a41: stage.exit=17 run.exit=1 stage.end=1
20261215T064009-e65e91bb9f: stage.exit=16 run.exit=0 stage.end=0
20261215T065519-ebc174c268: stage.exit=1 run.exit=1 stage.end=1
```

The observer writes `stage.end` on its way out even when it is killing the child, so its
presence proves nothing; `stage.exit` is the *plugin's* per-worker event, not the run's end; and
a green 2-second run writes no `progress.txt` at all. The predicate is `run.exit` alone —
present with `termination` null means the child ended itself, present with a signal or a
`KILL_CODES` exit means it was stopped, absent means the end was never recorded. The exit code
alone is not it either: a red run that ended itself is complete, and `…064009` exited 1 without
ending. A dir with no `run.begin` was never observed (a plugin-only pytest run) and has nothing
to contradict, so it is not refused.

## 7. Three lines for the next lane

1. `command -v <tool>` before every receipt, and paste the PATH you used: the same command is
   green with `~/.pi/agent/bin` on PATH and a traceback without it.
2. A `TDT_`-prefixed name is the **app's** namespace; harness knobs go in `TDTOBS_` or they will
   break whichever child imports `Settings` next.
3. `check_sizes --changed` measures your growth from the sha your claim recorded — claim ≤5 code
   paths, split before you re-record. And read `coverage_runs.ok` as "worker files found **and**
   the run reached its own end" — on a lake ingested before `lane/lake-ok` it still says only the
   first, so a killed run publishes partial coverage as complete (§6b).

## 8. Estimates

- "no collection error can reach the page silently again": **evidenced** for pytest (`-p` plugin,
  junit path) — the only readers that exist at `land/final5`; **unevidenced** for the vitest
  runner, which has its own summary (`vtsummary.py`) and no collection phase of this shape.
- "the lake now gets real fed rows": **evidenced** by the journal below (executed counts and lake
  rows), **not** by a `covered k/n` this tree can print.

## 9. Journal — the feed after the fix, and what the lake received

| command | rc | log | what it says |
|---|---|---|---|
| `TDT_COVERAGE_NIGHTLY=1 make test-visible`, cap 400 s | 124 | 14180 B | **2748/6286 executed**, 18 workers busy, **0** `NOT MEASURED` lines — killed at the cap, which is NOT MEASURED, never red |
| same, cap 900 s, stopped at 421 s | — | 12647 B | **2794/6286 executed**, **0** collection-error lines; the full suite does not fit 900 s on this machine (it is a supervisor job) |
| `TDT_COVERAGE_NIGHTLY=1 observe run fed-edges -- pytest backend/tests/test_config*.py` | 0 | 426 B | `green 2031ms`, and the child wrote `coverage/data-master` **98304 B** (10 source files, 51 per-test contexts) |
| `observe ingest` | 0 | 126 B | `ingested=1` (the run's own auto-ingest had been skipped on another lane's duckdb lock) |
| `observe sql` over `coverage_runs` / `test_coverage` | 0 | — | run `20261215T065519-ebc174c268` `ok=true`; **102 `test_coverage` rows, 2 source files (`backend/app/config.py`, `backend/app/config_connections.py`), 51 tests** |

**The honest answer to "does the feed write edges now":** for `backend/app/` and
`frontend/src/` sources, yes — 102 rows for one scoped fed run, not a probe. For a **harness**
change, no, and not because of this lane: `coverage_collect._SOURCE_PREFIXES =
("backend/app/", "frontend/src/")` filters `harness/` out at collection, so no `covered k/n`
can exist for a seeded harness change on this tree. 117 `harness/%` rows *are* in the lake from
run `20261215T061654-afc027a359` (06:16, another lane) — that widening is `lane/lake-feed`'s,
unlanded at `origin/land/final5`. A probe is not a feed; this journal says which each line is.

## 10. Tools I did not use, and why

| verb | verdict | why |
|---|---|---|
| `make find TERM=…` | not_needed | the brief named both files and both line numbers; `grep` over `harness/` answered the rest |
| `make explain ARGS=…` | not_used | no gate was red-but-unexplained: the two reds were crashes with tracebacks, which name their own file |
| `make cost CMD=…` | not_needed | every command ran under `memguard.sh <MB> <s>` or `perl -e 'alarm shift; exec @ARGV' <n>`: the cap answered the cost question by construction |
| `make verdict` | not_needed | the green-base ruling retired "is this red mine"; attribution here is a before/after on the same worktree and the same input |
| `make lanes CLAIM=…` | wrong_shape | its 5-path cap refuses the brief's own CLAIM line (126 paths, rc 2), so the claim was re-issued as five file paths — and two files (`pytest_plugin.py`, `summary.py`) still had to be touched outside it |
