# Lane dx-prune-on-land-1 — prune-on-land

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/dx-prune-on-land-1-pass2 /private/tmp/wt-pruneland2 9fc2acc15", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --check", "exit": 1, "why": "red-first: review blocker stale context-map"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py -q -k 'claim or ignored or applied'", "exit": 1, "why": "red-first: 4 new followup tests failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_land_train.py scripts/tests/test_prune_on_land.py -q", "exit": 0, "why": "37 passed after fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "refresh map after committed worklog; commit map last"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "final-tip static gate"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/dx-prune-on-land-1-pass3 /private/tmp/wt-pruneland3 3c5db51af", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py -q -k 'surfaces_broken or malformed_or_partial or ignores_inherited'", "exit": 1, "why": "red-first: 3 new followup tests failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_land_train.py scripts/tests/test_prune_on_land.py -q", "exit": 0, "why": "40 passed after fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "refresh map after committed worklog; commit map last"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "final-tip static gate"}
```

**Reframe + Ambition.** The brief asked for a prune step after land; the actual goal is to stop expired worktrees/lane branches accumulating without ever putting a held mockup, active lane or unrelated holder at risk. Reframe: prune-on-land is a bounded, evidence-first hygiene pass (plan/dry-run, cap, log, failure-safe, idempotent), not a cleanup of /private/tmp. Altitude: keep the land command safe and quick while reclaiming only proven merged, clean, unprotected worktrees. Depth: reuse the existing `worktree_prune.py` planner instead of adding another cleaner; add claim-ledger protection and held-path guards; hook it after a successful land-train push. Speed skipped (owner wants DevX time cut, not more work); Range skipped. Outside judge: fixture git tests (removed vs kept, cap, idempotence), static/changed gates, and the real dry-run count.

Base `898b9f10f`. Branch `lane/dx-prune-on-land-1` (pass2 `lane/dx-prune-on-land-1-pass2`, worktree `/private/tmp/wt-pruneland2` from `9fc2acc15`; pass3 `lane/dx-prune-on-land-1-pass3`, worktree `/private/tmp/wt-pruneland3` from `3c5db51af`).

## What changed
- `scripts/worktree_prune.py`: protected held roots (`vis-preview`, `vis-out-v2`, `vis-land79`, `vis-main`, `land79-clone`, `tdt-briefs`, `tdt-plans`), live lane-claim cwd protection from `<git-common-dir>/tea-lanes/*.json`, `--cap` (default 3) with `CAPPED` logging, reusable `prune_after_land` / `after_land` helpers; still removes only clean, merged, unprotected branch worktrees via `git worktree remove` + branch delete, never bulk rm/du and never HTML/held dirs.
- `scripts/land_train.py`: after a green pushed land, calls `worktree_prune.after_land(root, tip)`; prune failure/exception logs `landing stands` and never changes the landed exit.
- Tests: `scripts/tests/test_worktree_prune.py` (claims, cap/log, idempotence, prune_after_land), `scripts/tests/test_prune_on_land.py` (merged removed, unmerged active kept, held/claimed kept, dry-run/refusal/stop never prune, prune failure safe). Scratch fixtures only.
- Pass2 followups: claim ledger now goes through `lanes_ledger.live_holders` — honors `TDTOBS_LANES_DIR`, protects a branch matching a live claim row that lacks `cwd`, and ignores stale claims, so an expired row no longer holds a worktree forever. The dirty check uses `git status --porcelain --ignored` and refuses any ignored path outside the shared copies `.worktreeinclude` creates (`.env`, `harness-local/`, `frontend/node_modules`, `.venv`) and Python caches; unknown ignored content is kept and named `dirty`. Removed the dead/inverted `render_plan(applied=...)` label (`REMOVE`/plan and `REMOVED` output only). Context map refreshed after the worklog commit and committed last.
- Pass3 review followup: `lanes_ledger.live_holders` now returns the unreadable claim file names alongside paths and branches and strips `GIT_ENV` from its `git rev-parse` call; `worktree_prune._rows` refuses with `NOT MEASURED` naming every malformed/partial claim file, so a damaged ledger never silently drops a holder's protection. `docs/lanes.md` records the refusal.

## Exact commands
- Dry-run: `make worktrees ARGS='--dry-run --cap 10'` (wraps `uv run python scripts/worktree_prune.py --dry-run --cap 10`)
- Apply (explicit): `make worktrees ARGS='--apply --cap 3'`
- Land hook: `make land-train LANES="lane/a lane/b" BASE=<floor>` (post-push, default cap 3)

## Safety proof (dry-run on real clone before owner no-cleanup clarification)
- 226 worktrees inspected; `plan: 38 remove · 188 keep · cap 10 · 28 over cap`.
- Kept active/held: `/private/tmp/wt-land79` (unmerged `land/land-79`), `wt-eligfreeze`/`wt-dxcache2`/`wt-rename`/`wt-testfx`/`wt-dxkill`/`wt-legacy`/`wt-engabid`/`wt-pruneland` unmerged lanes, `/private/tmp/vis-preview`/`vis-land79`/`vis-main` as `protected: path`, `/private/tmp/wt-r-rvd1-tip` as `protected: lane claim`, dirty worktrees named.
- Removable list was only merged/clean/unprotected review/audit branch worktrees; no `vis-*`, no current/main, no detached, no HTML/held paths.
- Owner clarification arrived mid-apply: the earlier apply was stopped immediately; 4 stale merged review worktrees/branches were already removed (`wt-db1`, `wt-r-am05`, `wt-r-band1`, `wt-r-band1p2`), `wt-r-bg1` was restored clean (`git reset --hard`); worktree count at stop 226 -> 224 (then 223 from other lane activity), free space not claimed because APFS clones/other load moved df. No further real cleanup was run; dry-run is the only real-clone check going forward.

## Checks (pass2 at final tip)
- `uv run pytest scripts/tests/test_worktree_prune.py scripts/tests/test_land_train.py scripts/tests/test_prune_on_land.py -q` → 37 passed.
- `make verify-static-changed BASE=898b9f10f` → green at final tip after context-map commit last.
- `check_sizes.py --changed 898b9f10f` → 0 over budget, 0 over ceiling (`worktree_prune.py` 688 lines, ledger helper moved to `lanes_ledger.py` 551).
- `check_comments.py --changed 898b9f10f` → 0 unmarked comments added; ruff/format/pyrefly green on changed files.
- `make log-lint` → green with LOG and §10 blocks added; real-clone dry-run only (no apply).

## Checks (pass3 at final tip)
- Red-first: 3 new tests failed on 3c5db51af (unpacked 2-tuple, malformed ledger returned 0 and planned `REMOVE`, inherited `GIT_DIR` returned empty holders); 40 passed after fixes.
- `make verify-static-changed BASE=898b9f10f` → green at final tip after context-map commit last.
- `check_sizes.py --changed 898b9f10f` → 0 over budget/ceiling (`worktree_prune.py` 690, `lanes_ledger.py` 553); `check_comments.py --changed 898b9f10f` → 0 unmarked comments added; ruff/format/pyrefly green on changed files; `make log-lint` green; delta PASS; real-clone dry-run only (no apply).

## Remaining storage gaps
- Detached stale review/test worktrees remain intentionally kept (ambiguous active review risk); many are pytest temp leftovers.
- APFS clones share extents: removing one worktree often frees little space until all holders are gone (`/private/tmp/vis-preview`, `harness-local` copies).
- `git worktree remove` on trees carrying full ignored `harness-local`/node_modules copies is slow (~1 min/worktree under load); default cap 3 bounds a land run, and wider cleanup should be run deliberately/backgrounded when the machine is idle.
- Held mockups/art-direction studies/Atlas/paper-settings were not touched.
- Ignored content inside the allowed shared copies (`.env`, `harness-local/`, `frontend/node_modules`, `.venv`) is not inspected and goes with the worktree; unique held material belongs in protected roots or tracked paths, and any other ignored path refuses as dirty.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief and review named the files and scripts to read.
- `make explain`: `not_used` — Makefile targets and the review blocker named the gates.
- `make cost`: `not_used` — no suite cost target was involved.
- `make verdict`: `not_run` — no merge or landing in this lane.
- `make lanes`: `not_used` — edits stayed in this lane's own worktree.
