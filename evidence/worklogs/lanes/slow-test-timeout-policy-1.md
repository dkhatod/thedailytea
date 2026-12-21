# slow-test-timeout-policy-1 — work log

**Wall clock:** 2026-12-19T05:31:09-05:00 → 2026-12-19T06:32:52-05:00 (~61 min)   **Commands:** see LOG   **Guarded seconds:** unknown
**Tip at start:** 746ebe584   **Tip at end:** (see final commit)   **Files touched:** conftest.py, backend/tests/test_hang_guard.py, docs/testing-and-deployment.md, docs/testing-visibility.md, docs/decisions.md, docs/harness/LANDING.md, scripts/sabotage_catalogue_gates.py, derived scripts_inventory/tip_stamps/context-map, STATE.md, worklog

## LOG

```jsonl
{"t": "2026-12-19T05:31:09-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/slow-test-timeout-policy-1 /tmp/wt-slow1 origin/land/final5", "exit": 0, "why": "lane worktree at 746ebe584"}
{"t": null, "stamp": "none", "cmd": "read HEAD.md, reviews/curated-order-independence-1.json followup 3, audit, conftest.py, pyproject.toml, verify_changed.py, Makefile tests", "exit": 0, "why": "recon: 300 s pytest-timeout default vs slow marker and 600 s memguard"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_hang_guard.py -q", "exit": 1, "why": "red-first: 3 failed (slow 2.2 s under -o timeout=1, -n 2 loadfile, absent SLOW_TIMEOUT_S), 4 passed"}
{"t": null, "stamp": "none", "cmd": "git commit wip(lane): red tests", "exit": 0, "why": "b4454b904 red tests committed before implementation"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_hang_guard.py -q (after conftest marker in collection hook)", "exit": 0, "why": "7 passed in 13.13 s"}
{"t": null, "stamp": "none", "cmd": "mutation: remove slow marker loop -> uv run pytest backend/tests/test_hang_guard.py -q", "exit": 1, "why": "2 policy tests fail (slow single and -n 2 loadfile); restored -> 7 passed"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py\" EXTRA=\"-o timeout=1\"", "exit": 2, "why": "dead end: 1 s default kills the probe tests' own subprocess bodies (exit 3 INTERNALERROR)"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\".cache/gate-proof/test_slow_probe.py .cache/gate-proof/test_fast_probe.py\" EXTRA=\"-o timeout=1\"", "exit": 0, "why": "gate proxy: 2 passed in 2.83 s, 2 files -n 2 loadfile, 4 s guarded"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\".cache/gate-proof/test_unmarked_probe.py .cache/gate-proof/test_fast_probe.py\" EXTRA=\"-o timeout=1\"", "exit": 1, "why": "non-slow guard bites: unmarked sleeper fails, 1 passed 9 failed in 15 s"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py\"", "exit": 0, "why": "owning tests: 22 passed, 40 s, peak 243 MB"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=746ebe584", "exit": 2, "why": "first failure: new subprocess.run in test exceeded backend raw-runner pin; fixed by reusing _run; context-map stale pending rederive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 746ebe584", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check conftest.py backend/tests/test_hang_guard.py && uv run ruff format --check ...", "exit": 0, "why": "lint and format green"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=746ebe584; static_delta; check_sizes; seam; check_comments", "exit": 0, "why": "static gate green for 2 changed python files; delta PASS; sizes 0 over; seam 0; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip (first run)", "exit": 1, "why": "2 reds: lander suite receipt plus context-map-check anchor INEFFECTIVE (doc verified date moved 18 -> 19)"}
{"t": null, "stamp": "none", "cmd": "update sabotage_catalogue_gates.py context-map-check anchor 2026-12-19 -> 2026-12-18; sabotage.py --only context-map-check", "exit": 0, "why": "row bites: red context-map STALE 11.38 s, green verify-static-changed 19.99 s; 74 guards with mutation"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py; make walls-refresh", "exit": 0, "why": "at cd5052122: pins match; stale walls re-read — parameter-proofs 17/17 green 127.8 s, scenarios 49 green 15.2 s, sabotage red 351.4 s (context-map-check anchor INEFFECTIVE after doc verified date moved 18 -> 19); stamped 601693972"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "at 0f14596aa: second pre-fix sabotage re-read red 261.1 s (same anchor); stamped e319f190c"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "at 7b19fff4b after anchor fix: sabotage green 74/74 guards bit 289.1 s; stamped 3e4e87bf6"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "at cb02dd627 final worklog tree: scenarios 49 re-read green 10.3 s; stamped 32f8bc849"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip (final)", "exit": 1, "why": "96/97 checks pass; only suite green receipt stale (lander-owned); 0 of 4 walls STALE"}
```

## 1. Where I started, and why there
Started at the brief and root `conftest.py` rather than `verify_changed.py`: the brief's measured 334–566 s corpus node
against pyproject `timeout = 300` is a policy conflict owned where the `slow` marker already lives. Read
`reviews/curated-order-independence-1.json` followup 3 and the audit timeout note, which confirmed `slow` exempted
only SIGALRM and `-o timeout=5/8` killed the node even under `-n 2 --dist loadfile`. Checked land/land-79's 522-file
diff first to keep our edits out of `verify_changed.py`/`land_check.py`/`land_rows.py`.

## 2. The recon that paid, and the recon that did not
- Paid: `grep -rn "pytest_collection_modifyitems" conftest.py` found the **second** definition at line 400 (quarantine
  hook) shadowing the one added at 247; merging the slow marker loop into the existing hook fixed the red.
- Paid: `pyproject.toml` `timeout_func_only = true` + `timeout = 300` are the shipped non-slow deadline; pytest-timeout
  marker (`item.add_marker(pytest.mark.timeout(...))`) wins over `-o timeout`, which is exactly the proof hook the brief
  asked for, while leaving unmarked items at the ini default.
- Paid: the raw-runner test pin in `harness/tests/test_primitive_duplication.py` counts `subprocess.run` sites outside
  `scripts/`: a second helper in the test file raised backend by 1; reusing `_run` with an `extra` dict kept the pin flat.
- Did not pay: applying `EXTRA="-o timeout=1"` to whole owning test files kills their own subprocess bodies (exit 3
  INTERNALERROR); the proxy must be a pure probe selection.

## 3. Decisions, and what decided them
- **Policy:** slow-marked items get a 900 s `pytest-timeout` body deadline; unmarked keep 300 s. Reason: 566.19 s worst
  measured × 1.59, below the 1200 s owner-tests cap; a disabled deadline would have made a stuck slow test wait for the
  outer CI/job bound. Reversible in one constant + one predicate.
- **One owner:** `_is_slow` in root `conftest.py` is the single predicate used by the SIGALRM exemption and the
  pytest-timeout marker; the session line now names both deadlines. `--timeout=0`/CLI overrides apply to unmarked
  items, slow marker wins — documented in `docs/testing-and-deployment.md`.
- **Outer bounds unchanged:** `Makefile` `TIMEOUT 600`, `land_check` 1200 s, `land-suite` 3600 s child, CI 35/40 min
  stay as ruled; a slow selection under `make tests` still hits the 600 s memguard if a host pushes past it.
- **Docs:** testing-and-deployment owns the policy and measured numbers; testing-visibility sentence corrected;
  LANDING gets the precheck consequence; decisions.md gets a **Provisional** dated entry (no invented owner ruling).

## 4. Dead ends, with their price
- Defining `pytest_collection_modifyitems` twice in root `conftest.py`: Python kept the second (quarantine) definition,
  so the marker never ran and `-n 2` restarted crashed workers gw2..gw9 (~15 s to see). Fixed by adding the loop to the
  existing hook.
- Adding `# why:` line to `pyproject.toml` moved the file and made `docs/review-rubric.md` STALE via doc-freshness; cost
  one verify-static-changed cycle. Reverted the comment (policy stays in docs), restoring freshness.
- Trying to prove the policy with `make tests ... EXTRA="-o timeout=1"` on whole test files: the tests' own subprocesses
  exceed the 1 s body deadline; 6 s wasted. Used a two-file ignored probe selection instead.
- Moving `docs/testing-and-deployment.md`'s `verified:` date 18 → 19 silently broke sabotage row `context-map-check`, whose
  anchor was the literal old date; tip_audit caught it as INEFFECTIVE (two pre-fix red wall re-reads: 351.4 s at
  cd5052122 and 261.1 s at 0f14596aa). Updated the row's find/replace to 19 → 18; single row then bit in 31.5 s
  and the full wall went 74/74 green at 7b19fff4b (289.1 s, certificate).

## 5. What I could not find
No measured runtime for the 566 s slow node on this host this lane: the corpus was present but the brief says not to burn
the full 566 s unless needed, so I relied on 334.1 s / 433.72 s / 504.81 s / 566.19 s from the audit and reviews plus the
bounded proxy. A tool that prints the live p95 for the selected node from the lake before a gate run would have made
that a one-line check rather than a judgement call.

## 6. Where I waited
No waits ≥ 30 s except the 3-file owning `make tests` run at 40 s (xdist startup + visibility probes); all other bounded
runs completed in 4–23 s. The 2.2 s sleeps are the probes' own deliberate work.

## 7. What I would delete, and what I would keep
Delete the 300 s literal from the session line by reading the effective ini timeout (already done via `getini`); keep
the `# why:` marker on `SLOW_TIMEOUT_S` because it names the 566 s measurement and the 1200 s owner cap a future
reader would otherwise have to re-derive.

## 8. What I would tell the next lane, in three lines
Root `conftest.py` is loaded by every probe under `.cache`, and only the **last** definition of a hook name wins —
merge into the existing `pytest_collection_modifyitems` rather than adding a second. Reuse one `subprocess.run`
call site in tests or the raw-runner pin reds. Prove timeout policy with a pure slow-marked probe file under
`make tests EXTRA="-o timeout=1"`, never on test files whose tests spawn subprocesses.

## 9. Honest numbers
- Measured inputs (evidenced in brief/reviews/audit): order test 334.1 s audit, 433.72 s lane, 504.81 s pre-patch,
  566.19 s reviewer under load; `test_curated_video_credit` 220.7 s; 900 s = 1.59 × 566.19 s.
- Red-first: 3 failed, 4 passed in 23.42 s before implementation — evidenced in this lane.
- Owning tests: 22 passed in 40 s (3 files via `make tests`), 243 MB peak — evidenced.
- Gate proxy: 2 passed in 2.83 s (4 s guarded, `-n 2 --dist loadfile`, `-o timeout=1`); unmarked sleeper exits 1
  (1 passed 9 failed, 15 s) — evidenced in this lane. Full 566 s node not run (unevidenced saving ~360 s).
- Mutation: removing marker loop fails 2 policy tests; restored 7 passed in 13.13 s — evidenced.
- Wall refresh provenance (certificates in `scripts/tip_stamps.json` history): at cd5052122 parameter-proofs 17/17
  green 127.8 s, scenarios 49 green 15.2 s, sabotage red 351.4 s (commit 601693972); at 0f14596aa sabotage red
  261.1 s (e319f190c); at 7b19fff4b sabotage green 74/74 289.1 s (3e4e87bf6); at cb02dd627 scenarios green 10.3 s
  (32f8bc849).
- Sabotage wall after anchor fix: 74/74 guards bit, 289.1 s, green at 7b19fff4b — evidenced in certificate 3e4e87bf6.
- tip_audit --require-tip: 96/97 checks pass; only the lander suite receipt is stale; 0 of 4 walls STALE at 3e4e87bf6 — evidenced.
- Comments: 0 unmarked added since 746ebe584; ruff check/format green on changed python.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make cost` — not_needed (the measured bounds were already in the brief/reviews; gate proxy gave its own 4 s receipt)
- `make explain` — not_used (read Makefile tests target, pyproject timeout config and conftest hooks directly)
- `make verify-changed BASE=746ebe584` — not_run (root `conftest.py` covers all 900+ test files, so the selector would
  widen to the whole suite; owning files were run directly and the brief asks owning tests)
- `make find` — not_known (grepped files directly)
- `make lanes` — not_used (own worktree; no contested file beyond the recorded land-79 overlaps)
- `make verdict` — not_used (lane does not merge; scoped checks only)
