# followups-1 — work log

**Wall clock:** 2026-12-16T08:50:43-05:00 → 09:12-05:00 (~22 min)   **Commands:** the LOG below
**Tip at start:** `ec681a919`   **Tip at end:** `04acff263`   **Files touched:** 5

## LOG

```jsonl
{"t": "2026-12-16T08:50:43-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T08:53:02-05:00", "stamp": "observed", "why": "git fetch origin; origin/land/final5 = ec681a919 (moved one merge past the brief's 5b03b700f; local land/final5 = dc0c02ae9 carried adoption-sample). Worktree reset to origin/land/final5."}
{"t": "2026-12-16T08:59:10-05:00", "stamp": "observed", "why": "red-before: pytest scripts/tests/test_complement_walk.py -q -> 2 failed (forced-added nested ignored file stayed {} ; deleted tracked .pyi raised FileNotFoundError from read_text)"}
{"t": "2026-12-16T09:02:41-05:00", "stamp": "observed", "why": "green after the ~10-line fix: pytest scripts/tests/test_complement_walk.py -q -> 2 passed; frozen map unchanged {'backend': 382, '.': 0, 'frontend': 0, 'plugins': 0}"}
{"t": "2026-12-16T09:09:55-05:00", "stamp": "observed", "why": "commit 04acff263; make tip-audit ARGS=--require-tip -> 60/60 pass, 0 of 4 walls STALE at 04acff263"}
```

## 1. Where I started, and why there

The brief named `origin/land/final5` at `5b03b700f`. Fetched: `origin/land/final5` is `ec681a919`
(two merges later: adoption-sample + plateless-notice) and local `land/final5` sat one merge behind
at `dc0c02ae9`. Adoption-sample (`aaff21233`) had landed in between, so the base had to be
`origin/land/final5` — `evidence/adoption-sample/README.md` did not exist at `5b03b700f`.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/tests/suppression_ratchet.py` whole (276 lines) — the two gaps are both in
`out_of_scope_type_ignores` + `_complement_paths`, one owner, so the fix stayed there (~10 lines).
Paid: measuring the adoption fixture against the `record_row` printf with one python one-liner —
`scripts/memguard.sh` writes **30** keys, the fixture carries 20, the absent 10 are the guard's own
capacity measurements (`bypass`, `wait_s`, `njobs`, `workers`, `children_peak`, `cpu_s`,
`load1_start`, `load1_end`, `nproc`, `nice`). The brief and the FOLLOWUPS row both said 28 keys;
the printf says 30 — the row's count was wrong, not the fixture's 20.
Did not pay: `git branch -a --contains aaff21233` / `git log --all --grep adoption-sample` — a
minute spent confirming the unmerged-looking README was actually in `origin/land/final5`.

## 3. Decisions, and what decided them

- **The fixture assertions went to a new sibling file, not `test_static_argv_parity.py`.**
  `scripts/check_sizes.py` scopes `scripts` at a 700-line ceiling and that file sits at 697 with no
  recorded budget in `scripts/size_budgets.json`, so it inherits 700: a 40-line git-repo fixture
  there would be OVER budget in the same diff (brief said "fixture assertion" without pricing the
  ceiling). `scripts/tests/test_complement_walk.py` (68 lines) is under the 50-line no-budget floor
  and keeps every existing parity probe where it was.
- **Wording, not keys, for the adoption README.** The 10 absent keys are the capacity guard's
  measurements; `make lake` / `make adoption` read none of them, and adding them would put invented
  numbers (`children_peak`, `cpu_s`, `wait_s`) in a file whose first line says **not a measurement**
  — a worse claim than the gap. So the README now names exactly 20 of 30 and says the fixture is
  not a capacity receipt.
- **A deleted tracked file is skipped, not raised.** It is a file git still lists and disk does not
  have; there is nothing to count, and the alternative (a clear exception) turns every mid-`git rm`
  worktree into a red on a test that has nothing to do with the deletion. The docstring says so.

## 4. Dead ends, with their price

- Running `uv run pyrefly check .` bare from a worktree: 2 471 errors from the gitignored
  `harness-local/` tree (~8 s). The gate's line carries `$(PYREFLY_EXCLUDES)`; read it with
  `make -n verify-static | grep "pyrefly check"` and run that line — 0 errors. ~10 s lost.

## 5. What I could not find

No `# type: ignore` or `# pyrefly: ignore` row for `scripts/tests/test_view.py` in
`scripts/tests/pyrefly_suppressions.toml` — the base red `lane/pin-collapse` fixes; it is not mine
and did not land while this lane ran (`git log --all --grep pin-collapse`).

## 6. Where I waited

Only on `make walls-refresh` (the four wall reads at the final tip); everything else was under
25 s.

## 7. What I would delete, and what I would keep

Keep: the `tracked is None or relative not in tracked` clause — it is the one line that makes
git's own commit list the authority instead of a hard-coded dir list. Delete: the FOLLOWUPS row's
"28 row keys" count (measured 30) when the row is closed.

## 8. What I would tell the next lane, in three lines

1. `origin/land/final5` moves between the brief and the fetch — reset the worktree to it before
   reading any premise; `evidence/adoption-sample` only exists from `dc0c02ae9` on.
2. `test_static_argv_parity.py` is 3 lines from its 700 ceiling with no recorded budget; new
   parity fixtures go in a sibling file.
3. "pyrefly 0" means the `verify-static` line with `$(PYREFLY_EXCLUDES)`, never bare
   `uv run pyrefly check .` (harness-local alone is 2 471 errors).
