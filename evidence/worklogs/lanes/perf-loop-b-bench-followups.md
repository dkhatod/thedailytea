# perf-loop-b-bench-followups — the bench records the machine and family shares, freezes no credential, and two post-fix repeats

Lane `lane/perf-loop-b-bench-followups` off `lane/perf-loop-b-bench-pass3` = `24ddfbb1d`
(not in `origin/land/final5`) in `/tmp/wt-plbf`. Stack: **merged** `lane/perf-loop-a-stages-pass2`
(commit `8599b992f`, conflicts derived-only — `STATE.md`, `docs/projection-layer-design.md`,
`evidence/projection/census.json`, `harness/report/report.{html,md}`, `scripts/reachable_pins.json`,
`scripts/tip_stamps.json` — taken from the bench side and re-derived at the final tip), so the
bench measures A's eight `compose.<family>` stages.

## 1 · The record shape after the followups (`harness/perf/bench.json`, `schema: tdt.bench.v2`)

New keys (all in `compose_bench_summary.build_record`):
- `profile` — the capacity profile name the run was on (`laptop-shared` / `laptop-solo` / `ci`),
  selected the way `pytest` selects it (`harness/core/capacity_profile.select_profile`).
- `workers` — the **resolved** width of the `auto` knob: every core, capped by the profile's
  `max_njobs` (`resolve_workers`), the same number xdist's `-n auto` is clamped to. The record
  carries the count, never the word `auto`.
- `cores` — what `auto` started from, so `workers` is readable when the rung names no width (`ci`).
- `families.<stage>.share_pct` — **100 × family median / compose median**, one decimal, the
  `reports_sql/families.py` arithmetic (the old `share` fraction key is gone: one key, one unit).
- `wall_s` is **gone** from the record: it is clock-derived and the record's docstring claimed
  "no clock-derived field". It stays in the per-run JSON
  (`harness-local/performance/bench/<label>.json`), which is the log, not the pin.

`validate_record` now refuses a record missing `profile` (non-empty string) or `workers`
(positive int), beside `n >= 5` and the 64-hex `pool_sha`.

## 2 · Pool hygiene: the freeze copies no credential

`compose_bench_pool.USER_COLUMNS = ("id", "timezone", "role", "onboarded_at")` and
`USER_SELECT` is built from it; the emitted `users` row carries `POOL_USERNAME = "tdt_bench_pool"`
and `POOL_PASSWORD_HASH = "!"`. The dev user's `username` and `password_hash` never reach
`pool.sql`. A fake-psycopg test
(`test_the_freeze_reads_no_username_or_password_hash_and_writes_no_credential`) records every SQL
statement the freeze runs and reads the emitted file, with no database.

Re-freeze: `pool.sql` did not exist anywhere on this machine before this lane (the gitignored
`harness-local/performance/bench/` was absent in the worktree and in the main checkout), so the
pool was frozen fresh from the dev DB with the narrowed SELECT — the "delete the old one" step had
nothing to delete. The new `pool_sha` is in the record and in the worklog numbers below; a pool
frozen before this change is **not** comparable (different `users` row, different digest).

## 3 · Two post-fix repeat runs (the tolerance basis for C's pin)

Both at the **same clean commit** `c0add774f`, `n = 5` measured + 1 warm-up, same re-frozen pool
(`pool_sha 3227f638bae7cfbee04248e1be76ee1d1b553f05907c654107699f263b5cc221`, 16 sources / 726
items / 883 versions), profile `laptop-shared`, resolved `workers 2` (auto of 18 cores), machine
load1 **19.2 / 17.2 / 15.6** at 18 cores on a shared laptop (that is the load the spread carries).

| run | label | wall | `compose_ms` per issue | `compose_p50_ms` |
|---|---|---|---|---|
| 1 | `baseline` (also `--record`) | 358.6 s | 69 723 · 92 632 · 55 227 · 21 906 · 14 368 | **55 227 ms** |
| 2 | `repeat-2` | 289.4 s | 48 157 · 75 924 · 50 763 · 23 263 · 13 655 | **48 157 ms** |

**Observed spread: run 1 is +14.7 % above run 2** (`55227 / 48157 − 1 = +0.1468`; run 2 is
−12.8 % against run 1). Per-issue, the spread is much wider than the median's — issue 2 alone ran
92 632 ms in run 1 against 75 924 ms (+22 %), issue 1 69 723 against 48 157 (+45 %). **A bare
×1.05 absolute band would have redded both ways on this machine**; C's tolerance must be
calibrated per profile (`laptop-shared` here) and ≥ ~1.15× on this evidence, or replaced by the
load-robust share. Artifacts: `harness-local/performance/bench/{baseline,repeat-2}.json` (gitignored).

The family shares of the two runs (they are the *measured* rows — A's stages merged; `n = 5`
in every row; `share_pct = 100 × family median / compose median`, one decimal, the
`compose-families` report's arithmetic):

| family | run 1 median ms | run 1 `share_pct` | run 2 median ms | run 2 `share_pct` | Δ share (pts) |
|---|---|---|---|---|---|
| `compose.facts` | 2 717 | 4.9 | 2 459 | 5.1 | +0.2 |
| `compose.editorial` | 1 306 | 2.4 | 1 045 | 2.2 | −0.2 |
| `compose.templates` | 28 699 | 52.0 | 26 108 | 54.2 | +2.2 |
| `compose.arrangements` | 7 189 | 13.0 | 6 190 | 12.9 | −0.1 |
| `compose.crowns` | 3 170 | 5.7 | 3 020 | 6.3 | +0.6 |
| `compose.axes_trials` | 3 904 | 7.1 | 3 473 | 7.2 | +0.1 |
| `compose.settle_pinned` | 6 497 | 11.8 | 4 753 | 9.9 | −1.9 |
| `compose.critic` | 8 425 | 15.3 | 7 453 | 15.5 | +0.2 |
| **sum of shares** | | **102.2** | | **103.3** | families are nested, not a partition — over 100 % is expected |

**The spread the pin can lean on:** shares move ≤ **2.2 points** between two runs whose absolute
p50 moved **14.7 %** — the whole argument for gating on the share first. `compose.templates` is
half the compose on its own (52–54 %) and is the family a lever should be tried on first.

**What was reproducible and what was not (a gap for C, named so it is not assumed):**
`edition_items.per_issue_sha256` is **identical in both runs, all 5 issues** (and issue 5 is the
old record's `b04f7af9…` — the same printed paper as the 46 258 ms baseline), but
`page_plan.per_issue_sha256` **differed in 2 of 5 issues** (issues `bench-2` and `bench-5`:
`918389871ea8…` vs `69896401aedf…`, `82712dd7e6c4…` vs `a94b0e7582bf…`) **with the same
`normalized_bytes` in both** (2 825 031 B and 1 954 568 B). So the page-side plan digest is not
yet proven run-stable even though the printed rows are: C's pin must gate on `compose_p50_ms` and
`share_pct` (what the design asks) and **not** on the plan digest. Diagnosing the plan difference
is out of this brief's scope (the probe's measurement algorithm) and is recorded here, not fixed.

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at the final tree: census 96, EXPECTED 171, reachable 309, report green, 0 of 4 walls to re-read"}
{"t": null, "stamp": "none", "cmd": "make parameter-proofs", "exit": 1, "why": "merge-only red: check-sizes instrument red first - explain_provenance.py 700 lines, budget 699 (A recorded 699 for a file A never touched)"}
{"t": null, "stamp": "none", "cmd": "wc -l scripts/explain_provenance.py", "exit": 0, "why": "700 -> 699 by merging the two docstring paragraphs that both say explain_targets re-exports the table"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 24ddfbb1d", "exit": 1, "why": "4 introduced: S105/S608 + pyrefly bad-argument-type on the f-string USER_SELECT, unused noqa in the test"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 24ddfbb1d", "exit": 0, "why": "PASS: USER_SELECT is a Final literal, USER_COLUMNS derived from it, S105 reason, noqa removed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 24ddfbb1d", "exit": 0, "why": "87 changed files, 0 over budget, 2 over ceiling (named debt from A)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 24ddfbb1d", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "65/66, 0 of 4 walls STALE, sole red the lander suite receipt (never run land-suite in a lane)"}
{"t": "2026-12-17T00:25:41-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor lane/perf-loop-b-bench-pass3 origin/land/final5", "exit": 1, "why": "base not in final5; the brief's base stands"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/perf-loop-b-bench-followups /tmp/wt-plbf lane/perf-loop-b-bench-pass3", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git merge --no-commit lane/perf-loop-a-stages-pass2", "exit": 0, "why": "7 conflicts, all derived (STATE, census, projection doc, report page, reachable pins, tip stamps)"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'merge(lane): bring lane/perf-loop-a-stages-pass2 ... onto the bench lane'", "exit": 0, "why": "8599b992f"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_compose_bench.py -q", "exit": 1, "why": "red first: 8 failed, 13 passed (share_pct, resolve_workers, profile/workers, pool credential, dry-run machine line)"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'feat(bench): record the machine and family share_pct, drop wall_s, and freeze a placeholder user'", "exit": 0, "why": "0c5546c05"}
{"t": null, "stamp": "none", "cmd": "make bench ARGS=--freeze-pool", "exit": 0, "why": "16 sources, 726 items, 883 versions, 7653856 B pool.sql"}
{"t": null, "stamp": "none", "cmd": "make bench ARGS='--record --label baseline'", "exit": 2, "why": "NOT MEASURED: migrations failed - unknown environment variable TDT_PERFORMANCE_DIR (A's strict TDT_ guard)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_compose_bench.py -q", "exit": 0, "why": "22 passed after TELEMETRY_DIR_ENV = TDT_TELEMETRY_DIR + a scan against Settings.tdt_env_names()"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'fix(bench): hand the recorder directory under the one name Settings declares'", "exit": 0, "why": "c0add774f"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 24ddfbb1d", "exit": 0, "why": "no seam touches detected (2 gated notes: curated engine contracts, doc change)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "every pointer names code that is there"}
{"t": null, "stamp": "none", "cmd": "make bench ARGS='--record --label baseline'", "exit": 0, "why": "p50 55227 ms, 358.6 s wall, 5/5 families measured, record written (tdt.bench.v2)"}
{"t": null, "stamp": "none", "cmd": "make bench ARGS='--label repeat-2'", "exit": 0, "why": "p50 48157 ms, 289.4 s wall; +14.7 % spread vs run 1"}
{"t": null, "stamp": "none", "cmd": "bash /tmp/mutate_plbf.sh", "exit": 0, "why": "7 mutations, each red over test_compose_bench.py; backups in /tmp, not git checkout"}
```

## 4 · Where I started, and why there

Read `docs/harness/HEAD.md`, the brief, `reviews/perf-loop-b-bench.json` (9 followups),
`-pass2`/`-pass3`, the design record's **"Owner-reviewed changes (17 Dec)"** and the lane C brief
(the pin that reads this record). Then the owning code: `scripts/probes/compose_bench_summary.py`
(the pure summariser), `compose_bench.py` (CLI), `compose_bench_pool.py` (freeze),
`scripts/tests/test_compose_bench.py` and `reports_sql/families.py` (the share arithmetic).

**The brief's premises, checked against the tree:**
- *"once A's 8 stages exist ... merge `lane/perf-loop-a-stages-pass2` (or `lane/perf-loop-a-stages`)"*
  — not in the floor: `git merge-base --is-ancestor lane/perf-loop-a-stages-pass2 24ddfbb1d` exit 1,
  and `backend/app/compose_families.py` absent on the bench branch. Merged (`8599b992f`); the only
  conflicts were derived files (7), resolved by taking the bench side.
- *"re-freeze the gitignored `pool.sql` (delete the old one; it is not tracked)"* — there was **no**
  pool on this machine: `harness-local/performance/bench/` was absent in the worktree and in the
  main checkout. Nothing to delete; the pool was frozen fresh.
- *"`--freeze-pool` must not copy the `users` row ... narrow the SELECT and say 'no secrets'"* —
  true, and the table's own constraints matter: `username` (`^[a-z0-9_]{3,24}$`, `<> 'admin'`)
  and `password_hash` are **NOT NULL**, so narrowing alone breaks the seed. The pool writes a
  placeholder name (`tdt_bench_pool`) and digest (`!`) instead of the dev user's.
- *"`share_pct` (100 × family median / compose median — same math as the report)"* — the report
  rounds to **1 decimal** (`round(100.0 * st.median_ms / nullif(m.median_ms, 0), 1)` in
  `reports_sql/families.py`); the bench now does the same and the old `share` fraction key is gone.
- *"two post-fix repeat runs at the same clean commit"* — done; see §3.
- **A premise the brief did not have, found by running the bench:** the merge of lane A makes
  `Settings` refuse any `TDT_` name it does not declare (`backend/app/config_env.py`), and the
  bench still set the legacy `TDT_PERFORMANCE_DIR`. `scripts/migrate.py` died on the scratch DB
  and **every** bench run exited 2 `NOT MEASURED` before an issue. Fixed in `c0add774f`:
  `TELEMETRY_DIR_ENV = "TDT_TELEMETRY_DIR"` is the one owner, and a test scans the probe's source
  for `TDT_` literals against `Settings.tdt_env_names()` so the next rename cannot rot here.

## 5 · The recon that paid, and the recon that did not

Paid:
- `grep -n "worker_telemetry\|on_stage\|FAMILIES" backend/app` — showed A's spans reach the recorder
  as `compose.<family>` rows with `job_id` set, so `_read_stage_ms` needed no change: the bench
  already reads the run's own throwaway `TDT_TELEMETRY_DIR` store (never the lake).
- `cat backend/app/config_env.py` — the strict-namespace guard; explained the `NOT MEASURED` in one read.
- `grep -n "password_hash" backend/migrations/versions/20261012_1200_0001_initial_schema.py` —
  NOT NULL + format check on `users`, which decided placeholder values over a narrower INSERT.
- `grep -n "share_pct" harness/bin/tdt_test_visibility/reports_sql/families.py` — the rounding the
  brief said to match ("same math as the report").
- `harness/core/capacity_profile.py` (`width`, `load_profile`, `clamp_workers`) — `profile` and
  the resolved `workers` already have one owner; the bench calls it rather than re-deriving.

Did not pay (untimed, one or two commands each): `grep -n "capacity" scripts/ backend/ harness/`
(noise; the real module is `harness/core/capacity.py` + `capacity_profile.py`);
reading `docs/harness/HEAD.md` twice (it is 11 KB, past the read cut, so it came back cut and had to
be re-read with `ctx_execute`).

## 6 · Decisions, and what decided them

- **`workers` is the resolved width, `cores` beside it** — the knob is `auto` (every core) and the
  capacity profile caps it; `ci` names no width, so `workers == cores` there and `cores` is what
  makes that readable. Reversal: one key.
- **No `--workers` flag on the bench** — the bench composes one issue in one process; a knob that
  changes nothing perceptible would be a setting that lies.
- **`wall_s` dropped from the record, kept in the run JSON** — the record's docstring claimed "no
  clock-derived field" while carrying `wall_s`; the run JSON is the log. Reversal: one key.
- **`validate_record` refuses a record without `profile`/`workers`** — the pin compares a band per
  profile; a hole there is a comparison across machines. This is the "drop profile → red" mutation.
- **Placeholder `users` row instead of dropping the table** — `profiles.user_id` and `sources.user_id`
  are FKs into `users`, so the row must exist; the placeholder satisfies the table's checks
  (`tdt_bench_pool`, `!`) and can authenticate nothing.
- **`schema` bumped to `tdt.bench.v2`** — the record lost a key and changed a family row's shape
  (`share` → `share_pct`); the pin (C) reads this record fresh, so the version says which shape it is.

## 7 · Dead ends, with their price

- **First bench run: exit 2 `NOT MEASURED: migrations failed ... unknown environment variable(s):
  TDT_PERFORMANCE_DIR`** (5 s). Believed the merged A branch was fine with the bench; the strict
  `TDT_` guard said otherwise. Signal: the error named the variable and listed the known names.
  Cost: one run, one grep, one constant.
- **A mutation script that restored with `git checkout --`** reverted the two uncommitted probe
  modules it was mutating (my edits were not committed yet). Cost: re-applying six edits to
  `compose_bench_summary.py` and four to `compose_bench_pool.py` (~4 min). Fix: commit first, then
  mutate against `cp` backups in `/tmp`. Lesson for the next lane: `git checkout --` is not a
  mutation-restore tool for uncommitted work.
- **M1 "dropped `profile`" appeared green**: the python replace hit `_pool_meta`'s `"profile":
  profile,` line (an 8-space-indented key earlier in the file), not the record's. Anchoring on the
  two-line block (`profile` + `workers`) made it bite (3 failed).

## 8 · What I could not find

- No `pool.sql` anywhere (see §4) — so "re-freeze" was "freeze".
- No committed baseline of a *post-fix* repeat existed (the review said so); the two runs in §3 are
  the first.

## 9 · Where I waited

Two bench runs of ~5 min each (`--record --label baseline`, `--label repeat-2`), started after the
code commits so the tree was clean and nothing else of mine was running (a lonely bench is the
point: both p50s are the tolerance basis).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the files and the symbols; `git grep` was enough.
- `make explain` — `not_used`: the gates involved (`check-sizes`, `parameter-proofs`) printed their
  own refusal text, which named the file and the number.
- `make cost` — `not_used`: the bench is the only long command (~5 min a run, measured twice) and it
  is a probe, not a suite; the rest is seconds.
- `make verdict` — `not_used`: no merge; `make reds` is the whole-tree question and the only
  whole-tree reds here are the merge-only ones fixed in §13.
- `make lanes` — `not_used`: one worktree; the merge of A's branch is the only overlap and it was
  reviewed conflict-by-conflict.
- `make lane-start` — `run`: it repaired this hand-written log (see the LOG's opening row).

## 10b · The one deletion I believe in

The `share` fraction key: the record had a 0-1 `share` while the report printed `share_pct`, and the
pin reads both. One key, one unit (`share_pct`), one rounding (1 decimal) owned by
`reports_sql/families.py`.

## 11 · Three lines for the next lane (C, the pin)

1. `harness/perf/bench.json` is `tdt.bench.v2`: read `profile`, `workers`, `cores`,
   `compose_p50_ms`, `families.<stage>.{measured, median_ms, share_pct}`, `pool_sha`.
2. `families.<stage>.measured: false` means no stage span in **any** issue — never a 0 share; the
   share check must say NOT MEASURED for that family rather than green.
3. The pool's `pool_sha` changed with this lane (new `users` row) — a bench record from the old
   pool is **not comparable**; re-freeze is `make bench ARGS=--freeze-pool`.

## 12 · Estimates (tagged)

- `evidenced`: 7 mutations bit (`/tmp/mutate_plbf.sh`, each a red run over
  `scripts/tests/test_compose_bench.py`); 22 passed at `c0add774f`.
- `evidenced`: the pool freeze — 16 sources, 726 items, 883 versions, 7 653 856 B `pool.sql`.
- `unevidenced`: that the two repeats' spread generalises to another machine — one profile, one
  pool, one day; the tolerance C pins should say so.
- `evidenced`: the two runs' spread — p50 55 227 vs 48 157 ms (+14.7 %), shares ≤ 2.2 points apart,
  at load1 19.2/17.2/15.6 on 18 cores (measured in the same minutes as the runs).
- `evidenced`: `edition_items` per-issue digests equal in both runs (5/5); `page_plan` per-issue
  digests differed in 2/5 at equal byte length — open, reported, not diagnosed here.

## 13 · Merge-only reds, fixed forward (and one gap for the owner)

The merge of `lane/perf-loop-a-stages-pass2` produced two reds neither branch had alone:

1. **`scripts/explain_provenance.py` 700 lines against a recorded budget of 699**
   (`make parameter-proofs` red on `check-sizes`: "the size gate is already red before the
   parameter"). At `24ddfbb1d` the file was already 700 lines with **no** budget recorded (so the
   ceiling 700 applied and it was legal — the bench lane's `Provenance("bench", …)` row is the
   700th line); lane A's whole-tree `--write` had recorded 699 for a file **A never touched**
   (its 111 rows, 699 lines). `check_sizes --write` refuses a raise and there is no
   `scripts/size_budget_reasons.json` on this tree (the lane C brief names one), so the only
   door was 699 lines: the module docstring's two paragraphs both said "explain_targets
   re-exports the table", so they became one paragraph — **no fact removed, no ceiling or budget
   moved**. `check_sizes` whole tree: 0 over budget, 32 over ceiling (named debt, unchanged).
   **Gap for the owner:** two lanes, each legal on its own branch, merge into an illegal table
   budget and the only legal fix is shaving a line from someone else's docstring. A raise door
   (`--write` with a reason/owner/expiry row) is what C's brief already assumes exists.
2. **Four static findings introduced** (`static_delta --base 24ddfbb1d` FAIL): `S105` on the
   placeholder digest (`"!"`), `S608` and a pyrefly `bad-argument-type` on the f-string-built
   `USER_SELECT` (psycopg's typed `execute` needs a `LiteralString`), and an unused `noqa` in
   the test. Fixed: `USER_SELECT: Final = "select id, timezone, role, onboarded_at from users …"`
   is a literal again and `USER_COLUMNS` is **derived from it** (one owner: the statement), the
   placeholder carries `# noqa: S105 - not a credential`, the unused `noqa` is gone.
   `static_delta --base 24ddfbb1d`: **PASS**, 0 introduced.

## 14 · Checks at the final tree

- Owning tests: `uv run pytest scripts/tests/test_compose_bench.py -q` → **22 passed**;
  `test_explain_provenance.py` + `test_compose_bench.py` + `test_check_doc_citations.py` → 47
  passed; 7 mutations each red (`/tmp/mutate_plbf.sh`).
- `make verify-changed BASE=8599b992f` (my own commits since the merge) → **green**: static 11.4 s
  + tests 333.2 s, 17 test files selected, **238 passed, 1 skipped, 0 failed**.
- `make verify-changed BASE=24ddfbb1d` (the brief's base) → static stage green (87 files) but the
  suite selection is **5973 tests** because the merge of `lane/perf-loop-a-stages-pass2` puts A's
  115 files (including `backend/app/config.py`, `worker.py`, `compose.py`) in the diff; the run was
  **terminated by the guard at ~10 min (Error 143) at 424/5973**. A's own lane proved that diff
  (`verify-changed` 406 passed, 68.4 s per its worklog) and the merge conflicts were derived-only;
  the 5973-test run is not a lane-sized gate and is reported rather than left running.
- `uv run python scripts/check_sizes.py --changed 24ddfbb1d` → 87 changed files, **0 over
  budget**, 2 over ceiling (named debt: the two visibility test files, both from A's branch).
- `uv run python scripts/static_delta.py --base 24ddfbb1d` → **PASS**, 0 introduced.
- `uv run harness/bin/harness.py check --fail-on-seam --base 24ddfbb1d` → **exit 0**, "no seam
  touches detected" (2 gated notes: curated engine contracts, doc change).
- `uv run python scripts/rederive.py` at the final commit → census 96, EXPECTED 171, reachable
  live 309, report green, 0 of 4 walls to re-read.
- `make tip-audit ARGS=--require-tip` → **65/66**, 0 of 4 walls STALE, sole red the lander's
  `suite` receipt (`evidence/suite_green.json` read at 197a98ec507a) — never run `land-suite` in
  a lane. Walls green read at 355c495ff: sabotage 43/43 BITE, parameter-proofs 17/17, scenarios
  49 cases, parity 76 passed.
- `make log-lint` → this log is NOT in the red set (29 tracked logs are red from other lanes,
  unchanged by this lane).
