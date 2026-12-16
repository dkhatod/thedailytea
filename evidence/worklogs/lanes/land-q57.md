# land-q57 — work log

**Wall clock:** 2026-12-16T18:20:02-05:00 → 2026-12-16T19:05:00-05:00   **Commands:** ~40   **Guarded seconds:** ~700
**Tip at start:** 0aab0be8e   **Tip at end:** (at merge)   **Files touched:** 21

## LOG

```jsonl
{"t": "2026-12-16T18:20:02-05:00", "stamp": "observed", "cmd": "make lane-start LANE=land-q57", "exit": 0, "why": "lane start"}
{"t": "2026-12-16T18:22:00-05:00", "stamp": "observed", "cmd": "git rebase origin/land/final5", "exit": 0, "why": "replay 10 lane commits onto 0aab0be8e; five derived conflicts resolved by re-deriving"}
{"t": "2026-12-16T18:30:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 95, EXPECTED 169, reachable 299/9/1/2, report green; parity red exposed the lane's bare type: ignore"}
{"t": "2026-12-16T18:39:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q -p no:randomly", "exit": 0, "why": "10 passed after re-deriving §3 line count and §6 wall-input sizes/matrix"}
{"t": "2026-12-16T18:47:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --base 0aab0be8e", "exit": 0, "why": "27 of 821 test files selected, 484 passed, 0 failed"}
```

## What this lane did

Landed `lane/test-window-receipts` @ `1e8175ecd` (10 commits off `b88af8a04`) onto `origin/land/final5`
= `0aab0be8e`. Rebase → merge `--no-ff`, push `HEAD:refs/heads/land/final5`. Review
`test-window-receipts.json` says trustworthy with the stated gap, 0 blockers; not re-reviewed, one-off
followups left recorded.

Lane `land-q57`, worktree `/tmp/wt-lq57` (created with `git coworktree add -b lane/land-q57`),
branch `lane/land-q57`. Landed `lane/test-window-receipts` @ `1e8175ecd` (10 commits off
`b88af8a04`) onto `origin/land/final5` = `0aab0be8e`. Rebase → merge `--no-ff`, push
`HEAD:refs/heads/land/final5`. Review `test-window-receipts.json` says trustworthy with the stated
gap, 0 blockers; not re-reviewed, one-off followups left recorded.

## What the rebase cost

Ten lane commits replayed onto `0aab0be8e`; four conflicted, every conflict a derived file:

| conflict | base said | lane said | resolution |
|---|---|---|---|
| `STATE.md` | land-q56 state | lane state (`b88af8a04` base) | took the lane's commit side in the rebase; this landing wrote its own at the tip |
| `docs/concepts.md` | ledger at `0aab0be8e` | ledger at the lane's base | regenerated with `concepts.py --write --worktree` at the replayed tree (1164 shared of 2603); the lane's later regen commit dropped as already upstream |
| `evidence/projection/census.json` | 95 in universe | old counts | `rederive.py` re-derived at the replayed tree |
| `scripts/reachable_pins.json` | live 296 | live 298 | `rederive.py` re-derived from the tree: live 299 / manual 9 / one-shot 1 / orphan 2 |
| `scripts/tip_stamps.json` | walls at `bcfefd731`/`155cdb3d3` | walls at `d42974eed` | took the lane's stamps during replay, then `rederive.py` re-read all four walls at the rebased tip |

## Merge-only reds fixed forward

**One: the sizes pin (`scripts/tests/test_check_sizes_write_tree.py`).** The first `make land-suite`
(735.7 s) came back 1 failed / 1845 passed / 4 skipped: the lane split `reports_sql/core.py` into
`windows.py` but left its recorded budget at 572 (now 236) and `_shared.py` at 123 (now 87), and
the >=50 written name set gained `reports_sql/_catalogue.py`, `reports_sql/windows.py`,
`verify_selection.py`, `harness/tests/test_visibility_report_windows.py` and
`scripts/tests/test_verify_changed_selection.py`. Fixed with `check_sizes.py --write` on the two
shrunk files (recorded rows 572 -> 236 and 123 -> 87; recorded >=50 set unchanged) and the
`PINNED_WRITTEN_50` hash re-pinned to `db871e1268c4`; the test passed and `check_sizes
--changed 0aab0be8e` still reads 0 over budget / 0 over ceiling. No receipt had been written by
the red run, so `make land-suite` ran again on the fixed tree.

**Two: the parity suppression.**
`scripts/tests/test_static_argv_parity.py::test_a_suppression_is_the_house_pattern_or_carries_a_reason`
failed on the rebased tree: the lane's new `scripts/tests/test_verify_changed_selection.py` carried a
bare `# type: ignore[arg-type]` on `Selection(**base)` with no row in
`scripts/tests/pyrefly_suppressions.toml`. The base's parity rule now classifies `# type: ignore[...]`.
Fixed at the source (typed `_selection(*, tests=..., fallback=...)` keyword fixture, no suppression)
in commit `003e8d7d2`; parity went 1 failed/75 passed → 76 passed.

## Re-derived at the rebased tip

- `uv run python scripts/rederive.py` (clean tree): census 95 in universe unchanged, EXPECTED 169
  unchanged, reachable 299/9/1/2 unchanged, report page `--check` green.
- `docs/projection-layer-design.md` §3/§6 followed the census: `scripts/verify_changed.py` 335 → 382
  lines; §6 wall-input sizes scenarios 125 → 127, matrix row split (`scripts/lanes.py` now in both
  parameter-proofs and scenarios; `harness/bin/claims.py` + `scripts/toolbelt_card.py` stay
  parameter-only); `scripts/tests/test_projection_census.py` 10 passed.
- Walls re-read green at the rebased tip: sabotage 43/43 BITE (exit 0), parameter-proofs 17/17,
  scenarios 49 cases, parity 76 passed.

## Owning tests at the rebased tip

`verify_changed.py --base 0aab0be8e`: 27 of 821 test files selected, 484 passed / 0 failed / 0
skipped, exit 0, selection recorded. Includes the lane's 12 new window tests,
`harness/tests/test_visibility_report*`, `test_visibility_mttc.py`, `test_verify_changed*.py`.

## Where I waited

The `verify_changed` run waited ~50 s behind other lanes' `parameter_proofs` / `pytest_counts`
holders (capacity gate), then ran 135 s of pytest.

## What I would tell the next lane, in three lines

1. Resolve `STATE.md` conflicts by taking the incoming lane commit (`git checkout --theirs`); the
   landing writes its own state once, before `land-suite`, so the receipt digest covers it.
2. On a conflict in a JSON pin, restore a parseable side (`--ours`) and let `rederive.py` rewrite
   the counts; a conflict-marked JSON crashes the derivation before it can help.
3. The parity suppression rule reaches files added by a lane born before it: run the parity trio
   before `land-suite`, and fix the suppression at its site instead of adding a registry row.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the lane, the review and the files; `git grep` was
  enough.
- `make explain` — `not_used`: no red gate to explain beyond the parity failure, which named its
  file and line directly.
- `make cost` — `not_used`: every command carried a `memguard.sh` cap or a `perl alarm` cap; the
  measured peaks are in the receipts (466 MB max).
- `make verdict` — `not_used`: the landing uses `make land-check BASE=0aab0be8e` instead.
- `make lanes` — `not_used`: single landing worktree; the queue brief named the stack order.
