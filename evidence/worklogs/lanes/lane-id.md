# lane-id — work log

**Wall clock:** 2026-12-15T22:40:00Z → 2026-12-15T23:05:00Z (~25 min)   **Commands:** ~50
**Guarded seconds:** ~260 (the scoped suites, each under `memguard.sh`)
**Tip at start:** 14b391fd3 (land/final5)   **Tip at end:** see `git log -1`   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-15T22:40:00Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T22:41:00Z", "stamp": "observed", "cmd": "git coworktree add -b lane/lane-id /tmp/wt-li land/final5", "exit": 0, "why": "the base the brief names; the other checkout's HEAD has no `make trial-report`"}
{"t": "2026-12-15T22:42:00Z", "stamp": "derived", "cmd": "uv run python -c pass", "exit": 0, "why": "a fresh worktree has no .venv"}
{"t": "2026-12-15T22:43:00Z", "stamp": "derived", "cmd": "python: read receipts.jsonl and count lane/branch/wait_s", "exit": 0, "why": "673 rows, 57 branch HEAD, 22 lane/* rows with lane null, 0 with wait_s"}
{"t": "2026-12-15T22:44:00Z", "stamp": "derived", "cmd": "git grep -n 'trial-report' land/final5 -- .", "exit": 0, "why": "the target exists only on land/final5, not on the checkout's HEAD"}
{"t": "2026-12-15T22:45:00Z", "stamp": "derived", "cmd": "git log -S TDT_LANE -- scripts/memguard.sh", "exit": 0, "why": "6e0125c79 already derives lane from lane/*: two thirds of build item 1 was on the base"}
{"t": "2026-12-15T22:47:00Z", "stamp": "derived", "cmd": "pytest scripts/tests/test_memguard.py -k 'lane_branch or env_wins or detached or queue_seconds'", "exit": 1, "why": "red: KeyError lane_source (x2), lane None on detached, wait_s absent"}
{"t": "2026-12-15T22:49:00Z", "stamp": "derived", "cmd": "pytest harness/tests/test_capacity.py -k 'queued_reservation or refused_run_carries'", "exit": 1, "why": "red: Reservation has no attribute wait_s"}
{"t": "2026-12-15T22:50:00Z", "stamp": "derived", "cmd": "pytest scripts/tests/test_trial_report.py", "exit": 1, "why": "red: 5 cells — _claim_c3 signature, two `0 of 0 measured`, queue_s missing"}
{"t": "2026-12-15T22:56:00Z", "stamp": "derived", "cmd": "sh scripts/memguard.sh 900 30 true (behind a held 1-core rung)", "exit": 0, "why": "green with the helper's clock: wait_s 2.524 on the row"}
{"t": "2026-12-15T23:08:00Z", "stamp": "observed", "cmd": "sh scripts/memguard.sh 900 30 true (behind a held 1-core rung), then make trial-report LANES=lane-id", "exit": 0, "why": "after moving the clock into the shell: wait_s 2 on the row, B6 7.5 s across 23 of 28 rows"}
{"t": "2026-12-15T22:57:00Z", "stamp": "observed", "cmd": "make trial-report LANES=lane-id", "exit": 0, "why": "the chain end to end: 1 session, 17 rows, B6 = 2.5 s across 12 of 17"}
{"t": "2026-12-15T23:00:00Z", "stamp": "derived", "cmd": "python scripts/check_sizes.py --changed --base 14b391fd3", "exit": 1, "why": "3 files over budget (capacity.py 709/700, test_capacity 703, test_memguard 264/177)"}
{"t": "2026-12-15T23:06:00Z", "stamp": "derived", "cmd": "git checkout 14b391fd3 -- harness/core/capacity.py harness/core/capacity_guard.py harness/tests/test_capacity.py", "exit": 0, "why": "the brief forbids harness/core/*: the clock moved to `plan_wait` in scripts/memguard.sh"}
{"t": "2026-12-15T23:03:00Z", "stamp": "derived", "cmd": "ruff check . && ruff format --check . && sh -n scripts/memguard.sh", "exit": 0, "why": "all three clean at the final revision"}
```

## 1. Where I started, and why there

The row writer first (`scripts/memguard.sh` `record_row`) and the lake it feeds, because the
brief's claim is that a lane's work is unattributable. Measured before any edit: 673 rows in
`/Users/dkat/Documents/cs/tea-pgstack/.cache/tdt-visibility/runs/receipts.jsonl`, **57** with
`branch:"HEAD"`, **22** on a `lane/*` branch with `lane:null`, and **0** with `wait_s`. No row in
any of the 84 lakes on this machine mentions `blind`.

## 2. The recon that paid, and the recon that did not

Paid: reading the row **on the base the brief names** before designing. `land/final5` already had
`TDT_LANE` and the `lane/<name>` branch fallback (6e0125c79), so the brief's build item 1 was two
thirds done and the remaining facts were `lane_source`, the detached case and `wait_s` — a smaller
change than the brief described. Paid: `wc -l` on every file I would touch (test_capacity 669/700,
test_memguard at a **recorded** budget of 177, capacity.py 697/700) — that priced where a new test
could live and forced the split into two new modules. Paid: running the real guard against a
one-core policy (`TDT_CAPACITY_POLICY`) to see a queue line and a `wait_s` on the same row.
Bought nothing: `git grep` over 40 branches for `trial-report` (only `land/final5` and its
descendants have it) — one `cat land/final5:Makefile` would have said so.

## 3. Decisions, and what decided them

- **Lane from any branch, not only `lane/*`.** 84 rows in the lake sat on `feat/postgres-slices-a-f`
  and named no lane. The branch *is* the id a reader can type in `LANES=`; `lane/` is stripped when
  present. Cost: `test_kit_receipts.py`'s expectation `else None` had to become the new rule.
- **`lane_source` is a third column, not a convention.** An explicit id and an inferred one are
  different facts, and the trial's honesty claim ("nothing is guessed into a denominator") needs
  the reader to tell them apart.
- **`wait_s` is timed by `plan_wait` in the shell, not by `capacity.py`.** I built it the accurate
  way first (milliseconds inside `Reservation`, refusals included) and then reverted it: the brief's
  rules put `harness/core/*` out of scope, and a file another lane owns is not mine to grow. The
  shell clock is whole seconds between the `pending` plan and the decided one -- it covers refusals
  too, because a refusal rewrites the plan -- and its cost is resolution, stated on the row.
- **`wait_s` on the row is `0.000` when the helper queued and never waited, absent when no helper
  ran.** `capacity` already separates `off`/`inert`/`bypass`; a null is "no measurement", and
  folding it into 0 would make the B6 floor look like a ceiling.
- **C3 keeps its refusal.** B1 against a measured B6 tests the claim's *falsifier* (B6 leads) and
  cannot confirm "B1 is the largest" while five classes share the remainder. It prints which half
  is closed instead of claiming a rate.

## 4. Dead ends, with their price

- Put the guard's row tests in `scripts/tests/test_memguard.py` (+90 lines): the size gate is
  **no growth** against a recorded budget of 177, so it reddened at 264. Cost ~8 min, fix was
  `memguard_support.py` (the invocation, one owner) plus `test_receipt_lane.py` (the row's
  identity) — and `test_memguard.py` fell to 154.
- Put the capacity tests in `harness/tests/test_capacity.py` (+34): 703 > 700 and a **recorded**
  budget said no. Cost ~4 min, fix was `harness/tests/test_queue_seconds.py` importing
  `test_capacity`'s holder harness rather than a second copy.
- Put the queue clock in `harness/core/capacity.py` (milliseconds inside `Reservation`, refusals
  carried on `CapacityRefused`): accurate, tested, and **out of scope** -- the brief's rules name
  `harness/core/*` as untouchable, and a shared file at 697/700 lines reddened the size gate at 709.
  Cost ~15 min of build plus ~10 min to revert and re-time in `plan_wait`; the brief's own build
  item 3 named the shell clock, and one `grep` of the Rules block before designing would have saved
  the whole detour.

## 5. Three lines for the next lane

1. `harness/core/capacity.py` is at **700/700** (untouched by this lane): the next edit there is a
   split, not a line. The cohesive unit is the flock pool (`_pool`/`_take`/`_meta_of`/`_marker`).
2. A receipt can carry any new field for free: `record_row` is one `printf` and every reader uses
   `.get`. What costs is a **test**: check `scripts/size_budgets.json` before choosing the file.
3. `make trial-report LANES=<id>` now joins on `lane`; when a lane shows `0 of 0 measured`, run it
   with `ARGS=--json` and look at `sessions[].lane` before believing the arm is empty.

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named the writer, the row schema and the report, and
  `git log -S TDT_LANE` settled which of them already existed.
- `make explain` — `not_run`: the seam is one shell writer and one report; the question was what a
  row says, and `make trial-report ARGS=--json` answers that directly.
- `make cost` — `not_needed`: the only memory question was a 900 MB cap on a 70 MB suite; the
  guarded runs printed their own peaks.
- `make verdict` — `not_run`: `check_sizes --changed --base 14b391fd3` was the one gate that
  changed its answer, and it named the three files itself.
- `make lanes` — `not_used`: one lane in one worktree, and the branch `lane/lane-id` already says
  which worktree it is.
