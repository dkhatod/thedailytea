# slow-test-timeout-policy-1-pass2 — work log

**Wall clock:** 2026-12-19T07:01:57-05:00 → 2026-12-19T07:24:00-05:00 (~22 min)   **Commands:** see LOG   **Guarded seconds:** unknown
**Tip at start:** 72b3d20ee   **Tip at end:** 9c7d2eb36   **Files touched:** conftest.py, backend/tests/test_hang_guard.py, docs/harness/LANDING.md, evidence/worklogs/lanes/slow-test-timeout-policy-1.md, evidence/worklogs/lanes/slow-test-timeout-policy-1-pass2.md, evidence/context-map.json, STATE.md, scripts/tip_stamps.json

## LOG

```jsonl
{"t": "2026-12-19T07:01:57-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/slow-test-timeout-policy-1-pass2 /tmp/wt-slow1p2 lane/slow-test-timeout-policy-1", "exit": 0, "why": "worktree at 72b3d20ee"}
{"t": null, "stamp": "none", "cmd": "read brief, docs/harness/HEAD.md, reviews/slow-test-timeout-policy-1.json (0 blockers, 4 followups), lane worklog/STATE", "exit": 0, "why": "recon: followups 2-4 and ownership of session line"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_hang_guard.py -q -k session_line", "exit": 1, "why": "red-first: 3 failed, 2 passed in 4.36 s (CLI --timeout=1, PYTEST_TIMEOUT=7, --timeout=0 all read ini 300)"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'wip(lane): red tests for effective timeout session line'", "exit": 0, "why": "a9263d593 red tests committed before implementation"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_hang_guard.py -q -k session_line", "exit": 0, "why": "after _effective_body_timeout + docstring: 5 passed in 4.03 s"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'fix(tests): report effective pytest-timeout deadlines in session line'", "exit": 0, "why": "6e9f1a535"}
{"t": null, "stamp": "none", "cmd": "mutation: revert _effective_body_timeout to config.getini('timeout') -> uv run pytest backend/tests/test_hang_guard.py -q -k session_line; git checkout -- conftest.py", "exit": 1, "why": "3 failed, 2 passed in 4.85 s; restored to 6e9f1a535"}
{"t": null, "stamp": "none", "cmd": "make tests FILES='backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py'", "exit": 0, "why": "owning tests: 27 passed in 30.95 s (33 s, peak 246 MB, exit 0)"}
{"t": null, "stamp": "none", "cmd": "edit docs/harness/LANDING.md outer-bound sentence; edit evidence/worklogs/lanes/slow-test-timeout-policy-1.md wall provenance rows and narrative", "exit": 0, "why": "followups 3-4"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write; make verify-static-changed BASE=72b3d20ee", "exit": 0, "why": "context-map green; static gate green for 2 changed python files; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=72b3d20ee; make check-sizes-changed BASE=72b3d20ee; uv run harness/bin/harness.py check --fail-on-seam --base 72b3d20ee; uv run python scripts/check_comments.py --changed 72b3d20ee", "exit": 0, "why": "static_delta PASS new 0 pre-existing 0; sizes 0 over; seam 0; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "first run red: slow-test-timeout-policy-1-pass2.md LOG lacked the opening lane start row; fixed -> 0 red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "96/98 checks; scenario wall STALE (test_hang_guard.py, conftest.py moved 2 of 172 inputs) plus lander suite receipt"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "at 337826919: parameter-proofs 17/17 green 51.6 s, scenarios 49 green 7.0 s (2 stale walls re-read; tip_stamps.json updated)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at clean 6634d448b: every pin matches, report unchanged; scenarios re-read green 7.1 s (worklog input moved), stamped 6634d448b"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "after final log edit: scenarios re-read green; certificate in scripts/tip_stamps.json owns seconds and final sha"}
```

## 1. Where I started, and why there
At the pass1 review's followups 2-4 on `72b3d20ee`: the session line called `getini("timeout")` (300 even
under `--timeout=1` or `PYTEST_TIMEOUT=7`), LANDING omitted the 600 s memguard, and the pass1 worklog
credited wall refreshes to a non-existent `make sabotage wall refresh` and one instead of two pre-fix red
re-reads. Started in `backend/tests/test_hang_guard.py` because its `_run` probe is the shipped owner of
pytest-timeout behaviour and already runs probes below the root conftest.

## 2. The recon that paid, and the recon that did not
- Paid: reading `pytest_timeout.py` `get_env_settings` showed the precedence `config.getvalue("timeout")`
  -> `PYTEST_TIMEOUT` -> ini `timeout`, and that `<= 0` disables the non-slow deadline.
- Paid: `python3 scripts/context_map.py --write` fixed the only static red (context map stale for the two
  changed python files) without touching land-79 files.
- Did not pay: assuming `-o timeout=1` exposed the bug; `getini` reflects `-o`, so only a real CLI
  `--timeout` or env probe goes red first. Kept both `-o` and CLI tests to pin both resolution paths.
- Did not pay: expecting `git log -p scripts/tip_stamps.json` to show one wall stamp commit; history shows
  four separate lane stamps (601693972, e319f190c, 3e4e87bf6, 32f8bc849) that supply the exact provenance.

## 3. Decisions, and what decided them
- `_effective_body_timeout` in root `conftest.py` mirrors pytest-timeout's documented precedence and
  prints `disabled` for `<= 0`; slow items keep the 900 s marker. The docstring names the effective
  resolution instead of the old 300 s literal.
- LANDING names the 600 s `make tests` memguard and land-79's `TIMEOUT=<cap - static - 30>` (~1170 s)
  propagation ordering; testing-and-deployment already states the 600 s memguard, no policy change.
- Pass1 worklog corrected from git certificates, not re-run walls: parameter-proofs 127.8 s and scenarios
  15.2 s green, sabotage red 351.4 s at cd5052122; sabotage red 261.1 s at 0f14596aa; sabotage green
  289.1 s at 7b19fff4b; scenarios green 10.3 s at cb02dd627.

## 4. Dead ends, with their price
- First static run after edits failed only on stale `evidence/context-map.json`; `context_map.py --write`
  fixed it in one run (~1 s). No other red.
- No other dead end: mutation was a one-line revert and restored with `git checkout -- conftest.py`.

## 5. What I could not find
No printed wall log for pass1's refresh runs in the worktree; provenance comes from the committed
`scripts/tip_stamps.json` diffs (sha, seconds, state) plus the review's timings, which agree on 127.8,
15.2, 351.4 and 261.1 s. The pass1 worklog's earlier 288.9 s is corrected to the certificate's 289.1 s.

## 6. Where I waited
No waits >= 30 s except the 3-file owning `make tests` run (33 s). All session-line probes were 4-5 s.

## 7. What I would delete, and what I would keep
Delete the duplicated timeout precedence only if pytest-timeout exposes its resolved setting publicly;
keep the explicit `--timeout` -> env -> ini order because the session line must not lie when a probe or
CI overrides the ini. Keep both CLI and `-o` session-line tests: they pin different resolution branches.

## 8. What I would tell the next lane, in three lines
Rebuild wall provenance from `git log -p scripts/tip_stamps.json`; the certificate holds the exact sha,
seconds and state. Test `--timeout` (not only `-o`) for session-line bugs because `getini` already sees
`-o`. Do not touch `verify_changed.py`/`land_check.py`/`land_rows.py`; land-79 owns those and the
600 s vs 900 s effective-bound ordering (land-79 first).

## 9. Honest numbers
- Red-first: 3 failed, 2 passed in 4.36 s; green 5 passed in 4.03 s; mutation 3 failed, 2 passed in 4.85 s
  — evidenced in this lane.
- Owning tests: 27 passed in 30.95 s, 246 MB peak, exit 0 — evidenced in this lane.
- Static: verify-static-changed green for 2 changed python files; static_delta PASS new 0 pre-existing 0;
  sizes 0 over; seam 0; comments 0 unmarked — evidenced in this lane.
- Wall refresh at 337826919: parameter-proofs 17/17 green 51.6 s and scenarios 49 green 7.0 s (2 stale
  walls re-read; 58.6 s child time); rederive at 6634d448b re-read scenarios green 7.1 s — evidenced in
  this lane's `make walls-refresh` and rederive outputs; final scenarios certificate in
  `scripts/tip_stamps.json`.
- Followup 1: land-79 first (`verify_changed TIMEOUT` propagation ~1170 s) resolves 900 vs 600 effective
  bound; conflicts 9 files with land-79 recorded for lander; 600 s memguard is the effective child bound
  at this base.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make cost` — not_needed (bounded probes, owning run measured 246 MB)
- `make explain` — not_used (read pytest_timeout.py and Makefile targets directly)
- `make verify-changed BASE=72b3d20ee` — not_run (root conftest covers the whole suite; owning files run)
- `make find` — not_known (grepped directly)
- `make lanes` — not_used (own worktree; land-79 overlaps recorded in STATE)
- `make verdict` — not_used (lane does not merge; scoped checks only)
