# Lane dx-prune-on-land-1 — prune-on-land

**Reframe + Ambition.** The brief asked for a prune step after land; the actual goal is to stop expired worktrees/lane branches accumulating without ever putting a held mockup, active lane or unrelated holder at risk. Reframe: prune-on-land is a bounded, evidence-first hygiene pass (plan/dry-run, cap, log, failure-safe, idempotent), not a cleanup of /private/tmp. Altitude: keep the land command safe and quick while reclaiming only proven merged, clean, unprotected worktrees. Depth: reuse the existing `worktree_prune.py` planner instead of adding another cleaner; add claim-ledger protection and held-path guards; hook it after a successful land-train push. Speed skipped (owner wants DevX time cut, not more work); Range skipped. Outside judge: fixture git tests (removed vs kept, cap, idempotence), static/changed gates, and the real dry-run count.

Base `898b9f10f`. Branch `lane/dx-prune-on-land-1`, worktree `/private/tmp/wt-pruneland`.

## What changed
- `scripts/worktree_prune.py`: protected held roots (`vis-preview`, `vis-out-v2`, `vis-land79`, `vis-main`, `land79-clone`, `tdt-briefs`, `tdt-plans`), live lane-claim cwd protection from `<git-common-dir>/tea-lanes/*.json`, `--cap` (default 3) with `CAPPED` logging, reusable `prune_after_land` / `after_land` helpers; still removes only clean, merged, unprotected branch worktrees via `git worktree remove` + branch delete, never bulk rm/du and never HTML/held dirs.
- `scripts/land_train.py`: after a green pushed land, calls `worktree_prune.after_land(root, tip)`; prune failure/exception logs `landing stands` and never changes the landed exit.
- Tests: `scripts/tests/test_worktree_prune.py` (claims, cap/log, idempotence, prune_after_land), `scripts/tests/test_prune_on_land.py` (merged removed, unmerged active kept, held/claimed kept, dry-run/refusal/stop never prune, prune failure safe). Scratch fixtures only.

## Exact commands
- Dry-run: `make worktrees ARGS='--dry-run --cap 10'` (wraps `uv run python scripts/worktree_prune.py --dry-run --cap 10`)
- Apply (explicit): `make worktrees ARGS='--apply --cap 3'`
- Land hook: `make land-train LANES="lane/a lane/b" BASE=<floor>` (post-push, default cap 3)

## Safety proof (dry-run on real clone before owner no-cleanup clarification)
- 226 worktrees inspected; `plan: 38 remove · 188 keep · cap 10 · 28 over cap`.
- Kept active/held: `/private/tmp/wt-land79` (unmerged `land/land-79`), `wt-eligfreeze`/`wt-dxcache2`/`wt-rename`/`wt-testfx`/`wt-dxkill`/`wt-legacy`/`wt-engabid`/`wt-pruneland` unmerged lanes, `/private/tmp/vis-preview`/`vis-land79`/`vis-main` as `protected: path`, `/private/tmp/wt-r-rvd1-tip` as `protected: lane claim`, dirty worktrees named.
- Removable list was only merged/clean/unprotected review/audit branch worktrees; no `vis-*`, no current/main, no detached, no HTML/held paths.
- Owner clarification arrived mid-apply: the earlier apply was stopped immediately; 4 stale merged review worktrees/branches were already removed (`wt-db1`, `wt-r-am05`, `wt-r-band1`, `wt-r-band1p2`), `wt-r-bg1` was restored clean (`git reset --hard`); worktree count at stop 226 -> 224 (then 223 from other lane activity), free space not claimed because APFS clones/other load moved df. No further real cleanup was run; dry-run is the only real-clone check going forward.

## Checks
- `uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_land_train.py scripts/tests/test_prune_on_land.py -q` → 33 passed.
- `make verify-static-changed BASE=898b9f10f` → see final report.
- `check_sizes.py --changed 898b9f10f` → 0 over budget, 0 over ceiling.
- `check_comments.py --changed 898b9f10f` → 0 unmarked comments added.

## Remaining storage gaps
- Detached stale review/test worktrees remain intentionally kept (ambiguous active review risk); many are pytest temp leftovers.
- APFS clones share extents: removing one worktree often frees little space until all holders are gone (`/private/tmp/vis-preview`, `harness-local` copies).
- `git worktree remove` on trees carrying full ignored `harness-local`/node_modules copies is slow (~1 min/worktree under load); default cap 3 bounds a land run, and wider cleanup should be run deliberately/backgrounded when the machine is idle.
- Held mockups/art-direction studies/Atlas/paper-settings were not touched.
