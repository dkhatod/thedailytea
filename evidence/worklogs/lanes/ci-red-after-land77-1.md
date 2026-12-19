# ci-red-after-land77-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T17:07:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "gh run view 50339049183 --log/--log-failed", "exit": 0, "why": "read CI reds at 8b4a44baa"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-red-after-land77-1 /tmp/wt-cr77 origin/land/final5", "exit": 0, "why": "lane worktree at 8b4a44baa"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check + format --check scripts/tests/test_skip_guard.py; uv run pytest scripts/tests/test_skip_guard.py scripts/tests/test_static_changed.py -q -p no:randomly", "exit": 0, "why": "E501 fix green, 29 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 3b048f13b (clean 8b4a44baa clone)", "exit": 1, "why": "before: ruff 1 introduced scripts/tests/test_skip_guard.py|E501"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 3b048f13b (after E501 fix)", "exit": 0, "why": "PASS new 0 pre-existing 10"}
{"t": null, "stamp": "none", "cmd": "make land-suite CI-like fresh clone 4 workers (8b4a44baa)", "exit": 0, "why": "green 2407 passed/10 skipped 545.0 s"}
{"t": null, "stamp": "none", "cmd": "make land-suite CI-like fresh clone 2 workers (8b4a44baa)", "exit": 0, "why": "green 2407 passed/10 skipped 963.7 s"}
{"t": null, "stamp": "none", "cmd": "80 CPU hogs + nice 19 uv run pytest scripts/tests/test_receipt_lane.py -k queued_run", "exit": 1, "why": "before fix: wait_s 0 < 2"}
{"t": null, "stamp": "none", "cmd": "120 CPU hogs + nice 19 uv run pytest scripts/tests/test_receipt_lane.py -k refused_run (at 2ab395b45)", "exit": 1, "why": "before fix: assert 0 == 75"}
{"t": null, "stamp": "none", "cmd": "120 CPU hogs + nice 19 uv run pytest scripts/tests/test_receipt_lane.py -k 'queued_run or refused_run' (fixed)", "exit": 0, "why": "after fix: 2 passed in 40.10 s"}
{"t": null, "stamp": "none", "cmd": "make land-suite CI-like fresh clone (intermediate 2ab395b45)", "exit": 1, "why": "9 failed: stale derived context-map/report/stamps + pyrefly missing-attribute before refresh"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (three rounds at fixed points)", "exit": 0, "why": "report refreshed; scenarios 49 and parity 77 re-read at 289c198d4; then 0 walls stale"}
{"t": null, "stamp": "none", "cmd": "make land-suite CI-like fresh clone 4 workers (fixed tree 43430e171)", "exit": 0, "why": "green 2406 passed/11 skipped 684.0 s (test_view clean baseline skipped: lander receipt stale at lane tree)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 0, "why": "green: 2 files, 21 passed 84.9 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8b4a44baa", "exit": 0, "why": "PASS new 0 pre-existing 10"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=8b4a44baa", "exit": 0, "why": "green for 2 files"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 8b4a44baa --quiet", "exit": 0, "why": "0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "91/92: only lander suite receipt stale at this tree; 0 of 4 walls STALE"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "own worklog green"}
```

**Wall clock:** 2026-12-18T17:07Z → 2026-12-18T19:35Z (~148 min)   **Commands:** 22 logged · **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa   **Tip at end:** the final commit of lane/ci-red-after-land77-1 (HEAD; the report names the sha)   **Files touched:** 2 test files + worklog + STATE + derived report/stamps/context-map

## 1. Where I started, and why there
I started at the CI logs for `8b4a44baa` (push run 50339049183): `static delta exit 1` named one introduced ruff
finding (`scripts/tests/test_skip_guard.py|E501`, line 105 — 105 chars, landed by
`verify-changed-skip-blind-1-pass2`), and land-suite failed with `pytest exit 1: observer: 2 receipt(s) folded
into the lake`. **The brief's claim of "2 failed" is not in that log**: `observer: 2 receipt(s) folded into the
lake` is the observer's auto-ingest line (two guard receipts written during any suite run — a green fresh-clone
run of ours writes the same two), and `land_check._summary("parity")` fell back to it because the observer
captures pytest stdout in its run dir and writes junit to `.cache/tdt-visibility/runs/<id>/native/pytest.xml`,
not the `.cache/land_suite_junit.xml` land_check looks for. That fallback also means the CI log named no
failing nodeids.

## 2. The recon that paid, and the recon that did not
- **Paid:** `git show efa9139ce` showed the exact 105-char line introduced by the f-string placeholder fix; the fix
  is a comment moved above `parts.append` (marked `# why: … · scripts/tests` because check_comments requires
  new comments marked) plus a refreshed `evidence/context-map.json`.
- **Paid:** two fresh-clone CI-like `make land-suite` runs at `8b4a44baa` (4 workers: 2407 passed/10 skipped in
  545.0 s; 2 workers: same counts in 963.7 s; CI=true, branch `land/final5`, empty HOME, closed-port
  TEST_DATABASE_URL) were both green on this Mac — the CI red is load-dependent, not a deterministic fresh-clone
  environment difference. (CI took 702 s, so its slower vCPU was the difference.)
- **Paid:** `git log -S "time.sleep(30)"` on `test_receipt_lane.py`: `d2c28fb3b` widened the refused-run
  holder to 30 s for CI load, and the land-77 merge reverted it to 6 s; `f8bc980d1` had earlier widened the
  wait_s policy to 2 s. Both holder tests still used fixed sleeps as their only synchronisation.
- **Paid:** under 80/120 CPU hogs + nice 19 the two holder tests fail at the tip: queued test read `wait_s 0` (< 2),
  refused test asserted `0 == 75` (holder released before the guard refused). After the marker handshake both
  pass under the same load.
- **Paid:** an intermediate after-fix fresh clone at `2ab395b45` failed 9 tests (context-map, report, wall
  stamps, tip-audit, static_delta_base_env) because that intermediate commit predated the context-map/report/stamp
  refresh and the pyrefly type fix — a clean reminder that derived files are committed last at a fixed point.
- **Did not pay:** scanning for Linux-only tool differences (dash, GNU make 4.3 banners, ripgrep version, git
  version) — fresh-clone runs were green, and the wall-refresh safety file (11 tests) stayed green for 100.85 s
  under the same 80-hog load; no further failure reproduced.

## 3. Decisions, and what decided them
- **Wrap the comment rather than the ternary expression** — moves the reason above `parts.append`, keeps code
  identical, costs one context-map refresh (reversible in one edit).
- **Mark the moved comment `# why: … · scripts/tests`** — `check_comments --changed` redded an unmarked comment;
  the marker is the rule, not a waiver.
- **Replace both holder sleeps with a waiter-marker handshake** — the holder holds the one slot until the
  caller sees a new `waiting-*.json` in `tmp_path/.capacity` (the guard's own `reserve()` marker) plus 2.3 s
  for a whole-second `wait_s` of 2, or until killed in `finally` for the refused test. Rejected: restoring 30 s
  only — it hides the refused race but leaves the queued test's 2.5 s window untouched.
- **Type the holder as `subprocess.Popen[str]`** — pyrefly flagged `object` at `holder.kill()/wait()`; the
  annotation is the honest contract, not a suppression.
- **No land_check.py edit** — land_check is near its 700-line ceiling and the brief scopes this lane to the E501
  and the failing tests; the missing red nodeids are recorded as a finding below for the owner.

## 4. Dead ends, with their price
- Believing "no TEST_DATABASE_URL in CI": the workflow exports TEST_DATABASE_URL at workflow level; land-suite
  has no Postgres service, so it is set-but-refused. Emulated with a closed port (59999) so local Postgres on
  5432 could not answer. Cost ~5 min to read the env block carefully.
- Blaming LAND_SUITE_WORKERS=4 in the first 4-worker emulation: the width test monkeypatches TDTOBS_PROFILE but
  not LAND_SUITE_WORKERS, so our emulation env itself made it red; fixed by using
  PYTEST_XDIST_AUTO_NUM_WORKERS instead. Cost one 9-minute suite run, and it proved the width test depends on
  ambient LAND_SUITE_WORKERS (not a CI failure; CI does not set it).
- Searching the CI log for FAILED lines: none exist — observer hides the child log and land_check's junit path
  does not match the observer's native/pytest.xml. Cost ~10 min; the fallback summary line was the tell.
- Treating `2ab395b45` as an after-fix fresh-clone tip before committing the context-map/report/stamps and the
  pyrefly type fix: cost one 8.5-minute suite run that failed 9 derived-file tests, and the lesson that added
  context-map/rederive rounds at fixed points.

## 5. What I could not find
The exact two test nodeids CI failed at 8b4a44baa: the run log prints neither counts nor nodeids (see §1), the
observer run dir is not uploaded, and the CI-specific load was not reproducible deterministically on this Mac
(both 4- and 2-worker fresh-clone runs green). Reproduction under CPU saturation names both holder tests and
reproduces both failure modes; I fixed those. A next instrument should have land_check print the observer's
failing nodeids from its run dir or summary so the CI log names them.

## 6. Where I waited
- Fresh-clone 4-worker land-suite: 545.0 s (green, 8b4a44baa).
- Fresh-clone 2-worker land-suite: 963.7 s (green, 8b4a44baa).
- Intermediate after-fix fresh-clone: 514.6 s (red, 9 derived-file failures at 2ab395b45).
- Final after-fix fresh-clone 4-worker at 43430e171: 684.0 s (green, 2406 passed/11 skipped).
- Load reproductions: 8–40 s each under 80–120 CPU hogs (bounded, killed in the same command).

## 7. What I would delete, and what I would keep
- **Delete:** the fixed sleep in any capacity holder test — a wall-clock guess as a lock guard is the flake.
- **Keep:** the observer's auto-ingest receipts line — it is honest evidence of guard rows folded into the lake;
  just never let it be the summary line that stands in for pytest counts.

## 8. What I would tell the next lane, in three lines
- CI's land-suite red summary can be the observer's auto-ingest line, not test counts; read the observer's
  `.cache/tdt-visibility/runs/<id>/native/pytest.xml` if you need nodeids, and know that the CI log does not carry it.
- A fresh-clone suite green on this Mac does not rule out a load flake: reproduce timing tests under CPU hogs
  (80–120 busy loops + nice 19) before blaming the environment.
- Run `rederive.py` and `context_map.py --write` AFTER committing new docs/worklogs and test edits, commit the
  derived files together, and re-run until every check says unchanged; scenarios and parity hashes test files.

## 9. Honest numbers
- E501 static delta: 1 introduced → 0 introduced; pre-existing 10 both sides (**evidenced**, static_delta logs).
- Holder regression: 30 s fix in d2c28fb3b reverted to 6 s in the land-77 merge (**evidenced**, git diff).
- Load proof: queued test wait_s 0 before / passes after; refused test 0 == 75 before / passes after under the
  same 120 hogs + nice 19 (**evidenced**, logs in harness-local/agent-workflow/evidence/ci-red-after-land77-1/).
- Fresh-clone CI-like on this Mac at 8b4a44baa: green 2407 passed/10 skipped 545.0 s (4 workers) and 963.7 s
  (2 workers); after fix at 43430e171: green 2406 passed/11 skipped 684.0 s (**evidenced**). CI red is
  load-dependent — estimated 2 timing windows, **evidenced** by reproduction.

## 10. Tools I did not use, and why
- `make find` — `not_used`: the brief named the failing line and test file; `git show efa9139ce` was direct.
- `make explain` — `not_used`: the gate command and its exit codes were in the brief and scripts/land_check.py.
- `make cost` — `not_used`: the runs were the owner's fresh-clone land-suite proofs and bounded pytest selections.
- `make verdict` — `not_used`: no pre-existing red needed attribution; static_delta vs 3b048f13b/8b4a44baa did it.
- `make lanes` — `not_used`: one lane in one worktree, no shared-file ownership question.
