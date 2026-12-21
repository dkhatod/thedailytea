# setup-readiness-pilot-1 — work log

## LOG

```jsonl
{"t": "2026-12-21T10:36:47-0500", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-land79 && git ls-files --others --ignored --directory --exclude-from=.worktreeinclude", "exit": 0, "why": "RED proof: trailing-slash entry omits symlinked frontend/node_modules while .env lists"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-setup-pilot/frontend && npm run test:unit -- --run; npm run check", "exit": 127, "why": "RED proof: fresh worktree lacks node_modules (vitest/svelte-kit not found)"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-setup-pilot && bash scripts/setup.sh --check", "exit": 0, "why": "RED proof: fake green with Frontend dependencies missing note"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_setup_readiness.py backend/tests/test_setup.py scripts/tests/test_land_train_tree.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "GREEN: 73 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 14c050ed6", "exit": 0, "why": "0 over budget; setup.py named debt at 1168/1168, worktree_provision 91/92"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/wt-setup-pilot/frontend && cp -cR /private/tmp/land79-fresh/frontend/node_modules frontend/node_modules", "exit": 0, "why": "CoW clone: 413224 KB apparent each, disk delta 4.5 MB"}
{"t": null, "stamp": "none", "cmd": "for i in 1..5: git coworktree add --detach /private/tmp/sr-real-$i 564ddd9", "exit": 0, "why": "GREEN: 5 fresh worktrees 1.72-2.51 s, real dir, clean, 90 MB total disk delta"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/sr-real-1/frontend && npm run check && npm run test:unit -- --run", "exit": 0, "why": "GREEN: svelte-check 0 errors; Vitest 172 files / 1665 tests"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/sr-real-2 && bash scripts/setup.sh --check", "exit": 1, "why": "GREEN refusal: cold 0.733 s, only Python deps missing with exact remedy, no .venv created"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/sr-real-1 && uv sync --all-groups && bash scripts/setup.sh --check", "exit": 0, "why": "GREEN: warm 1.376 s bash / 0.902 s direct; three-server footer with worker"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/sr-symchild && bash scripts/setup.sh --check", "exit": 1, "why": "GREEN refusal: symlink node_modules carried but rejected as shared mutable state"}
{"t": null, "stamp": "none", "cmd": "cd /private/tmp/sr-plain && bash scripts/setup.sh --check", "exit": 1, "why": "GREEN refusal: plain fresh tree names Python, frontend and .env remedies in 0.495 s"}
```

**Wall clock:** 2026-12-21T10:36:47-0500 → (this commit)   **Commands:** 13   **Guarded seconds:** unknown
**Tip at start:** 14c050ed6   **Tip at end:** (this commit)   **Files touched:** 9

## 1. Where I started, and why there

The audit named trailing-slash `frontend/node_modules/` in `.worktreeinclude`, missing frontend deps, and a `setup-check` that exits 0 on missing deps. I reproduced all three before editing: a symlink-source dry-run omitted `frontend/node_modules`, `npm run check` and Vitest failed with 127, and `setup-check` returned 0 with a vague note.

## 2. The recon that paid, and the recon that did not

- Paid: `git ls-files --others --ignored --directory --exclude-from=.worktreeinclude` on the symlink source showed the trailing slash skipped the symlink entirely; bare `frontend/node_modules` listed it.
- Paid: probing svelte-check in a symlinked worktree showed 272 errors: svelte-kit's generated `node_modules/$app/tsconfig.json` resolves `rootDirs` through the symlink realpath, so the shared target's frontend root is used.
- Paid: `bash scripts/setup.sh --check` was spending ~1.4 s in `brew install uv` because `have_uv` returned the status of its last `[ -x ]`, and `uv run` created a .venv in a report-only check.
- Did not pay: trying to use a symlink `node_modules` for the fresh-worktree judge; it is shared mutable state and breaks svelte-check. Real CoW clones are the valid source.

## 3. Decisions, and what decided them

- `.worktreeinclude` line is bare `frontend/node_modules` (comment explains why): git lists a symlink as a file, so the trailing slash only matched directories. Reversible one line.
- New `scripts/probes/setup_readiness.py` owns readiness findings so `scripts/setup.py` stays at its 1168-line recorded budget: Python means `.venv/bin/python` imports `app.config, app.db, app.worker`; frontend means a private (non-symlink) `node_modules` with svelte-kit, svelte-check and vitest binaries; `.env` is a file. `scripts/` stays flat; the probe library lives in the allowed `probes/` subdir and is live through the setup import.
- `setup-check` now exits 1 with the exact remedy for each missing item (no fake green) and the footer/list and verify import name the worker.
- `scripts/setup.sh` uses an existing `.venv` python or system `python3` for `--check` (never `uv run`), so a report-only check creates no .venv and runs in <1 s direct / ~1.3 s via make; `have_uv` uses `||` so an existing /opt/homebrew/bin/uv is found. Full setup still uses `uv run`.
- `worktree_provision.place_entry` preserves a symlink entry as a symlink (no 392 MB target copy) and clones a real directory with macOS `cp -cR` (APFS reflink) when the wrapper is absent; non-APFS hosts fall back to a plain copy, an explicit gap. The script budget shrinks 92→91.
- Rejected making `setup.py --check` or `verify` weaker or changing the `verify-changed` contract (Pilot C).

## 4. Dead ends, with their price

- Assumed symlink `node_modules` would make svelte-check green in a fresh worktree; it passed Vitest but failed svelte-check with 272 errors (rootDirs through realpath), ~15 s and two reruns to diagnose. Lesson: CoW directory clone is the valid carry; setup-check now rejects a symlink. The earlier baseline dry-run also showed the symlink was previously skipped entirely.

## 5. What I could not find

No network/cold-install measurement: the fresh-worktree checks used the local pnpm/uv caches and a CoW clone of the existing node_modules. A cold runner with no source node_modules still needs `rm -f frontend/node_modules && cd frontend && npm ci` (minutes on a cold network), and `.venv` remains absent by design (`uv sync --all-groups`); setup-check names both instead of pretending.

## 6. Where I waited

- `make lane-start` waited >120 s on memguard capacity and was stopped; the worklog was written by hand with the lint shape.
- One fresh-worktree check accidentally raced a parallel `uv sync` in the same tree; reran cold in `sr-real-2` alone (0.733 s, no .venv created).

## 7. What I would delete, and what I would keep

Keep the readiness probe + refusal tests; delete the old path-existence-only check. Keep `have_uv`/`--check` fast path; do not add a shared node_modules symlink habit.

## 8. What I would tell the next lane, in three lines

Create fresh worktrees from a source with a real `frontend/node_modules` directory so `git coworktree` CoW-clones it; a symlink in the source is carried but rejected by setup-check because svelte-kit writes `node_modules/$app/tsconfig.json` and TypeScript resolves it through the symlink.
Run `bash scripts/setup.sh --check` (or `make setup-check`) to get exact remedies: Python `uv sync --all-groups`, frontend `rm -f frontend/node_modules && cd frontend && npm ci`, `.env` `make setup`.
Do not use `uv run` for report-only checks; it creates .venv and costs ~1.4 s.

## 9. Honest numbers

- **Reframe:** setup readiness is a worktree-hermeticity problem (no shared mutable deps, no fake green), not just a missing directory.
- **Ambition:** all three audit symptoms fixed with one small module + config/tooling lines; judge = five fresh worktrees, cold/warm check timings, failing-to-passing Vitest/svelte-check, and negative plain/symlink trees.
- **TDD:** RED trailing-slash omission, npm/vitest rc 127, setup-check rc 0 on missing frontend; GREEN 73 focused tests, 5/5 fresh worktrees carried real node_modules clean, svelte-check 0 errors, Vitest 1665 passed, setup-check cold rc 1 / warm rc 0.
- **Perf:** `git coworktree add` 1.72-2.51 s for 5 fresh worktrees; CoW disk delta 90 MB total for 5 (each 413 MB apparent); warm setup-check 1.376 s via make, 0.902 s direct; cold 0.733 s (missing Python only).
- **Limits:** no cold network npm ci/uv sync measurement; no full suite; no CI run; no push; worktree source was our lane's CoW node_modules (413 MB apparent); make setup-check still ~1.4 s through the make/bash/python stack rather than the <1 s plan target (direct 0.902 s); worktree_provision fallback on a non-APFS host plain-copies a real directory (APFS uses cp -cR reflink).
- **Friction:** (1) trailing slash skipped symlinked node_modules; (2) symlinked node_modules breaks svelte-check via realpath rootDirs and is shared mutable state; (3) have_uv returned the last test's status and ran brew install uv on every check; (4) make lane-start blocked >120 s on memguard capacity.

## 10. Tools I did not use, and why

- `make verify-fast` / full suites — not_run: brief forbids full suites; focused tests and fresh-worktree checks cover this change.
- `make lane-start` — attempted, blocked >120 s by memguard capacity; worklog written by hand and `make log-lint` checked.
- `make verdict` — not_used: no lake run measured this tree.
- `make lanes CLAIM=` — not_used: single lane in its own worktree, no shared tracked file edits.
