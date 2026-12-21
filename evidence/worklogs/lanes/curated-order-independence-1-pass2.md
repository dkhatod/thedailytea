# curated-order-independence-1-pass2 — work log

**Wall clock:** 2026-12-19T06:08:21-05:00 → final sha in report   **Commands:** 19 logged   **Guarded seconds:** ~15.5 s (scenarios wall refresh; slow order test not run)
**Tip at start:** 0b2a658e0   **Tip at end:** final sha in report   **Files touched:** 4 tracked

## LOG

```jsonl
{"t": "2026-12-19T06:08:21-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-order-independence-1-pass2 /tmp/wt-order1p2 lane/curated-order-independence-1", "exit": 0, "why": "base lane/curated-order-independence-1 @ 0b2a658e0; corpus present"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_order_keys.py -q (new length-mismatch test, strict=True present)", "exit": 0, "why": "2 passed in 0.62 s; file 41/50 lines"}
{"t": null, "stamp": "none", "cmd": "mutate order_keys.day_rows zip(paths, days, strict=True) -> zip(paths, days); uv run pytest backend/tests/test_curated_order_keys.py -q", "exit": 1, "why": "mutation proof: new test fails DID NOT RAISE ValueError, duplicate-name test passes; 1 failed, 1 passed in 0.25 s"}
{"t": null, "stamp": "none", "cmd": "restore strict=True; git diff -- backend/tests/curated_fixture/order_keys.py; uv run pytest backend/tests/test_curated_order_keys.py -q", "exit": 0, "why": "restored fixture diff 0 lines; 2 passed in 0.10 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_order_keys.py backend/tests/test_curated_order_independence.py backend/tests/test_curated_cache_isolation.py backend/tests/test_curated_flow_memo.py -q", "exit": 0, "why": "owning fast tests: 16 passed in 3.69 s"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check backend/tests/test_curated_order_keys.py backend/tests/curated_fixture/order_keys.py && uv run ruff format --check ...", "exit": 0, "why": "changed test clean and formatted"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=0b2a658e0", "exit": 1, "why": "first run: context-map STALE after STATE.md rewrite; doc-freshness 1 pre-existing stale review-rubric warning (non-fatal)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write; make verify-static-changed BASE=0b2a658e0", "exit": 0, "why": "green for 1 changed python file; context-map green; comments 0; size 1 under-50 exempt, 0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 0b2a658e0", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0b2a658e0 --base 0b2a658e0", "exit": 0, "why": "1 changed file checked, 0 over budget, 0 over ceiling; test_curated_order_keys 41/50 exempt"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0b2a658e0", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 0b2a658e0", "exit": 0, "why": "0 unmarked comments added since 0b2a658e0"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "own worklog green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "done — every pin matches this tree; report/stamps skipped on dirty tree, re-run on clean tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip (before walls-refresh)", "exit": 1, "why": "96/98, 2 red: suite receipt stale + scenarios certificate stale because backend/tests/test_curated_order_keys.py changed (1 of 172 inputs)"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh (clean tree at 5bc10537c)", "exit": 0, "why": "scenarios green in 15.5 s — 49 cases; recorded scenarios at 5bc10537c in tip_stamps.json"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip (after walls-refresh)", "exit": 1, "why": "96/97, 1 red: lander suite receipt only (evidence/suite_green.json stale at f3dab3b70fdc); 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --check", "exit": 0, "why": "green LAST on committed tree"}
```

## 1. Where I started, and why there
Worktree /tmp/wt-order1p2 from lane/curated-order-independence-1 @ 0b2a658e0; read the pass2 brief, docs/harness/HEAD.md, review/curated-order-independence-1.json followup 2, base lane worklog and STATE. Skipped OptMem per brief. Corpus present.

## 2. The recon that paid, and the recon that did not
Paid: reading curated_fixture/order_keys.py beside test_curated_order_keys.py showed strict=True was only exercised on equal-length inputs, so dropping it stayed green. Checked check_comments.py scope (docstrings stay; COMMENT tokens gated) and check_sizes.py SMALL_FILE_LINES=50 before editing. Did not pay: none; task is one test.

## 3. Decisions, and what decided them
- Test-only fix: added test_mismatched_paths_and_days_refuse_truncation to backend/tests/test_curated_order_keys.py with two mismatches (paths longer than days and days longer than paths), both pytest.raises(ValueError), so silent truncation in either direction reds.
- No product change; fixture order_keys.py unchanged in final tree (diff 0).
- File 41 lines, under 50 exempt threshold; no comments added; docstrings kept per existing test style.

## 4. Dead ends, with their price
None. One expected first-run red: verify-static-changed reported context-map STALE after the STATE.md rewrite; fixed by context_map --write (derived 1-line orphan_bytes change).

## 5. What I could not find
Nothing open in this brief's scope. Followup 3 (slow order test vs 300 s pytest-timeout) was not touched: owning fast tests suffice for this test-only change.

## 6. Where I waited
No long waits: all checks and tests under 12 s each.

## 7. What I would delete, and what I would keep
Keep both raises in the new test (both directions); keep the fixture's strict=True. Nothing to delete.

## 8. What I would tell the next lane, in three lines
The mutation is the red for this guard: remove strict=True, run test_curated_order_keys.py, restore. After rewriting STATE.md or worklog, context_map goes stale because orphan_bytes counts both; run context_map --write before verify-static-changed and --check last. Keep test_curated_order_keys.py under 50 lines (currently 41/50 exempt).

## 9. Honest numbers
- New test green on current tree: 2 passed in 0.62 s; restored after mutation: 2 passed in 0.10 s.
- Mutation without strict=True: 1 failed (DID NOT RAISE ValueError), 1 passed in 0.25 s; fixture diff 0 after restore.
- Owning fast tests: 16 passed in 3.69 s (was 15 at base).
- verify-static-changed green for 1 file; static_delta PASS 0 introduced; check_sizes 1 under-50 exempt / 0 over; seam 0; comments 0; rederive clean; context-map green; worklog_lint 0 red; tip_audit 96/97 lander-receipt-only red; scenarios stamp refreshed at 5bc10537c.
- Wall clock ~8 min; guarded seconds ~15.5 s (make walls-refresh scenarios; no slow corpus order run).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_needed` — brief named the exact test and fixture files.
- `make explain`: `not_needed` — red came directly from the new assertion under mutation.
- `make cost`: `not_used` — fast tests only, no wide gate or long run.
- `make verdict`: `not_run` — no red gate; base lane's red/mutation already attributed.
- `make lanes`: `not_used` — all edits are in this lane's own worktree /tmp/wt-order1p2.
