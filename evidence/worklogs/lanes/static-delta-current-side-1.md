# static-delta-current-side-1 — work log

**Wall clock:** 2026-12-17T22:03:47-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** dc03238a2   **Tip at end:** dc03238a2   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-17T22:03:47-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~22:08", "stamp": "derived", "cmd": "uv run --project . pytest -q scripts/tests/test_static_delta_base_env.py -k current_side_that_could_not_run", "exit": 1, "why": "red-first: both new tests failed with old PASS rows, exit 2 beside the tools"}
{"t": "~22:15", "stamp": "derived", "cmd": "uv run --project . pytest -q scripts/tests/test_static_delta*.py", "exit": 0, "why": "after guard module and static_delta wiring: 29 passed"}
{"t": "~22:18", "stamp": "derived", "cmd": "uv run --project . python scripts/rederive.py", "exit": 0, "why": "registered guard budget, census, quotes, EXPECTED and reachable pins"}
{"t": "~22:20", "stamp": "derived", "cmd": "mutation: remove current guard then pytest -k current_side_that_could_not_run", "exit": 1, "why": "mutation restoring blind path made both new tests red; restored"}
{"t": "~22:24", "stamp": "derived", "cmd": "git rebase origin/land/final5 (9c079cb3b) + rederive", "exit": 0, "why": "moved floor merged; derived conflicts resolved to tip then re-derived"}
{"t": "~22:27", "stamp": "derived", "cmd": "bare worktree without .venv: static_delta.py --base 9c079cb3b", "exit": 2, "why": "real proof: NOT-MEASURED, current side format/pyrefly/ruff exit 2, no PASS"}
{"t": "~22:31", "stamp": "derived", "cmd": "make verify-changed BASE=9c079cb3b", "exit": 0, "why": "static green; 149 passed, 1 skipped, 0 failed after clean census re-derive"}
{"t": "~22:38", "stamp": "derived", "cmd": "rederive.py at clean final commit + four walls refresh", "exit": 0, "why": "report unchanged; all four walls green, stamps committed"}
{"t": "~22:42", "stamp": "derived", "cmd": "tip_audit.py --require-tip", "exit": 1, "why": "82/83, 0/4 walls STALE, sole red is lander suite receipt"}
```

## 1. Where I started, and why there

Read the brief, `ci-walls-baseline-1.json` followup 3, `static_delta.py`, `static_delta_env.py`,
the three static_delta test modules, and the census/rederive writers before editing. The bug's
shape was already clear in `main()`: one `unmeasured` comprehension over `base` only, so a
current-side empty set from a failed `uv` environment could not be distinguished from a clean tree.

## 2. The recon that paid, and the recon that did not

Paid: reproducing the red first with the real `uv` error (bare worktree, `uv run --no-sync --project .
ruff check .` exits 2) and running the new fake-runner test before the fix — it printed the exact
`0 introduced, 0 pre-existing … PASS` rows with exit 2 beside every tool. Also paid: reading
`size_pins.py`/`rederive.py` before editing the budget table, so `rederive` updated the two pin
hashes and lowered `static_delta.py` mechanically instead of a hand edit.

Did not pay: grepping the whole `size_budgets.json` in one read (context truncation) and reading
`census.py` broadly before noticing the guard is a non-printer helper, not a census orphan.

## 3. Decisions, and what decided them

- Put the guard in `scripts/static_delta_guard.py` because `static_delta.py` was 341/341 and the
  brief forbids raising or compressing it; moving both guard calls out leaves it at 332/332.
- `answered(code)` accepts only 0 or 1 (the tools' clean/findings codes); exit 2 and `None`
  (the size gate's not-run) mean nothing was measured. The guard runs before `--base` builds a
  worktree, so a dead current environment refuses immediately and also covers no-base mode.
- Keep the base guard's documented exit 2 and `could not run` wording; add `NOT-MEASURED` so the
  verdict is explicit on both sides. Change the summary test's fake code from 2 to 1 because a
  2 is now a refusal, not a summary row.

## 4. Dead ends, with their price

Mutation first removed only the current call; both new tests went red with the old `PASS` rows
(0 introduced, 0 pre-existing) in 0.04 s; restored. A first `run --project .` in the fresh worktree
created an empty `.venv` and failed spawning ruff — that IS the measured bug, and `uv run` then
synced the real venv for checks. Reproduced the two `test_projection_census.py` failures on a clean
floor worktree: the header test fails at base because the land tip moved (tip `dc03238a2` is a
parent of a later merge on `origin/land/final5`), and the committed-census test only fails because
this lane's `census.json` was still uncommitted; expected to clear after commit.

## 5. What I could not find

No separate guard leak in `static_delta_env.py`: it only chooses the uv prefix/env; a current tree
without a `.venv` correctly yields the `--no-sync` prefix and `uv` exit 2, which the guard now
refuses. No census class row was needed for the guard helper after rederive (same class as
`static_delta_env.py`).

## 6. Where I waited

The 123 s selected-test stage of `verify-changed` dominated; the guard itself costs no extra tool
runs. The base-side real `pyrefly` probes in the owning tests cost ~7 s.

## 7. What I would delete, and what I would keep

Keep the guard's single predicate for both sides and the red-first fake-runner test; delete the
old inline base-only comprehension comment instead of duplicating it in `static_delta.py`. No
new framework: 60 lines, stdlib only.

## 8. What I would tell the next lane, in three lines

1. A tool exit outside 0/1 is a hole in any set-difference gate; guard both sides in one helper.
2. If `static_delta.py` needs another line, extend `static_delta_guard.py`, not its budget.
3. When land moves mid-lane, merge the new tip before trusting a `verify-changed` red that names a
   base-red test; reproduce it on a clean floor worktree first.

## 9. Final verification at the merged tip (`9c079cb3b`)

Rebased the single fix commit onto `origin/land/final5` @ `9c079cb3b` (land-74; conflicts only in
derived pins and STATE — derived resolved to the new tip then re-derived). Red-first test re-run
before the fix: both new tests failed with the old `PASS` rows (`0 introduced, 0 pre-existing`, exit
2 beside all three tools). Mutation removing the current guard again made both fail in 0.05 s;
restored clean. Real bare worktree of the lane commit with no synced `.venv`: `static_delta.py`
exited 2 with `NOT-MEASURED — the current side of format (exit 2), pyrefly (exit 2), ruff (exit 2)
could not run` and printed no PASS.

`rederive.py` also exposed a worktree quirk: the tracked `frontend/node_modules` symlink pointed at
another lane's `/private/tmp/wt-ad2/frontend/node_modules`; census included `frontend/node_modules/`
only while that target resolved, so the committed census (129) disagreed with a clean HEAD worktree
(128). Re-ran census/rederive with the target gone and committed the clean 128; all 10
`test_projection_census.py` tests pass at the final code commit.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the delta scripts, their tests and env module.
- `make explain` — `not_used`: the guard consumers are the two calls in `static_delta.main`.
- `make cost` — `not_run`: `verify-changed` and rederive reported their own durations.
- `make verdict` — `not_needed`: this lane merges and pushes nothing; verdict is the lander's.
- `make lanes` — `not_used`: one lane in its own worktree; the moved floor was named in the brief.


