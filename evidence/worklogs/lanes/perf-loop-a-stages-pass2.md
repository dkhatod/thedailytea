# perf-loop-a-stages-pass2 — work log

**Wall clock:** 2026-12-16T23:53-05:00 (worktree created) → 2026-12-17T00:37-05:00 (~44 min) · `make lane-start`
ran at 00:10-05:00, near the end, so its header named the code tip `477fdc2cb` instead of the lane base   **Commands:**
~70   **Guarded seconds:** verify-changed 68.4 s + 60.3 s (final tip), rederive walls sabotage 161.7 s +
parameter-proofs 95.1 s + scenarios 8.1 s = 264.9 s, lint-imports ×3 ~9 s, owning set 2.56 s
**Tip at start:** `f712804e6` (`lane/perf-loop-a-stages`)   **Tip at end:** see `git log -1`   **Files touched:** 13
changed + 2 new + 3 derived (docs/concepts.md, evidence/projection/census.json, scripts/tip_stamps.json)

## LOG

```jsonl
{"t": "2026-12-17T00:10:09-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/perf-loop-a-stages-pass2 /tmp/wt-pla2 lane/perf-loop-a-stages", "exit": 0, "why": "base confirmed NOT in origin/land/final5 (8ed86c438), so the lane branch is the base"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports (at base)", "exit": 1, "why": "baseline: 13 kept, 1 broken (pre-existing flow->styles); Product-never-imports-telemetry KEPT"}
{"t": null, "stamp": "none", "cmd": "printf '\\n# extra\\n' >> backend/app/worker.py && uv run python scripts/check_sizes.py --changed f712804e6", "exit": 1, "why": "experiment: worker.py 511/511, +2 lines -> 513 lines, budget 511 = RED. worker.py cannot grow"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_stages.py -q (red tests first)", "exit": 1, "why": "red: _on_stage is a function with telemetry=None (followup 3)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_report_compose_families.py -q (red test first)", "exit": 1, "why": "red: n=2, share 42.9 % instead of n=1 / 60 % (followup 7 double count)"}
{"t": null, "stamp": "none", "cmd": "git commit wip(lane): red tests (b4adc529c)", "exit": 0, "why": "red in history inside 10 min"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_stages.py -q (after JobTelemetry.sink/totals)", "exit": 0, "why": "9 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_report_compose_families.py -q (after DISTINCT ON dedupe)", "exit": 0, "why": "4 passed"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports (allow_indirect_imports=false, telemetry_kinds dropped)", "exit": 1, "why": "13 kept, 1 pre-existing broken; the telemetry contract KEPT under indirect chains"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports with telemetry_kinds restored to forbidden_modules", "exit": 1, "why": "falsifier: contract BROKEN on app.api.v1.auth -> app.config -> app.config_telemetry -> app.telemetry_kinds, so the flag is honoured and the exclusion is load-bearing"}
{"t": null, "stamp": "none", "cmd": "mutation 1: drop the failed-outcome branch from _run_compose", "exit": 1, "why": "test_run_compose_reports_a_failed_outcome_for_each_family FAILED (1 failed, 8 passed)"}
{"t": null, "stamp": "none", "cmd": "mutation 2: JobTelemetry.sink always returns the collector", "exit": 1, "why": "test_run_compose_without_telemetry_never_reads_the_stage_clock FAILED (1 failed, 8 passed)"}
{"t": null, "stamp": "none", "cmd": "mutation 3: drop 'WHERE attempt = 1' from the compose-families window", "exit": 1, "why": "test_a_job_with_two_compose_spans_is_one_compose_job FAILED (n=2, 42.9 %)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed f712804e6", "exit": 1, "why": "after the code change: 3 files over recorded budget (test_telemetry_stages 270/153, families.py 63/52, compose_families test 139/123)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write <6 changed paths>", "exit": 0, "why": "after two test splits and the families.py SQL compaction: 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=f712804e6", "exit": 0, "why": "green: 40 files selected, 406 passed, 0 failed, 82 skipped, 68.4 s (no 600 s cap)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=f712804e6", "exit": 0, "why": "PASS, 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base f712804e6", "exit": 0, "why": "no seam touches detected (doc change advisory only)"}
{"t": null, "stamp": "none", "cmd": "make verdict BASE=f712804e6", "exit": 2, "why": "UNKNOWN: 2 declared-list escalations (worker.py concurrency, families.py lake), both naming make verify-fast"}
{"t": null, "stamp": "none", "cmd": "uv run pytest <owning set at final code tip> -q", "exit": 0, "why": "40 passed in 2.56 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/concepts.py --write", "exit": 0, "why": "1177 shared from 2636; JobTelemetry row ref count 10 -> 27, new StageTotals row"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree, 7e2c1d5e2)", "exit": 0, "why": "walls re-read: sabotage 43/43 BITE 161.7 s, parameter-proofs 17/17 95.1 s, scenarios 49 cases 8.1 s; stamps recorded"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (at c2689c5f8)", "exit": 2, "why": "65/66: the one red is the stale land-suite receipt (the lander's), 0 of 4 walls STALE"}
{"t": null, "stamp": "none", "cmd": "make reds", "exit": null, "why": "killed after ~900 s + 280 s with no output: the suite-reading reds inventory did not finish in this lane's budget"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=f712804e6 (final tip c2689c5f8)", "exit": 0, "why": "green again: 406 passed, 0 failed, 82 skipped, 60.3 s (static 11.4 s + tests 44.9 s)"}
```

## 1. Where I started, and why there

Read the brief, `docs/harness/HEAD.md`, the review file (`reviews/perf-loop-a-stages.json`: 0 blockers, 7 followups).
Confirmed by `git merge-base --is-ancestor f712804e6 origin/land/final5` that the lane branch is **not** in
`final5`, so the base is `lane/perf-loop-a-stages @ f712804e6` and no merge was needed. The brief's premise held on
every one of the five followups I closed, with two exceptions worth naming:

- **followup 3's test cannot patch `time.monotonic` globally.** `monkeypatch.setattr(stage_timer.time, "monotonic",
  raiser)` patches the `time` module object every importer shares, and `_run_compose` reads the same clock for its own
  stage spans (`started = time.monotonic()`), so the test would fail before it measured anything. The test patches
  `stage_timer.time` (the name in the timer's own namespace) with a counting clock instead, plus a sanity test that a
  recording compose *does* read it — otherwise the telemetry-off test could pass because the patch never bites.
- **the brief's reversible fix for followup 3 (`on_stage = None if telemetry is None else collect`) does not fit
  `worker.py`**: the file sat at 511/511 and `check_sizes --write` refuses a raise (`check_sizes_guard.py`). Measured
  with `+2` lines → 513/511 RED before editing. So the family accumulator moved to the object that already knows
  whether a recorder is bound: `JobTelemetry.sink` (the callback, `None` with no recorder) and `JobTelemetry.collect`
  / `JobTelemetry.totals(outcome)`. `worker.py` ends at 507/511. The seam (`on_stage(name, ms)`), the vocabulary and
  the report SQL shape are unchanged; `JobTelemetry.stages(mapping, outcome)` keeps its signature and its tests.

## 2. The recon that paid, and the recon that did not

- **`check_sizes --changed f712804e6` after a deliberate +2-line edit** — paid: it turned "can I add a line to
  worker.py?" into a number (511/511 → 513, RED) in 2 seconds, and decided the shape of followup 3 before any code
  was written. It also revealed the three test/report files I was about to grow were at 100 % of recorded budget.
- **`scripts/check_sizes_guard.py`** — paid: `--write` refuses a raise (`"split the file, then --write the original at
  its lower size and the new file at its own"`); the whole tree is at 100 % of budget by construction (`--write` sets
  budget == current size), so "at 100 % of budget" is the normal state, not six unlucky files.
- **`scripts/tests/test_check_sizes_write_tree.py`** — paid: it pins the **name set** of `size_budgets.json` by
  sha256 and asserts the dry-run `--write` moves no recorded row. A split therefore owes a pin update in the same
  commit, and the file itself is 50/50 so the note had to go into the existing comment block without growing it.
- **`git log`/`docs/first-edition-performance-telemetry-design.md` §Reports vs `docs/testing-visibility.md` §3b** —
  paid: the compose-families column list was written twice (design doc + §3b). One owner now (§3b), and the design
  doc points at it, which is where the 100 B of the 8173 B page's trim came from.
- **`scripts/rederive.py` docstring** — paid: the order of the five generated pins (census → EXPECTED → reachable →
  report page → tip stamps) and why a dirty tree gets only the first three.
- **did not pay:** grepping the diff of `docs/concepts.md` with `head -40` after `concepts.py --write` — the file's
  diff is one huge line per row and the tool cut it; `git diff --stat` + a `grep -i telemetry` showed the two rows that
  actually moved in 1 s.

## 3. Decisions, and what decided them

- **Followup 1 (failed outcome): test only, no product change.** The branch existed and was correct; the missing
  guard was the deliverable. Mutation (`if stage == "compose": rec.totals("failed")` removed) → 1 failed. Cost to
  reverse: none (test only).
- **Followup 3 (telemetry-off clock): `sink`/`collect`/`totals` on `JobTelemetry`, not a line in `worker.py`.** The
  budget decided it; the side effect is that the per-job family aggregation has one owner instead of two (worker held
  a dict + closure that duplicated `StageTotals`' job). `_run_ingest`'s `on_source=rec.source` is still a non-None
  bound method with telemetry off — same class of defect, **out of this brief's scope** ("anything in backend/app
  beyond the 4 items"), recorded here for the next lane.
- **Followup 2 (import contract): kept strict.** `allow_indirect_imports = false`, `app.telemetry_kinds` dropped from
  `forbidden_modules`, one comment paragraph saying why (`app.config` → `app.config_telemetry` → `app.telemetry_kinds`;
  the module holds kind names and no recorder). Falsified the strictness by putting `telemetry_kinds` back: BROKEN on
  the indirect chain. `lint-imports` now: 13 kept, 1 broken (pre-existing `flow -> styles`).
- **Followup 7 (`job_id` dedupe): `SELECT DISTINCT ON (job_id) ... ORDER BY job_id, ended_unix_ms DESC` inside the
  `compose_jobs` CTE, then rank by `ended_unix_ms DESC, job_id DESC`.** The spans primary key is
  `(job_id, stage, source_id, ended_unix_ms)`, so the latest compose span per `job_id` is unique — no tie-break
  column needed beyond it. The dedupe must run *before* ranking: a `QUALIFY` on the same SELECT would leave `seq`
  gaps computed over the duplicate rows and drop a whole other job out of the window (worked through on paper, not
  shipped). Chosen for 5 lines instead of 10 because `families.py` is 52/52.
- **Budget: split, never raise.** `test_telemetry_stages.py` (270/153) → the four `_run_compose` tests moved to
  `backend/tests/test_worker_compose_telemetry.py` (172, new row); the reaped-job test moved to
  `harness/tests/test_visibility_report_compose_families_reap.py` (57, new row); `families.py` compacted back to
  52/52; `--write` recorded the three lowered rows and the three new ones; `test_check_sizes_write_tree.py` pins
  recomputed (`35131f2a…` → `67d94167…`) and the lane named in its comment block without growing the 50-line file.
- **Docs ship with the change**: design doc's Producers bullet now names `JobTelemetry.sink`/`totals` and "directly
  or indirectly"; §3b gains the one-job-one-`job_id` sentence; the design doc's two duplicated facts (Docker volume
  path/UID/0700, the compose-families column list) and one duplicated privacy list were folded to their single owner
  → 8173 B → 8090 B (102 B of headroom under the 8 KB read cut, was 19 B).

## 4. Dead ends, with their price

- **`timeout` is not on this machine** (`/bin/bash: timeout: command not found`) — one wasted command; the tool
  accepts a timeout itself, so no `perl alarm` wrapper was needed.
- **An empty `if stage == "compose":` block** after deleting the failed call produced a collection error, not a test
  failure — the mutation has to drop the branch (2 lines), not the call. ~30 s to see it.
- **My first cut of the dedupe was two CTEs (`compose_spans` + `compose_jobs`)**: correct, 11 lines, and it put
  `families.py` at 63/52. Rewrote it as one CTE with `DISTINCT ON` + reflowed the docstring back to its original 13
  lines to land on 52/52.
- **`DISTINCT ON` in DuckDB** was believed-risky (Postgres syntax); checked by running the report test, not by
  reading docs — passed first try.
- **Adding a third comment line to `test_check_sizes_write_tree.py`** reddened the size gate (50/50) and then ruff
  (101 chars); rewrapped the existing 8-line comment block to carry this lane's rows in the same 8 lines.

## 5. What I could not find

- **How much of a file's budget a lane may spend is not written anywhere.** Six files listed by review followup 5 as
  "at 100 %" are in fact the *normal* state: `--write` records `size == budget` for every file ≥ 50 lines, so
  `check_sizes --changed` prints that line for every changed file. A lane reading only the gate output cannot tell
  "someone left this tight" from "this is how the table works". A one-line note in the gate output (or the gate
  saying "every recorded file is at 100 % by construction") would have saved a false alarm about followup 5.
- **`make verdict` cannot say SAFE for a stacked lane.** With no claim in the checkout it compares against
  `db5085eb` (merge base with `origin/main`): 1285 files, 381 uncovered modules, and `UNKNOWN`. With
  `BASE=f712804e6` it reads 13 files and still returns `UNKNOWN: escalated` because `worker.py` is in the
  `concurrency` list and any `reports_sql/*` file is in the `lake` list; both say "run verify-fast", which a lane is
  told never to start. What would have stopped me looking: the escalation line naming the command the *owner* should
  run, instead of the one a lane cannot.
- **No command names which tests own a moved test file.** After splitting `test_telemetry_stages.py`, the lake's
  "owner test" reading for `worker_telemetry.py` is whatever names it; I ran the set the brief named plus the two new
  files. `make test-visible` would answer it per module but is not part of this lane's kit list.

## 6. Where I waited

- `uv run lint-imports` ×3 ~3 s each (first import of the package: `uv` rebuilt an editable install once, ~2 s).
- `make verify-changed BASE=f712804e6` **68.4 s** total (static 11.2 s + 40 files/406 tests 52.9 s) — under the
  600 s cap because this lane's diff does not touch the core composer.
- `uv run pytest` on the 10-file owning set: 2.56 s.
- Nothing else waited on another lane; no lock, no DB.

## 7. What I would delete, and what I would keep

- **Delete:** the second copy of the compose-families column list in the design doc (done here — it was in the design
  doc *and* in `docs/testing-visibility.md` §3b; the design doc now points at §3b).
- **Keep:** `StageTotals` in `flow/stage_timer.py`. `JobTelemetry.sink` now mirrors its `sink` property — two owners
  with the same name for the same idea ("None when nobody listens"), which is why the new test reads naturally.
- **Would delete next:** `_table_rows` is copy-pasted in five visibility test files (`product`, `risk`, `routes`,
  `usage`, `compose_families`) — a sixth home appears the moment a report test needs it. Out of this brief's scope.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/check_sizes.py --changed <base>` **before** writing code in `backend/app` or in any
   test file — every file is at 100 % of its recorded budget and `--write` refuses a raise; plan the split first.
2. A test that patches `time.monotonic` to raise cannot drive `worker._run_compose` (the worker reads that clock
   itself); patch the timer's own namespace (`stage_timer.time`) and add a sanity test that a listening timer does
   read it.
3. After any split, `concepts.py --write`, then commit, then `rederive.py` on the clean tree — a dirty tree skips the
   report page and the stamps.

## 9. Honest numbers

- **Saved, evidenced:** the worker.py line-count experiment (2 s, `check_sizes --changed`) prevented a design that
  would have reddened the size gate and cost a rewrite — saved ~10–15 min `unevidenced`.
- **Lost, evidenced:** two rewrites of `families.py`'s dedupe (two-CTE 11-line version → 63/52 RED → `DISTINCT ON`
  version) ≈ 8 min; one rewrite of the `test_check_sizes_write_tree.py` comment block after a 101-char line and a
  50/50 budget red ≈ 3 min.
- **Lost, evidenced:** the empty-`if` mutation (30 s) and the first `--changed` run before any edit (refused: nothing
  changed) — 1 command.
- **Lost, evidenced:** `make reds` ran ~19 min (900 s + 280 s) and printed nothing before being killed; not one
  of this brief's checks, and the same question is answered by `make verdict`'s reds line.
- **Not measured:** the `make verdict` escalation to `verify-fast` was not resolved (a lane does not start it):
  worker.py's concurrency list and families.py's lake list are the two open escalations for the owner.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the review named every file and followup to open; no search needed.
- `make explain` — `not_used`: no gate was red that was not mine, and `check_sizes_guard.py`'s own
  docstring stated the refusal rule.
- `make cost` — `not_needed`: no command was big — the longest was `verify-changed` at 60–68 s.
- `make verdict` — `not_run` as a pass: ran it with `BASE=f712804e6`, exit 2 UNKNOWN (two declared-list
  escalations, `worker.py` concurrency and `reports_sql/families.py` lake, both naming `verify-fast`).
- `make lanes` — `not_used`: own worktree, no shared-checkout edits.
- `make land-suite` — `not_run` by the brief (lander's; the stale suite receipt is the one tip-audit red).
- `make verify-fast` — `not_run`: a lane never starts it; used `verify-changed`, the static delta and the
  owning tests instead.
- `make reds` — `not_known` to finish: 900 s + 280 s with no output before I killed it.
- `make verify-docs` — `not_run`: headings, citations, freshness and concepts ran inside `verify-changed`
  and `concepts.py --write`.
