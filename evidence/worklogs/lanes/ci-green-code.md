# ci-green-code — work log

**Wall clock:** 2026-12-17T02:34:06-05:00 → 2026-12-17T03:25:00-05:00 (~51 min)   **Commands:** ~70   **Guarded seconds:** ~480 s in rederive walls-refresh + verify-changed
**Tip at start:** 90565a148 (origin/land/final5)   **Tip at end:** 9db3621c0 + this worklog commit   **Files touched:** 12 code/test + 4 derived (census, report ×2, tip_stamps, doc)

## LOG

```jsonl
{"t": "2026-12-17T02:34:06-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T02:36:19-05:00", "stamp": "observed", "cmd": "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.abbrev GIT_CONFIG_VALUE_0=8 pytest scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline scripts/tests/test_view_failures.py::test_failures_page_size_is_pinned_and_a_drift_reds", "exit": 1, "why": "red before: failures page 7056 vs 7053 (3 short shas × 1 byte); commit 314043171"}
{"t": null, "stamp": "none", "cmd": "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.abbrev GIT_CONFIG_VALUE_0=8 .venv/bin/python scripts/escapes.py | wc -c", "exit": 0, "why": "after: 7051 bytes; walls page (suite_green stubbed) 413 bytes at both abbrev widths"}
{"t": null, "stamp": "none", "cmd": "git clone --no-hardlinks /tmp/wt-cgc /tmp/fresh-cgc && git -C /tmp/fresh-cgc reflog expire --expire=now --all && git -C /tmp/fresh-cgc gc --prune=now", "exit": 0, "why": "fresh-clone 47 == 46 red for the dangling cited sha; the clone alone still had 4db013a4"}
{"t": "2026-12-17T02:47:42-05:00", "stamp": "observed", "cmd": "git commit fix(memguard) + fix(explain)", "exit": 0, "why": "6bf19f5a1, c755f35bb"}
{"t": "2026-12-17T02:47:55-05:00", "stamp": "observed", "cmd": "git commit fix(tests) skip + fix(verify) MAKELEVEL + fix(land-check) nodeids", "exit": 0, "why": "c40902bbe, 342dfbc45, 04e798292"}
{"t": null, "stamp": "none", "cmd": "MAKEFLAGS=w MAKELEVEL=1 pytest harness/tests/test_ops_verdicts.py::test_a_step_that_dies_before_printing_is_broken scripts/tests/test_tool_inventory.py::test_first_minute", "exit": 0, "why": "green after --no-print-directory; red before (banner in ran.out; make help 18 lines vs 15+1)"}
{"t": null, "stamp": "none", "cmd": "PATH=/usr/bin:/bin:/usr/sbin:/sbin pytest scripts/tests/test_verify_commit.py::test_the_real_tree_is_at_the_sha_and_is_gone_afterwards", "exit": 0, "why": "red before (git: 'coworktree' is not a git command); green after via worktree fallback 33410bbbc"}
{"t": "2026-12-17T02:48:17-05:00", "stamp": "observed", "cmd": "git commit chore(pins) census", "exit": 0, "why": "e4cffe05f"}
{"t": "2026-12-17T02:50:17-05:00", "stamp": "observed", "cmd": "git commit fix(verify-commit) fallback (amend of dd3b4a1f9)", "exit": 0, "why": "33410bbbc"}
{"t": "2026-12-17T02:57:54-05:00", "stamp": "observed", "cmd": "git commit docs(projection) §3 line counts + chore(walls) refresh", "exit": 0, "why": "9db3621c0, 9d3c01538"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=90565a148", "exit": 0, "why": "548 passed, 1 skipped (walls baseline: suite receipt is the lander's), 201.1 s"}
{"t": null, "stamp": "none", "cmd": "python scripts/static_delta.py --base 90565a148 && python scripts/check_sizes.py --changed 90565a148 && uv run harness/bin/harness.py check --fail-on-seam --base 90565a148 && python scripts/tip_audit.py --require-tip", "exit": 1, "why": "static PASS 0/0; sizes 0 over budget; seam no touches; tip-audit 0 STALE, 1 red = suite receipt (lander's)"}
{"t": null, "stamp": "none", "cmd": "make lanes; make reds; make find TERM=tip-audit; make cost CMD='pytest scripts/tests/test_view.py' ARGS='--cap 4000'; make explain ARGS=tip-audit; make verdict", "exit": 2, "why": "kit: reds/verdict exit 2 (pre-existing product-facts untracked + expired acceptance); cost has no lake"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md`; made the worktree with
`git coworktree add -b lane/ci-green-code /tmp/wt-cgc origin/land/final5` (90565a148) and
ran `make lane-start LANE=ci-green-code`. The brief's premises held on this tree: the
three `--short` calls were real, `4db013a4` was a local-only commit, `git-coworktree`
was not the issue locally but is absent from a runner, and `test_first_minute` really
counts 18 lines under a make banner.

## 2. The recon that paid, and the recon that did not

Paid: `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.abbrev GIT_CONFIG_VALUE_0=8` simulates
the fresh clone's 8-char abbreviation without writing `core.abbrev` into the shared
`.git/config` (this tea-pgstack worktree shares thedailytea's `.git`).
Paid: `python scripts/check_sizes.py --changed 90565a148` showed `test_verify_commit.py`
at **473/471** after the skip — the file was already at budget, which killed the skip
design and produced the `git worktree` fallback in `prepare_tree` (smaller, and the
test now runs on CI instead of skipping).
Paid: `git clone --no-hardlinks` copied the unreachable `4db013a4` too; the fresh-clone
47 == 46 only reproduced after `git reflog expire --expire=now --all && git gc --prune=now`.
Paid: `python scripts/rederive.py` found `test_projection_census` §3 drift (land_check
507→550, verify_stages 142→144) that the brief's "re-derive pins/census/concepts" implied.
Bought nothing: reading all of `worklog_lint.py` to write §10 (the template row shape
was enough); a second full `test_tip_audit.py` run (121 s) after the walls refresh — the
two targeted tests were the answer.
Paid, late: committing this worklog made it a tracked file naming `tip-audit`, so the
next `rederive.py` moved the projection census's tip-audit consumers 75→76 mentions
(records 33→34) and `test_projection_census` reddened on §6's quote; §6 and its
84+82+75+44=285 sum were re-quoted to 76/286.

## 3. Decisions, and what decided them

- **Cited sha `4424658bb`** (landed replay of `4db013a4`, identical commit message), not
  `2aaf2f5a9` (the land commit of the same lane): the incident the gate narrates is the
  commit's own subject. Reverse cost: one string, `git cat-file` + merge-base checks.
- **Item 4 shape corrected**: brief said skip the test; the test file is at its 471-line
  budget and `verify_commit.prepare_tree` would still fail on a runner's `make
  verify-commit`. Fallback to `git worktree add --detach` when `git-coworktree` is not on
  PATH keeps `.worktreeinclude` on the author clone and removes the crash everywhere
  (reverted the skip in c40902bbe; verify_commit.py stays 565/565).
- **Item 6 nodeids**: pytest `FAILED/ERROR` lines first (exact nodeids), junit
  `classname::name` fallback in `run_suite`, capped at 12 (`RED_TAIL`). Reverse cost: one
  helper + two prints.
- **Item 5**: pop `MAKELEVEL` in `stage_env()` (root cause) *and* `--no-print-directory`
  in the three test make calls (defence when pytest runs under a make parent directly).
- **Walls**: `make walls-refresh` (via `rederive.py`) re-read sabotage (160.0 s, 47/47
  BITE) and parameter-proofs (60.6 s, 17/17) at 33410bbbc because my edits to
  `verify_commit.py` and `escapes.py` moved their digests; parity and scenarios kept
  their shas.

## 4. Dead ends, with their price

- Believed a local clone of the worktree would lack `4db013a4`: it copied all objects.
  2 commands + one `git gc --prune=now` before the 47 == 46 red appeared.
- Skip in `test_verify_commit.py`: 3 commands (edit, test, commit) and one commit
  (c40902bbe) before `check_sizes --changed` named 473/471; replaced, not pushed to the
  ceiling.
- `timeout` is absent on macOS (HEAD.md warned): one failed command, then plain runs.
- First `static_delta` after the fallback: `verify_commit.py` 568/565 and ruff-format
  wanted the single-line `ran = run(...)`; docstring reworded to keep 565/565 (no ceiling
  raised, no code compressed).

## 5. What I could not find

The Linux paths themselves: GNU `stat -Lc%s` on a real `/dev/fd/8` symlink was never
executed here (macOS `/dev/fd/8` is not a symlink and BSD `stat -f%z` answers first), and
GNU make 4.3's automatic `Entering directory` for `MAKELEVEL>0` was not executed here
(macOS is GNU make 3.81; the banner only appears with `MAKEFLAGS=w MAKELEVEL=1`). Both
have local, stated proxies (a PATH `stat` shim; `MAKEFLAGS=w MAKELEVEL=1`). A tool that
would let me settle both in one command: `make explain ARGS=platform-matrix` naming
which of the two make versions the runner has.
Also unexplained and not mine: `harness/tests/test_product_facts.py::test_the_product_fact_count_only_falls`
fails on a fresh clone of the base (`harness/bin/tdt_test_visibility` 96→99 facts, no diff
in `harness/bin/` between 90565a148 and this lane), and `evidence/reds.jsonl` carries an
expired `capacity-module-missing` acceptance.

## 6. Where I waited

- `make verify-changed BASE=90565a148`: 201.1 s (549 tests, 33 files selected) — two runs
  (the first output was cut; re-ran with a log file).
- `rederive.py` walls-refresh: sabotage 160.0 s + parameter-proofs 60.6 s = ~221 s, and a
  second sabotage re-read at 110.7 s at e58e992bc because `evidence/projection/census.json` is
  one of sabotage's 37 inputs (the worklog's tip-audit mention moved the census).
- `pytest scripts/tests/test_tip_audit.py … test_escapes.py`: 121 s (dirty-tree reds
  before the refresh).
- `pytest scripts/tests/test_view.py test_view_failures.py test_escapes.py test_tip_stamps.py test_projection_census.py`: 120 s.

## 7. What I would delete, and what I would keep

Delete: the hard `git coworktree` dependency in `verify_commit.prepare_tree` (done —
plain `git worktree add` fallback). Keep: the wall certificate + `rederive.py` loop — it
caught the census, report and §3 doc drift I would otherwise have shipped red; the cost
is the two wall reads I had to pay after editing `escapes.py`.

## 8. What I would tell the next lane, in three lines

1. `scripts/escapes.py` (700/700), `scripts/tip_audit.py` (613/613), `scripts/verify_commit.py`
   (565/565), `scripts/tests/test_tool_inventory.py` (171/171) and `test_verify_commit.py`
   (471/471) are at 100 % budget — an added line reds `check_sizes --changed`.
2. Simulate a fresh clone with `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.abbrev GIT_CONFIG_VALUE_0=8`
   (not `git config`, which writes the shared `.git/config`); prune a clone with
   `git reflog expire --expire=now --all && git gc --prune=now`.
3. Editing `scripts/escapes.py` or `scripts/verify_commit.py` re-stales the parameter-proofs
   or sabotage wall: commit, then `python scripts/rederive.py` (clean tree) re-reads it.

## 9. Honest numbers

- Time saved by fixing the fresh-clone reds: whole CI verify run no longer red on 6 code/test
  defects — **evidenced** (each has a red→green command in the LOG), minutes per run
  **unevidenced**.
- `make verify-changed` selection: 33 of 823 files, 548 passed / 1 skipped, 201.1 s —
  **evidenced** (run 20261217T080124-31da85f0be).
- wall re-reads wasted by editing escapes.py/verify_commit.py without checking wall inputs
  first: ~221 s **evidenced** (rederive output: 160.0 + 60.6 s).
- `make cost` could not price the run (no lake in this worktree, exit 2) — **evidenced**.

## 10. Tools I did not use, and why

- `make find` — not_used: ran once (`TERM=tip-audit`, 0 concept matches); the brief named every file.
- `make explain` — not_used: read `ARGS=tip-audit`'s page; each fix's contract was in the file's own docstring.
- `make cost` — blocked (exit 2: no lake at `/private/tmp/wt-cgc/.cache/tdt-visibility/memory.jsonl`).
- `make verdict` — blocked (exit 2 UNKNOWN: no run in the lake at this sha; `verify-changed` printed its own cap).
- `make lanes` — not_used: read-only `make lanes` (0 live, 3 stale claims); no `CLAIM` written because `claims.jsonl` is tracked and no other lane claimed these files.
