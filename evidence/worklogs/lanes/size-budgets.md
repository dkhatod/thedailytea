# size-budgets — work log

**Wall clock:** 2026-12-16T10:44:47-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 9ee33fc8d   **Tip at end:** 9ee33fc8d   **Files touched:** 2

## LOG

```jsonl
{"t": "2026-12-16T10:44:47-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_check_sizes_write.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget -q", "exit": 1, "why": "the brief's red reproduced: two recorded budgets stale after shrinks"}
```

## 1. Where I started, and why there

At `origin/land/final5` = `9ee33fc8d` in `/tmp/wt-sbud`. Reproduced the brief's red first:
`pytest scripts/tests/test_check_sizes_write.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget -q`
failed with `changed == {'backend/app/repositories/edition_writes.py': (260, 252), 'backend/tests/test_layout_height.py': (232, 228)}`.

## 2. The recon that paid, and the recon that did not

Paid: `git log --oneline -- <file>` on both files. `edition_writes.py` lost 8 lines in `f683d873a`
(lane/nightly-reds, merged `74379721d`: vulture deleted write-only `_span_pending`); `test_layout_height.py`
lost 4 lines in `5a0e691d2` (lane/test-value-queue, merged `c0935c9f6`: duplicate test deleted). Both are
**shrinks**, so `check_sizes --write <file>` is the honest recorded move.
Did not pay: assuming the two rows were the whole story. After recording the two shrinks, the pin assertion
on `PINNED_WRITTEN_50` still failed (`5461b3bf…` vs `fc0c0e25…`): merges since `fd2c89f33` added nine >=50-line
files to the tree (`harness/core/home.py`, `harness/tests/test_nightly_jobs.py`, `harness/tests/test_p8_toy.py`,
`harness/tests/test_product_facts.py`, `scripts/config_explain.py`, `scripts/review_verdict.py`,
`scripts/tests/test_config_explain.py`, `scripts/tests/test_review_verdict.py`,
`scripts/tests/test_view_failures.py`) and removed one (`harness/bin/tdt_test_visibility/home.py`).

## 3. Decisions, and what decided them

- `edition_writes.py`: record the lower budget 260 -> 252 via `check_sizes.py --write <file>`.
- `test_layout_height.py`: record the lower budget 232 -> 228 via the same filtered write.
- `PINNED_ROWS_50` unchanged (`716a8a05…`): recorded names did not change, only two values.
- `PINNED_WRITTEN_50` re-derived to `5461b3bf…` (the 1737-name written set at the merged tip), matching the
  established convention in `33cab779c` / `45e0668f2` ("PINNED_WRITTEN_50 follows the tree").

## 4. Dead ends, with their price

Learning whether unrecorded >=50 files (318 of the 1729 at `fd2c89f33`) were a bug cost one temp worktree
(`/tmp/wt-fd2`): the same test passes there with written=1729 vs recorded=1411, so the pin pins the written
name set while `changed` pins only recorded rows. Not ours to fix here.

## 5. What I could not find

No merge recorded the shrinks' new sizes in the same commit; both landed with their budgets stale.

## 6. Where I waited

`make walls-refresh` refused on the dirty tree; committed first, then refreshed.

## 7. What I would delete, and what I would keep

Keep the real-tree dry-run test; delete nothing. The pin pair is two truths about one tree and should be
re-derived by a lane's own `--write` path, which the tooling already offers.

## 8. What I would tell the next lane, in three lines

1. Both base-red rows were shrinks, not raises: run filtered `check_sizes --write <file>`, never hand-edit.
2. Re-run the whole `test_check_sizes_write.py`, not just the named test — the written-name pin fails next.
3. When a merge adds >=50-line files, re-pin `PINNED_WRITTEN_50` in the same change.

## 9. Honest numbers

Red before: 1 failed (`260 -> 252`, `232 -> 228`), then pin `fc0c0e25 -> 5461b3bf`. Green after: owning
check_sizes tests 37 passed; parity trio 76 passed; ruff/format/pyrefly 0; `check_sizes --changed land/final5`
0 over budget; walls-refresh and tip-audit green after commit.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
