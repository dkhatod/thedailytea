# dx-disk-scratch-cap-1 — work log

**Wall clock:** 2026-12-20T09:25:37-05:00 → 2026-12-20T09:36:00-05:00   **Commands:** 18   **Guarded seconds:** unknown
**Tip at start:** 0513c8f55   **Tip at end:** (this commit)   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-20T09:25:37-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scratch_cleanup.py -q", "exit": 1, "why": "red-first: ModuleNotFoundError before the helper existed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scratch_cleanup.py -q", "exit": 1, "why": "red-first: 1 failed = pyproject tmp_path_retention_policy missing, 7 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scratch_cleanup.py -q", "exit": 0, "why": "green: 8 passed after pyproject retention + scratch_cleanup.py"}
{"t": "2026-12-20T09:29:04-05:00", "stamp": "observed", "cmd": "uv run python scripts/scratch_cleanup.py --dry-run", "exit": 0, "why": "plan 7188 remove / 2607 keep: 349 pytest dead-lock removes, 9 pytest keeps"}
{"t": "2026-12-20T09:29:38-05:00", "stamp": "observed", "cmd": "uv run python scripts/scratch_cleanup.py --apply --pytest-root $TMPDIR/pytest-of-dkat", "exit": 1, "why": "348 removed, 9 kept, 1 vanished mid-run (pytest-99053); 0 live/current/newest touched"}
{"t": "2026-12-20T09:32:02-05:00", "stamp": "observed", "cmd": "df -k /System/Volumes/Data", "exit": 0, "why": "avail 16,898,748 -> 59,088,388 KiB (+42,189,640 KiB); used -42,189,640 KiB; dirs 9, tree 66,492 KiB"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_primitive_duplication.py scripts/tests/test_explain_targets.py -q", "exit": 0, "why": "20 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 0513c8f55", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0513c8f55 --base 0513c8f55", "exit": 0, "why": "2 changed files, 0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py -q", "exit": 1, "why": "red: new top-level script unregistered and 215 > ceiling 214"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py -q", "exit": 0, "why": "green after scripts.toml row + dated raise to 215"}
```

## 1. Where I started, and why there

Base land/land-79 tip 0513c8f55; own worktree /private/tmp/wt-diskcap branch
lane/dx-disk-scratch-cap-1. Read the disk brief and scout evidence: 41.17 GiB du in
$TMPDIR/pytest-of-dkat from 357 retained runs, 354 stale .lock files with dead PIDs, because
pytest keeps run dirs for 3 days when a killed run leaves a lock and pyproject defaulted to
policy "all". Live land-suite pytest run and old worktrees/held/vis/mockups were protected.

## 2. The recon that paid, and the recon that did not

Paid: reading _pytest/pathlib.py (LOCK_TIMEOUT 3 days, .lock is just the PID) and tmpdir.py
(9.1.1 reads tmp_path_retention_policy/count from ini); reading the actual .lock contents as a
single decimal PID; measuring df before/after and per-run dry-run counts. Did not pay: trying to
reuse worktree_prune.py (690/700 lines, worktree scope only) — a separate 257-line script kept the
pruner untouched.

## 3. Decisions, and what decided them

**Reframe + Ambition.** The problem is dead-lock garbage collection, not retention policy alone:
pytest already wants to keep 3 runs, but a killed run's lock freezes cleanup for 72 h. The goal
beyond the goal is an agent-scratch lifecycle that never needs a bulk delete: keep failed runs for
debugging, delete dead-lock runs once old, refuse anything uncertain. Types/terms used: lock-lease
liveness, dry-run plan, conservatism on partial state. Skipped: new framework, worktree pruning
changes, compose-pkl eviction. Outside judge: red-first pytest tests, real dry-run receipt, and
df before/after on the live temp tree.

- pyproject sets tmp_path_retention_policy = "failed" and tmp_path_retention_count = 3 (pytest
  9.1.1 supports both), so passing runs clean themselves and only failed runs stay.
- scripts/scratch_cleanup.py (dry-run default, explicit --apply) removes only direct
  pytest-[0-9]+ dirs under a root named pytest-of-<user>: skips pytest-current's target, live
  PID locks, the newest --keep (3) runs, dirs younger than 60 min, symlinks, missing/unreadable/
  malformed locks; capacity tdt-capacity-* older than 1 day through --temp-root; catches per-path OSError
  and exits 1 while continuing. No worktree deletion; existing prune-on-land dry-run/apply cap 3
  remains the worktree mechanism.
- Registered scripts/scratch_cleanup.py in harness/scripts.toml (role probe, owner harness) with a
  dated [[raise]] to ceiling 215, the documented slot path.
- Apply was scoped to the TMPDIR pytest tree only (brief: apply ONLY stale dead-lock pytest
  dirs); capacity candidates were planned in the dry-run but not applied.

## 4. Dead ends, with their price

Test fixture initially created lock files after os.utime, making dirs look recent; fixing the
fixture cost one test run. Missing lock is kept conservatively (pytest itself would delete no-lock
dirs beyond keep; 3 such old dirs are tiny), because a lock that cannot be proven dead is not
deleted.

## 5. What I could not find

Why pytest-99053 vanished during apply (Errno 2 mid-rmtree): likely a concurrent cleanup or live
pytest removing its own numbered dir. The helper reported FAILED and continued (exit 1); a rerun
dry-run now plans 0 remove / 9 keep. Two kept dirs still name live PIDs 74859 and 35780; they were
not touched. No pytest-current symlink existed at apply time.

## 6. Where I waited

The 348-dir removal took 144 s in background; static checks ran while it finished.

## 7. What I would delete, and what I would keep

Kept: 3 newest runs, young runs, current target, live-PID runs, old/held worktrees, vis-*,
harness-local held material, compose pkls (corpus-cache lane owns them), capacity dirs (not
applied). Deleted: only 348 stale dead-lock pytest runs under $TMPDIR/pytest-of-dkat.

## 8. What I would tell the next lane, in three lines

Run the helper dry-run first and pass --pytest-root/--temp-root explicitly; apply only after
checking the KEEP lines. Never delete pytest-current's target or a live PID, and do not delete
worktrees or compose pkls here. If disk is <=10 GiB free, run this pytest cleanup first, then
record df before/after.

## 10. Tools I did not use, and why

- make explain: not_used
- make cost: not_used
- make verdict: not_used
- make lanes: not_used
- make worktrees: not_used (dry-run only; no worktree deletion)
- make verify-fast: not_used (focused tests only)
