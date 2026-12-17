# ci-owner-tests-red — work log
**Wall clock:** 2026-12-17T10:15:00-05:00 → 2026-12-17T12:05:00-05:00   **Commands:** 44   **Guarded seconds:** ~2 400
**Tip at start:** 4be8047f5 (`origin/land/final5`)   **Tip at end:** ee95d5d73 (all code; this worklog commit on top)   **Files touched:** 14
## LOG
```jsonl
{"t": "2026-12-17T10:15:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T10:22:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/ci-owner-tests-red /tmp/wt-ciot origin/land/final5", "exit": 0, "why": "worktree at 4be8047f5; read the brief, HEAD.md, land_check.py, tests_cmd.py, verify_changed.py, verify.yml"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --plan --base 3ba49ad90", "exit": 0, "why": "the CI selection at 4be8047f5: 20 test files of 827"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --plan --base 9b69d8f89 (worktree at 3ba49ad90)", "exit": 0, "why": "the previous push's selection: 34 test files of 826"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<the 20>\" (macOS, laptop-shared)", "exit": 0, "why": "248 passed, 98 s, peak 1328 MB — the red is not reproducible on macOS"}
{"t": "2026-12-17T10:35:00-05:00", "stamp": "observed", "cmd": "CI=true GITHUB_ACTIONS=true make tests FILES=\"<the 20>\"", "exit": 0, "why": "248 passed, 86 s — the CI profile and CI=true are not the difference either"}
{"t": "2026-12-17T10:40:00-05:00", "stamp": "observed", "cmd": "orb start; docker run --rm -v /tmp/wt-linux:/work ubuntu:24.04 bash linux-run.sh \"<the 20>\"", "exit": 0, "why": "CI=true MAKEFLAGS=--no-print-directory, GNU Make 4.3, uv sync --locked: 245 passed, 2 failed, 1 skipped"}
{"t": "2026-12-17T10:50:00-05:00", "stamp": "observed", "cmd": "docker run … ubuntu:24.04 (+tzdata) <the 34 at 3ba49ad90>", "exit": 0, "why": "1 failed, 548 passed, 1 skipped: the ONLY red is test_projection_census::test_the_header_names_the_sha_the_numbers_were_measured_at"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (after the fix)", "exit": 0, "why": "10 passed — local red-first was the container alone (the local branch land/final5 exists here)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tests_reds.py (before tests_reds.py existed)", "exit": 2, "why": "red-first: ModuleNotFoundError: tests_reds"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py -k owner_tests_summary (before the pattern edit)", "exit": 1, "why": "red-first: _summary still picked `selected 20 of 827`, not `tests: 245 passed, 2 failed`"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"/tmp/rprobe/test_probe.py\" (red child, bare make tests)", "exit": 1, "why": "tests_cmd now prints `   FAILED var.folders…test_probe::test_bad - assert False` under the counts line"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<the 21 incl. test_tests_reds.py>\" (committed tree)", "exit": 1, "why": "232 passed, 3 failed: scripts/size_budgets.json still said 277 for tests_cmd; 3 wall certificates stale"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write scripts/tests_cmd.py", "exit": 0, "why": "recorded the 277 -> 276 shrink; test_check_sizes_write_tree green (1 passed)"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "sabotage 47/47 BITE, parameter-proofs 17/17, scenarios 49 cases, parity 76 passed — recorded in tip_stamps.json"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census (land_check 586, tests_cmd 276, orphan lines 39 365) and reachable live 304 -> 305"}
{"t": "2026-12-17T11:55:00-05:00", "stamp": "observed", "cmd": "docker run … ubuntu:24.04 bash linux-run.sh \"<the 20 at 4be8047f5 + test_tests_reds.py>\" (final commit)", "exit": 0, "why": "AFTER: 251 passed, 1 skipped, 0 failed, 75 s, peak 132 MB (the skip is test_view reading a dirty clone: linux-run.sh is untracked there)"}
{"t": "2026-12-17T12:00:00-05:00", "stamp": "observed", "cmd": "docker run … TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES=/tmp/test_probe.py (red probe, the CI path)", "exit": 1, "why": "the observed red now prints `   FAILED ../tmp/test_probe.py::test_planted_red - assert 1 == 2` under its counts line, read from the observer's log"}
{"t": "2026-12-17T12:00:00-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=4be8047f5", "exit": 0, "why": "green: 15 of 828 selected, static 8.6 s + tests 114.4 s = 125.2 s; the 4000 MB cap was not hit"}
{"t": "2026-12-17T12:03:00-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70, 0 of 4 walls stale; only red is the lander's suite receipt (evidence/suite_green.json read at 770cb1ef6)"}
{"t": "2026-12-17T12:03:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 4be8047f5; uv run python scripts/check_sizes.py --changed 4be8047f5", "exit": 0, "why": "static_delta PASS (0 introduced in ruff/format/pyrefly); sizes 0 over budget, 0 over ceiling; no seam touches"}
{"t": "2026-12-17T12:12:00-05:00", "stamp": "observed", "cmd": "mutation 1: restore land_check._summary's old owner-tests pattern -> pytest -k owner_tests_summary", "exit": 1, "why": "red-proof: 1 failed (`_summary` back to `selected 20 of 827`); restored"}
{"t": "2026-12-17T12:13:00-05:00", "stamp": "observed", "cmd": "mutation 2: `reds = []` in tests_cmd.main -> pytest scripts/tests/test_tests_reds.py", "exit": 1, "why": "red-proof: 1 failed of 3 (the real pytest child printed no FAILED nodeid); restored, tree clean"}
```

## 1. Where I started, and why there
The brief, then `docs/harness/HEAD.md`, then the two owners the symptom names: `scripts/land_check.py`
(`_summary`, `_red_nodeids`, `_step`) and `scripts/tests_cmd.py` (`run_guarded`, `child`, `main`), plus
`scripts/verify_changed.py`'s `_run`/`_run_stage` and the `backend` job in `.github/workflows/verify.yml`.
Two things were unknown: which test was red on Linux, and whether the red was legible at all.

## 2. The recon that paid, and the recon that did not
- **Paid (the whole answer, 6 minutes):** Docker was not running under default context but **OrbStack
  was installed** (`orb start` → `DOCKER_HOST=unix:///Users/dkat/.orbstack/run/docker.sock`). An
  `ubuntu:24.04` container with `make git ripgrep tzdata uv` reproduces the CI runner (GNU Make 4.3,
  detached checkout, `CI=true`, `MAKEFLAGS=--no-print-directory`). The 34-file selection at 3ba49ad90
  red on **one** test, and it is in both CI selections (34 and 20). **~5 minutes of container time.**
- **Paid:** `git log --merges`/`merge-base land/final5` on CI — the test hardcoded the **local branch**
  `land/final5`; a checkout made by `actions/checkout` has only `origin/land/final5`. Locally both
  exist, and locally the local branch is *stale* (3fa1113ef vs origin 4be8047f5), which is why
  `arm_trace.ANCHOR_REFS` already prefers `origin/land/final5`.
- **Paid:** reading `harness/bin/tdt_test_visibility/run_core.py:348` — `observe run` writes the child's
  stdout/stderr to `<run>/logs/` and does **not** echo it. That is the whole illegibility: in the
  `verify-changed` path pytest's `FAILED …` lines never reach `land_check`'s captured output. A bare
  `make tests` (my first container run) *does* stream them, which is why the brief's "the guard's temp
  log" was close but not the cause.
- **Paid:** `observe`'s compact failure block prints `counts=` and `first_failure` (file/line/reason)
  but never a nodeid.
- **Did not pay (cost ~12 min):** `CI=true` + `GITHUB_ACTIONS=true` on macOS — 248 passed; the `ci`
  profile (`-n auto`) and `CI` env are not the difference. The suspicion list in the brief (worker
  flags, profile clamp, `MAKEFLAGS`, xdist width) was wrong on every point: the tests pin
  `TDTOBS_PROFILE` explicitly and the clamp is profile-aware.
- **Did not pay (cost ~5 min):** a first legibility design on `--junitxml` in the `tests_cmd` child.
  The observer **refuses** a caller-supplied `--junitxml` ("the pilot allows only the run-native
  path"), exit 2, `counts not recorded` — measured with a two-file probe under
  `TDTOBS_TESTS_OBSERVE=verify-changed`. That killed the junit seam and the junit XML's classname is
  a dotted module anyway (`scripts.tests.test_x`), not a runnable nodeid.
- **Did not pay:** extending `scripts/pytest_counts.py` (the one owner of pytest's own buckets) to
  write failed nodeids — it is at **98/98** budget, as `tests_cmd.py` (277), `tests_record.py` (64)
  and the census test (700/700) all are. Every obvious home was at its ceiling.

## 3. Dead ends and their price
- `docker info` on the default context: no daemon (1 min) → OrbStack was already installed.
- The slim `ubuntu:24.04` image has **no tzdata**: three `scripts/` modules (`cover.py`, `page_png.py`,
  `showcase_png.py`) died on `zoneinfo` `Europe/London`, reddening `test_script_cli_imports` (not a CI
  red — GitHub runners carry tzdata). Installing `tzdata` isolated the one real failure. Cost: one
  extra container run (~2 min).
- `make verify-changed BASE=4be8047f5` on macOS: the *first* red I hit locally was the static stage,
  because a planted red test inside a budgeted file raised its size (5 min). Not the gate's defect.
- `check_sizes.py --write` with a list of 7 paths: it recorded budgets for `land_check.py` (586) and
  `test_land_check.py` (569), which had **no** recorded row (they inherit the 700 ceiling) — that
  would have moved `PINNED_ROWS_50` for a shrink I did not need. Reverted; wrote `tests_cmd.py` alone.

## 4. What I could not find
- No CI log artefact on this machine, so the failing nodeid was never read from CI itself: it was
  inferred from the two selections' intersection (12 files) and then reproduced on Linux. The
  container's single failure matches the CI evidence (exit 2 for both push runs, land-suite SUCCESS,
  ~114 s).
- The observed path **was** proved end to end on Linux in a container (`TDTOBS_TESTS_OBSERVE=verify-changed
  make tests FILES=<a red probe>`): the summary line carries the counts and, under it,
  `   FAILED ../tmp/test_probe.py::test_planted_red - assert 1 == 2`, read from the observer's
  `<run>/logs/stdout.log`. What no local run can confirm is the CI runner's own checkout shape
  (full fetch, `origin/land/final5` present) — the next push of the PR is the outside judge for
  both the green and the nodeid line.

## 5. Where I waited
- ~90 s for `make tests` on the 20/21-file selection (three times: base, CI-env, tip).
- ~2 min per container run (apt + uv sync ~40 s, tests ~75–125 s).
- `make walls-refresh` ~2.5 min (sabotage 47/47 BITE is the long one).

## 6. The one deletion I believe in
`_summary`'s owner-tests pattern no longer stops at `selected 20 of 827`: adding `tests: \d+ passed`
and `tests: counts not recorded` makes the **counts line** the last match, so the one line a reader
gets is `tests: 245 passed, 2 failed, … · exit 1`. Nothing was deleted there, but the tests_cmd
side **deleted** a re-print of `counts_of(receipt)` (called twice, now once) and the two `took`/`peak`
locals now come from one `(guard.seconds, guard.peak_mb) if guard else (None, None)`, which is how a
277-line file absorbed the change at 276.

## 7. Bugs found, tests added (owner rule 17 Dec)
1. **`scripts/tests/test_projection_census.py::test_the_header_names_the_sha_the_numbers_were_measured_at`
   read the local branch `land/final5`** — a detached checkout (CI, any fresh clone without the local
   branch) died with `fatal: Not a valid object name land/final5`. Fixed to `origin/land/final5`, the
   ref `arm_trace.ANCHOR_REFS` prefers (it also avoids the stale local branch). The regression test is
   the test itself, whose red is the container run above; it cannot fail on a developer machine that
   has the branch, so it is recorded here rather than pinned to a second copy.
2. **A red `make tests` named no test.** Fixed: `scripts/tests_reds.py` (`red_lines`,
   `with_observer_logs`) + `tests_cmd.run_guarded` returning the child's lines + `land_check._summary`.
   Red-first tests: `scripts/tests/test_tests_reds.py` (3, including one real pytest child through
   `tests_cmd.main`) and `test_land_check.py::test_the_owner_tests_summary_shows_the_counts_line_a_red_run_printed`.
3. **Out-of-scope observation, kept green, recorded:** `observe run` swallows a red child's stdout into
   `<run>/logs/stdout.log` with no pointer in its compact failure block, so a developer running
   `make verify-changed` sees no failure text — only counts and `first_failure`. Repro:
   `TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES=<a red probe>` → the failure text is only in
   the run dir. Not fixed here (the observer is another owner); `with_observer_logs` reads those logs
   so the nodeids reach the gate.

## 8. Three lines for the next lane
- If a gate is red on CI and green here, spend five minutes starting **OrbStack** and running the
  selection in `ubuntu:24.04` with `CI=true MAKEFLAGS=--no-print-directory`; it answered this lane.
- A test that shells `git` with a **local branch name** is a CI red waiting: CI has only
  `origin/<branch>`. `arm_trace.ANCHOR_REFS` is the owner of "origin first, local as fallback".
- `make tests` in the observed path hides pytest's output (`observe` logs). Read
  `<run>/logs/stdout.log`; `scripts/tests_reds.py` is where that knowledge now lives.

## 9. Estimates (tagged)
- Linux container reproduction: **evidenced**: 3 runs — 1 failed of 548 at 3ba49ad90 (34 files),
  2 failed of 247 at 4be8047f5 (20 files; one was the container's missing tzdata), and **0 failed of
  251 at the final commit** (21 files, 75 s, peak 132 MB).
- The failing test being *the* CI red: **evidenced** by the intersection of both selections and the
  matching exit 2 + land-suite SUCCESS; **unevidenced** by a CI log (none available here).
- Observed-path nodeid legibility: **evidenced** on Linux in the container under the same env var
  `verify-changed` sets; **unevidenced** on the GitHub runner itself (no CI here) — the next push is
  the outside judge.
- GPU/CPU/disk: container peak 165 MB, local 21-file selection peak 1 328 MB (first run, cold), 734 MB
  later; `docker` image pulls ~200 MB.

## 10. Tools I did not use, and why
- `make find TERM=owner-tests` — `not_used`: ran it, 0 of 2 614 concepts matched; the owner was the
  brief's own (`land_check._summary`), so nothing to build inline.
- `make explain ARGS=land-check` — `not_used`: ran it; it answered `not a gate of its own` (the
  decision lives in `explain_non_gates.py`), so the gate's answer came from `land_check.py` itself.
- `make cost CMD='pytest scripts/tests' ARGS=--cap 4000` — `not_present`: exit 2, no memory lake in
  this worktree (`.cache/tdt-visibility/memory.jsonl` is not carried by `coworktree`); `make tests`
  said the same thing in one line: `cap 4000 MB guessed: no recorded peak for 21 of 21 file(s)`.
- `make verdict` — `not_present`: exit 2 UNKNOWN, nothing measured at this sha in this worktree for
  the same missing lake; every red I met was reproducible in one command, so no join was needed.
- `make lanes CLAIM=scripts/tests_cmd.py LANE=ci-owner-tests-red` — `not_used` as a claim (0 concepts
  indexed for `tests_cmd`); the lane worked alone and `git status` was clean at every commit.
