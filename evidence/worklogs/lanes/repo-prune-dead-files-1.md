# repo-prune-dead-files-1 — work log

**Wall clock:** 2026-12-20T13:51:54-05:00 → 2026-12-20T13:53:22-05:00   **Commands:** see LOG   **Guarded seconds:** 0 s (deletion-only; checks < 10 s each)
**Tip at start:** e8cd72e0e   **Tip at end:** e8cd72e0e + deletion commit   **Base:** e8cd72e0e0d0dc2b46d89d6e7fb9082950b99300
**Worktree:** /private/tmp/wt-prunefiles   **Branch:** lane/repo-prune-dead-files-1
**Files touched:** deleted frontend/_a4final.mjs, frontend/_a4measure.mjs, frontend/_a4probe.mjs, frontend/pnpm-lock.yaml; added evidence/worklogs/lanes/repo-prune-dead-files-1.md

## LOG

```jsonl
{"t": "2026-12-20T13:51:54-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -n -E '_a4(final|measure|probe)' -- ':!frontend/_a4final.mjs' ':!frontend/_a4measure.mjs' ':!frontend/_a4probe.mjs'", "exit": 1, "why": "pre-delete proof: no reference to the three probes outside themselves"}
{"t": null, "stamp": "none", "cmd": "git ls-tree e8cd72e0e -- backend/_beat_demo.py; git grep -n _beat_demo", "exit": 0, "why": "proof: backend/_beat_demo.py already absent at base (deleted at ab74a3612); only worklog history mentions it; scripts/check_sizes.py EXEMPT has no _beat_demo entry at base"}
{"t": null, "stamp": "none", "cmd": "git grep -n -i pnpm -- ':!frontend/pnpm-lock.yaml'", "exit": 0, "why": "only .gitignore, fixture HTML, package-lock metadata, scripts/arm_trace.py and scripts/cost.py package-manager lists; no pnpm command in tree"}
{"t": null, "stamp": "none", "cmd": "git grep -n -E 'npm (ci|install|run|test)' -- .github frontend/Dockerfile frontend/package.json Makefile scripts/setup.py", "exit": 0, "why": "npm ci / npm run in Dockerfile, workflows, Makefile, setup.py; package-lock.json present; no packageManager field"}
{"t": null, "stamp": "none", "cmd": "wc -l -c frontend/_a4final.mjs frontend/_a4measure.mjs frontend/_a4probe.mjs frontend/pnpm-lock.yaml", "exit": 0, "why": "before: 1801 lines, 67688 bytes (48+46+30+1677 lines)"}
{"t": null, "stamp": "none", "cmd": "git rm -q frontend/_a4final.mjs frontend/_a4measure.mjs frontend/_a4probe.mjs frontend/pnpm-lock.yaml", "exit": 0, "why": "deleted 4 verified dead tracked files"}
{"t": null, "stamp": "none", "cmd": "git diff --stat --cached e8cd72e0e", "exit": 0, "why": "after: 4 files changed, 1801 deletions(-), 0 insertions"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed e8cd72e0e", "exit": 0, "why": "comments: 0 unmarked comments added since e8cd72e0e"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed e8cd72e0e --base e8cd72e0e", "exit": 0, "why": "size: green (vacuous: deletions are not measured as changed code)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py", "exit": 0, "why": "whole tree: 2347 files, 1511 budgets, 0 over budget, 28 over ceiling (recorded debt)"}
{"t": null, "stamp": "none", "cmd": "make check-comments", "exit": 0, "why": "whole-tree comments gate passes"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=e8cd72e0e", "exit": 0, "why": "doc sweeps green, 0 python files selected, comments 0, context-map green"}
```

## Reframe + Ambition

Reframe: "prune dead files" names three different defects, not one — orphaned exploratory artifacts (three one-off Playwright A4 probes with no consumer), duplicate dependency-lock derivation (a pnpm lock in an npm-only repository), and guardrail rot (a size-gate exemption naming a file already deleted at base). Neighboring fields: software archaeology (check the current tree and history before trusting an inventory), build reproducibility (one lockfile matches the one package manager CI runs), and configuration management (exemptions are live facts, not history). What the brief did not mention/current premise corrected: `backend/_beat_demo.py` and its `scripts/check_sizes.py` exemption were already removed before base e8cd72e0e, so this lane deletes no such file and removes no exemption. Ambition: Altitude — leave a tree where every file and every gate exemption has a live consumer; Depth — prove absence on the exact base tree with `git grep`/`git ls-tree` and check the automation consumer, not the scout's summary; Range and Speed skipped (narrow mechanical removal, no runtime path). Outside judge: `git grep`, base-tree `git ls-tree`, `git diff --stat`, `check_sizes`, `check_comments`, and `verify-static-changed`. Rewritten brief: "On base e8cd72e0e, delete only tracked files with no consumer: the three frontend/_a4* probes and frontend/pnpm-lock.yaml after proving npm-only automation; report _beat_demo already absent; add worklog; run gates; commit without pushing."

## Mechanical proof

- Before deletion: 4 files, **1801 lines**, **67,688 bytes**; after: **0 lines** for those files, `git diff --stat e8cd72e0e` = `4 files changed, 1801 deletions(-)`.
- Ref proof: `_a4(final|measure|probe)` outside the three files exited **1** (no matches); post-delete `git grep -E '_a4(final|measure|probe)|_beat_demo' -- ':!evidence/worklogs/*'` exited **1**.
- `_beat_demo`: `git ls-tree e8cd72e0e -- backend/_beat_demo.py` (empty); base `scripts/check_sizes.py` EXEMPT = generated, frontend/scripts, conftest.py, backend/vulture_whitelist.py only.
- pnpm: no pnpm invocation; `frontend/Dockerfile` and `.github/workflows/*.yml` and `scripts/setup.py` use `npm ci`; `frontend/package-lock.json` is the lockfile; remaining `pnpm` tokens are ignore rules, fixture article text, package-lock peer metadata, and generic package-manager lists in `scripts/arm_trace.py`/`scripts/cost.py`.
- No-comments: no comments added; `check_comments --changed e8cd72e0e` -> `comments: 0 unmarked comments added`, exit 0.
- TDD red->green: not applicable (deletion of unreferenced files, no behavior to test); mechanical before/after proof is the same-input `git grep` split above.

## Performance / space

No perf change: no runtime or build code changed; npm automation still installs from the existing `package-lock.json`. Tracked tree shrinks by **4 files / 1801 lines / 67,688 bytes**. No generated artifacts or caches deleted.

## Cleanup / bounds / limits

Own worktree `/private/tmp/wt-prunefiles` only; no other worktree, storage, mockup, art, reference, evidence or worklog deleted; no scratch/temp files created (uv's ignored `.venv` is the only local cache from running gates). No push, no merge, no main. Limits: full test suite not run because no code/behavior changed; `check_sizes --changed` is vacuously green for deletions, so the whole-tree `check_sizes` was also run (green). The scout plan's `_beat_demo.py` line was stale at this base.

## Friction

Obstacle: brief/plan named `backend/_beat_demo.py` and its `check_sizes.py` exemption as deletable, but both were already absent at base e8cd72e0e (deleted at ab74a3612) -> cost: two verification commands and re-reading base `scripts/check_sizes.py` (~2 min) to avoid editing a nonexistent path/exemption -> smallest fix: scouts should assert `git ls-tree <base> -- <path>` and `git show <base>:scripts/check_sizes.py | grep <path>` in the inventory before naming a deletion.

## 10. Tools I did not use, and why

- `make cost` — not_used: deletion-only lane, no suite or heavy job to price.
- `make verdict` — not_used: merge question belongs to the lander; no runtime module changed.
- `make lanes` — not_used: clean separate worktree, no shared-checkout file edit claim needed.
- `make explain` — not_needed: `check_sizes` and `verify-static-changed` printed their own reasons.
