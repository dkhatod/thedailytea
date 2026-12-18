# escape-at-landing-pass3 — work log

**Wall clock:** 2026-12-17T01:54-05:00 (worktree cut) → 2026-12-17T02:24-05:00 (~30 min)
**Tip at start:** d2f149c95 (`lane/escape-at-landing-pass2`)   **Tip at end:** 50d2c2b7b (this worklog commit; the commit before it is the checked tip)

## LOG

```jsonl
{"t": "2026-12-17T01:54:00-05:00", "stamp": "derived", "why": "lane start", "note": "anchor: the worklog Wall clock line (2026-12-17T01:54-05:00, worktree cut); backfilled by ci-green-after-land76-1"}
{"t": "2026-12-17T01:54:00-05:00", "stamp": "none", "cmd": "git coworktree add -b lane/escape-at-landing-pass3 /tmp/wt-eal3 lane/escape-at-landing-pass2", "exit": 0, "why": "base d2f149c95; not an ancestor of origin/land/final5, so the lane branch as the brief said"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 1, "why": "RED at base, the blocker: changed = {'scripts/escape_rate.py': (148, 147), 'scripts/land_check.py': (641, 611)}"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write scripts/escape_rate.py && --write scripts/land_check.py", "exit": 0, "why": "one file at a time (bare --write drops the 247 sub-50 rows); 1669 rows kept, 148->147 and 641->611"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write scripts/escape_rate.py scripts/land_check.py (again)", "exit": 0, "why": "idempotent: size_budgets.json byte-identical"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 0, "why": "1 passed after re-pinning PINNED_WRITTEN_50 72a89c18 -> 67677a6f (file held at 55 lines)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py -q -k null_count", "exit": 1, "why": "red-first followup 3: receipt wrote skipped: null and 'green — 2 passed, None skipped'"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py scripts/tests/test_escape_rate_json.py -q", "exit": 0, "why": "30 passed (15.5 s) after the land_rows._count coercion + tests plain sum"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed d2f149c95", "exit": 0, "why": "4 changed files, 0 over budget, 0 over ceiling (land_check 610/610, escape_rate 147/147, test_land_check 693/700, write_tree 55/700)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes_delta.py --base d2f149c95", "exit": 0, "why": "delta: 4 at or under budget, 0 over, 0 debt unchanged"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base d2f149c95", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/pytest scripts/tests/test_projection_census.py -q", "exit": 1, "why": "projection doc 3 pins land_check 611; 610 after the tests-sum simplification"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 96 (land_check 611->610, orphan_lines 39549->39548), EXPECTED 176, reachable {live 310, manual 9, one-shot 1, orphan 2}; walls sabotage 47/47 BITE + parameter-proofs 18/18 re-read at 4c96aa60b"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=d2f149c95 (first run)", "exit": 2, "why": "1 failed (test_view_failures.py:58, observer_error=observation_unverified) because I committed the worklog/census/stamps while it ran; that test passes 7/7 alone"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "70/71 at 945799376: the 1 red is the suite receipt (the lander's; never land-suite in a lane), 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=d2f149c95 (clean tree at 945799376)", "exit": 0, "why": "green: 11 of 827 test files (incl. test_check_sizes_write_tree.py), 167 passed / 1 skipped / 0 failed, static 9.7 s + tests 186.2 s = 198.7 s"}
```

## 1. Where I started, and why there

Read `docs/harness/HEAD.md` whole, then the brief, then
`harness-local/agent-workflow/reviews/escape-at-landing-pass2.json`. Verified `d2f149c95` is not
an ancestor of `origin/land/final5` (`git merge-base --is-ancestor` → no), so cut the worktree off
`lane/escape-at-landing-pass2` as the brief said. Reproduced the blocker before touching anything:
`changed == {'scripts/escape_rate.py': (148, 147), 'scripts/land_check.py': (641, 611)}`.

## 2. The recon that paid, and the recon that did not

- Paid: reading `scripts/check_sizes_write.py::record` (10 lines) before running anything — it
  showed why the bare `--write` is dangerous (it rebuilds `budgets` from every ≥ 50 file, dropping
  all 247 sub-50 rows) and that the filtered form only replaces the rows it names.
- Paid: counting the tree's ≥ 50 files against `size_budgets.json` — 1 769 ≥ 50 tree files, only
  1 422 recorded ≥ 50 (347 unrecorded, e.g. `backend/app/curated/**`), so *not* recording the two
  new pass-2 files (`scripts/land_rows.py`, `scripts/tests/test_escape_rate_json.py`) is the
  norm, not a hole: it keeps `PINNED_ROWS_50` unchanged and only `PINNED_WRITTEN_50` moves.
- Did not pay: assuming the brief's "(the file is 50/50)" — `test_check_sizes_write_tree.py` is
  55 lines with no recorded budget and a 700 ceiling. "Hold its line count" was the real
  constraint; the re-pin is done in place, 55 lines before and after.

## 3. Decisions, and what decided them

- **Blocker:** `--write` one file at a time (`scripts/escape_rate.py`, `scripts/land_check.py`),
  then `PINNED_WRITTEN_50` `72a89c18…` → `67677a6f…`. Second run of the same per-file writes is
  byte-identical (idempotent); 1 669 rows preserved.
- **Followup 3 — coercion in `land_rows.run_row`, not validation in `run_suite`.** Two reasons:
  1. `scripts/land_check.py` is at its recorded budget (611/611 after the blocker fix, 0 lines of
     headroom), and `--write` refuses to raise a budget — the pass-2 split put the truth-run read
     in `scripts/land_rows.py` (73 lines, no recorded budget, 700 ceiling) precisely so this kind
     of rule lands there.
  2. Coercing `failed` NULL→0 "the same way" as `xfail` would let a row with no recorded failure
     count certify a green receipt (`run_suite` checks `failed != 0`). So `_count` coerces only
     the two counts that do not decide the verdict (`skipped`, `xfail`); `passed`/`failed` stay
     raw and the existing green-truth-run guard still refuses them (NULL passed fails
     `isinstance(int)`, NULL failed fails `!= 0`).
  `tests` in `run_suite` became the plain sum `passed + failed + skipped + xfail` (one line fewer:
  611 → 610), so the `isinstance` filter that silently dropped a term is gone.
- **Follow the size budget:** the one-line shrink of `land_check.py` moved its recorded row (611 →
  610), the census line count and `docs/projection-layer-design.md` §3 — all re-recorded, and the
  two walls whose inputs moved re-read by `rederive.py` rather than assumed.
- **Red first:** the new test
  `test_a_null_count_in_the_truth_run_row_reads_as_zero_never_as_a_dropped_term` seeds a real
  temp lake `runs` row with `skipped = NULL, xfail = NULL` and runs `run_suite` through the real
  `run_row`. Before the fix it failed with `assert (2, 0, None) == (2, 0, 0)` and the operator
  line read `land-suite: green — 2 passed, None skipped`.

## 4. Dead ends, with their price

- First attempt at a `run_suite` validation (refuse a non-int count) needed 6–8 lines and would
  have reddened `check_sizes --changed` at 611/611; cost ~5 minutes of counting before switching
  to the `land_rows._count` shape the brief's parenthetical also names. No code was compressed to
  fit: the guard message stays as it was.
- `uv run python scripts/rederive.py` ran on a dirty tree twice before the census commit was in
  ("report/stamps skipped on a dirty tree"): 2 × ~10 s, no damage. A later clean-tree rederive
  re-read the sabotage wall a second time (153.8 s) because the worklog moved the census record
  count — a worklog edit is not free here: commit the text first, then re-derive.
- First `make verify-changed BASE=d2f149c95`: red (`test_view_failures.py:58`,
  `observer_error=observation_unverified`) because I committed the worklog, census and stamps
  while it ran; the test is 7/7 alone and the re-run on the clean tree is green. Cost 216.7 s +
  198.7 s.

## 5. What I could not find

- No reader of the receipt's `skipped`/`xfail`/`tests` keys outside the tests and the docs this
  lane names; `tip_audit.suite_green` still reads only `digest`/`sha`/`passed`/`failed`.
- Nothing in the tree pins the line count of `scripts/tests/test_check_sizes_write_tree.py`
  itself — the "50/50" in the brief is not a recorded budget; it is an unrecorded 55-line test
  under the 700 ceiling.

## 6. Where I waited

- `make verify-changed BASE=d2f149c95`: 11 of 827 test files selected (including
  `scripts/tests/test_check_sizes_write_tree.py`, the guard the pass-2 diff's plan omitted) —
  216.7 s red on a tree I moved underneath it, 198.7 s green on the clean tree.
- `rederive.py` walls: parameter-proofs 58.9 s (18/18) + sabotage 137.9 s, then sabotage 153.8 s
  again after the worklog moved the census record.
- Everything else < 15 s.

## 7. What I would delete, and what I would keep

- Keep the `isinstance` filter deleted from `tests`: a sum whose terms are validated by their
  owners (`run_row` coercion, the green-truth-run guard) needs no silent-skip filter.
- Keep `land_rows._count` next to `run_row`, where the next nullable count column lands.

## 8. What I would tell the next lane, in three lines

- Any line-count change to a file with a recorded budget re-opens the write-tree guard: re-run
  `--write <that file>` (never bare), re-pin only what moved (names hash vs row count), and
  re-record `docs/projection-layer-design.md` §3 / `census.json` through `rederive.py`.
- `make verify-changed BASE=<your base>` will select `test_check_sizes_write_tree.py` only when
  your own diff touches it — a size change made on the *previous* lane is invisible to the next
  lane's plan; check the guard first.
- The lander still owes the fresh `make land-suite BASE=<tip>` receipt (the 1 tip-audit red), and
  the rebase of this branch onto `origin/land/final5` (followup 1 of the pass-2 review, out of
  scope here).

## 10. Tools I did not use, and why

- `make find` — not_used (the brief and review named every file)
- `make explain` — not_used (read `check_sizes.py` / `check_sizes_write.py` docstrings directly)
- `make cost` — not_used (no command risked memory)
- `make verdict` — not_used (`verify-changed` + the owning tests answered)
- `make lanes` — not_used (own worktree `/tmp/wt-eal3`)
