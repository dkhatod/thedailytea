# lane/nightly-coverage-red — the 19 backend reds behind `NIGHTLY_COVERAGE_RC: 1`

**Where it started:** `origin/land/final5` = `7d95332c6` (branch has moved past the run's
`5cb7626ec`). Worktree `/tmp/wt-cov`.

## What the red was (measured)

The workflow was not the cause: the `coverage` job captured `coverage_rc=1` from
`observe run nightly-coverage -- uv run pytest backend/tests -q -m "not slow" -n auto --dist
loadfile -p no:randomly` and the final gate surfaced it. The runner's console log has only the
observer counts (`failed: 19, passed: 5080, skipped: 228, xfail: 4`) and the first failure
(`test_curated_tokens.py:384`). The 19 nodeids came from the run's uploaded artifact
(`nightly-coverage-49819398551-1`, `runs/20261216T142614-fd3fcb4e82/events.jsonl`):
`kind=outcome`, `payload.outcome not in (passed, skipped, xfail)`.

Reproduced **exactly** at `7d95332c6` on a clean lane worktree — same five files, `5 failed, 14
errors` = the same 19 nodeids:

```
perl -e 'alarm 300; exec @ARGV' env TEST_DATABASE_URL=postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea_test \
  uv run pytest backend/tests/test_composition_dead_names.py backend/tests/test_curated_tokens.py \
  backend/tests/test_reason_coverage.py backend/tests/test_curated_dev_skeleton.py \
  backend/tests/test_curated_more_title_handles.py -q -p no:randomly
# before: 5 failed, 29 passed, 14 errors in 11.47s
```

`74379721d` (nightly-reds) fixed runner env only (`dailytea_test`, rg, fetch-depth) and did not
touch these; none is an env gap. All five are red on the tree.

## The five causes and the fix (one commit)

| test(s) | first bad commit | cause | fix |
|---|---|---|---|
| `test_composition_dead_names.py` (14 errors) | `ce039d487` (14 Dec) | `scripts/check_dead_names.py` did `from found_nothing import ...` at module scope; the test loads the script **by path** and `scripts/` is not on `sys.path` → `ModuleNotFoundError: No module named 'found_nothing'` on every test's module fixture | `main()` now puts `ROOT` on `sys.path` and imports `scripts.found_nothing` (the package `scripts`), leaving the sweep module import-free as its docstring says. Net line count 528 ≤ 529 (`_is_final` folded to one return; no ceiling raised). |
| `test_reason_coverage.py` (2) | `a7b8369b4` (14 Dec) | the allowlist still named `cover.opening_index` / `cover.opening_index_absent` after `a7b8369b4` deleted both codes (`cover_promise.py`); a ghost row is both "covered now" and "not a code" | deleted the two rows (`test_the_allowlist_is_live`, `test_the_scan_measures_something`). |
| `test_curated_tokens.py` (1) | `2ac984288` (14 Dec) | `PENDING_WIRING = {"longread-standfirst": "craft3"}` was stale: the type front wired `longread-standfirst` into `cover-opening-text` (ADR-0115 am.01); the test fails the moment a block prints it | replaced the pending row with `WIRED = {"longread-standfirst": "cover-opening-text"}` and the test asserts the role is on the sheet **and printed by that block** (505 ≤ 507 lines). |
| `test_curated_dev_skeleton.py` (1) | `41f3e1158` (14 Dec) | `kind` and `block_index` were added to the plan's text lines; the committed `frontend/src/lib/curated/fixtures/lead.json` was not regenerated (block_index 3/11, kind `quote`/`heading` for `d-reading-r1`) | `uv run python -m app.curated.dev.skeleton` (the generator the test's own docstring names); drift diff 20 lines. |
| `test_curated_more_title_handles.py` (1) | `89228556e` (13 Dec) | the oracle used `_busy_plan(per_source=3, sources=2)`; since that commit a six-item single-desk paper is More-less (leftovers print on the desk's rundown page), so there is no `more:desk:` group at all — all 6 items still print | use `_busy_plan()`'s overflowing day (7×6): 20 `more:desk:news` title handles carry their `item_id` (same 19-line file). |

Red-first: every row above names the red nodeids measured before the change and the first bad
commit found by `git bisect run pytest <node> -q -p no:randomly` in a detached worktree
(`981fb02c1` good for all; `ce039d487`, `a7b8369b4`, `2ac984288`, `41f3e1158`, `89228556e` first bad).
After the fixes the same five files run `48 passed in 23.10s`, and the 14 dead-name tests would
error again if the sibling import moved back to module scope.

## Docs updated in the same commit

- `docs/adr/0107-one-token-sheet-is-the-house-style.md` — the "long read's standfirst … no block
  prints it yet; `PENDING_WIRING`" bullet was false; now names ADR-0115 am.01 and the `WIRED` pin.
- `docs/composition-engine-gaps.md` GAP-09 — added the 16 Dec re-measure (`19 failed, 5080 passed,
  228 skipped, 4 xfailed`) and the five causes/fixes; it is the page that owns "the red tests on
  this tip".

## Recon that paid / did not

- Paid: `gh run view 49819398551 --log` (capped 120 s, 1.4 MB saved to
  `harness-local/agent-workflow/evidence/logs/nightly-49819398551.log`) and
  `gh run download 49819398551 -n nightly-coverage-49819398551-1` — the console has counts only;
  the artifact's `events.jsonl` has the nodeids. `git bisect run` attributed all five in ~2 min.
- Paid: `docs/composition-engine-gaps.md` GAP-09 already documented the Dec 7 class (stale oracles);
  these five are the same class where a later landed commit moved the tree without updating the
  oracle.
- Did not pay: listing `harness-local/agent-workflow/scratch` for `49819398551` — no captured nightly
  log there; `harness-local/agent-workflow/records` is worklogs/reports/studies only.
- Brief named `make check BASE=` — **no such target** on this tree (`make: *** No rule to make
  target 'check'`); used `make verify-changed BASE=origin/land/final5` and the owning tests.

## What I could not measure

- Did not re-dispatch the nightly on GitHub (owner spending; no workflow change to prove).
- Did not run the full backend suite (`5331` nodes / ~10 min at CI); the CI observation already
  names all 19 failures and the five owning files reproduce them exactly. Remaining suite greenness
  on the full tree is unmeasured here beyond `verify-changed` and the five files.
- `scripts/check_dead_names.py` has no CLI test of the empty-table sentence in the backend suite;
  checked by hand (`uv run python scripts/check_dead_names.py` → `found nothing (searched dead names
  in backend/app/composition, at 7d95332c6)` exit 0).

## Three lines for the next lane

1. The nightly coverage red is the backend suite's own verdict; when its console says only
   `failed: 19`, download the `nightly-coverage-<run_id>-<attempt>` artifact and read
   `runs/*/events.jsonl` (`kind=outcome`) — stdout does not print the nodeids.
2. These five reds break the same way on any runner AND locally; PR `verify.yml` runs
   `pytest backend/tests harness/tests -x -q -m "not slow"`, so a red on `land/final5` means the
   PR-side suite did not run on the merge tree — check that when a nightly turns red with tree reds.
3. Scripts loaded by path in backend tests must not import siblings at module scope without putting
   `ROOT` (or `scripts/`) on `sys.path`; house patterns are `scripts/check_doc_citations.py` and
   `scripts/repo_search.py` (`from scripts.<sibling> import …`).

**Estimates (tagged):** run cost of the failing five files 11.5 s (`evidenced`); CI run 620 s for
5331 nodes (`evidenced`, run summary `wall_ms`); full backend suite locally would be ~10 min
(`evidenced` from the CI summary, not rerun).

## Checks (run on the final tree)

- Owning files (5): `perl -e 'alarm 300; exec @ARGV' env TEST_DATABASE_URL=postgresql+psycopg://
dailytea:dailytea@localhost:5432/dailytea_test uv run pytest backend/tests/test_composition_dead_names.py
backend/tests/test_curated_tokens.py backend/tests/test_reason_coverage.py
backend/tests/test_curated_dev_skeleton.py backend/tests/test_curated_more_title_handles.py -q -p
no:randomly` → `48 passed in 23.10s` (was `5 failed, 14 errors` = the 19 CI nodeids).
- `make verify-changed BASE=origin/land/final5` → green at `4701e1e22` · static 10.2 s + tests
  21.1 s = 33.0 s, re-run at `222b0028f` 34.2 s · selected 5 test file(s), `32 passed, 0 failed` ·
  `0 over budget, 0 over ceiling`; the changed
  code files print their headroom: test_curated_tokens 505/507, test_reason_coverage 666/700,
  scripts/check_dead_names 528/529.
- `uv run ruff check` + `ruff format --check` on the four changed Python files → clean.
- `uv run python scripts/check_doc_headings.py` → exit 0; `scripts/check_doc_citations.py` → exit 0.
- `uv run pytest scripts/tests/test_projection_census.py` → red after the new worklog/doc change
  (`orphan_lines` -1 from `check_dead_names.py` 529→528, and `tip-audit` consumers 52→53 because
  this worklog names the tool); `uv run python scripts/rederive.py` re-derived
  `evidence/projection/census.json` (94 in universe; EXPECTED 168 unchanged; reachable counts
  unchanged), `docs/projection-layer-design.md` §3/§6 followed (line 180: 529→528; row: 52→53,
  15→16; sum: 260→261), and `test_projection_census.py` + `harness/devx/tests/test_worklog_lint.py`
  run `49 passed`.
- `make tip-audit ARGS=--require-tip`: first at `4701e1e22` → 65/66 · `scenarios` STALE (4 of 125
  inputs changed — the four test files this lane edited) → `make walls-refresh` re-read scenarios
  (`49 cases · 4.3 s`) → at `248a423dc` `65/65 check(s) pass · 0 red · 0 of 4 wall(s) STALE`.
  `scripts/tip_stamps.json` updated in its own `chore(tip)` commit (the lander convention; the
  recorded sha names the commit whose tree was read).
- `make verify-docs BASE=origin/land/final5` → **exit 2 on pre-existing findings only**: the
  `harness.py scrub` step lists 4 personal-identifier lines in `evidence/worklogs/lanes/arm-b1.md`,
  `scripts-roles.md`, `test-value-queue.md` and `scripts/tests/test_arm_trace.py` (all present at
  `7d95332c6`, not touched by this lane); `doc-freshness` prints `docs/postgres-architecture.md:
  STALE` (also pre-existing). None names this lane's files; the doc-harness seam check reported no
  seam touches.
- `make check` does not exist (`make: *** No rule to make target 'check'`), so not run; brief
  replaced with `make verify-changed BASE=origin/land/final5`.
- Skipped: full `backend/tests` (~5331 nodes, ~10 min) and a GitHub `workflow_dispatch` re-run of
  the nightly (owner spending, and no workflow file changed).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T12:39:18-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "perl -e 'alarm 300; exec @ARGV' env TEST_DATABASE_URL=postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea_test uv run pytest backend/tests/test_composition_dead_names.py backend/tests/test_curated_tokens.py backend/tests/test_reason_coverage.py backend/tests/test_curated_dev_skeleton.py backend/tests/test_curated_more_title_handles.py -q -p no:randomly", "why": "reproduced exactly at 7d95332c6: 5 failed, 29 passed, 14 errors = the same 19 nodeids"}
```
