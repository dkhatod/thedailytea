# base-reds-fix-1 — work log

**Wall clock:** 2026-12-21T06:21:21-05:00 → (open)   **Commands:** 18   **Guarded seconds:** unknown
**Tip at start:** e3301fa31   **Tip at end:** (this commit)   **Files touched:** 8

## LOG

```jsonl
{"t": "2026-12-21T06:21:21-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py::test_every_top_level_script_on_this_tree_is_registered scripts/tests/test_scripts_inventory.py::test_the_top_level_count_holds_the_ceiling -q", "exit": 1, "why": "red-first: rederive_step unregistered; 216 top-level scripts > ceiling 215"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/scripts_inventory.py --gate", "exit": 1, "why": "same two reds from the shell gate"}
{"t": null, "stamp": "none", "cmd": "git mv scripts/rederive_step.py harness/core/rederive_step.py", "exit": 0, "why": "moved the library seam into the harness library layer; count 215"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py::test_every_top_level_script_on_this_tree_is_registered scripts/tests/test_scripts_inventory.py::test_the_top_level_count_holds_the_ceiling scripts/tests/test_rederive_docs.py -q", "exit": 0, "why": "green on the same input: 10 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "derived docs/inventory/EXPECTED; report/stamps skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py scripts/tests/test_rederive_docs.py scripts/tests/test_rederive.py scripts/tests/test_size_pins.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_script_cli_imports.py harness/tests/test_product_facts.py harness/tests/test_primitive_duplication.py harness/tests/test_p8_toy.py -q", "exit": 0, "why": "64 passed in 40.12 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/scripts_inventory.py --gate && uv run python scripts/reachable.py --check", "exit": 0, "why": "215 top-level scripts, all registered, ceiling holds; live 384 as pinned"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed e3301fa31 && uv run python scripts/check_comments.py --changed e3301fa31", "exit": 0, "why": "0 over budget/ceiling (rederive_docs 84/84); 0 unmarked comments"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check scripts/rederive_docs.py harness/core/rederive_step.py && uv run ruff format --check scripts/rederive_docs.py harness/core/rederive_step.py && uv run pyrefly check scripts/rederive_docs.py harness/core/rederive_step.py --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'", "exit": 0, "why": "lint/format/type green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py::test_corpus_quality_list_covers_every_corpus_referencing_test_and_argv -q", "exit": 1, "why": "pre-existing base red at e3301fa31: PR #135 added test_curated_desk_flow_oracle.py and test_night_compose_shared.py missing from CORPUS_QUALITY_FILES"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py -q", "exit": 0, "why": "green after Main-directed 2-line list update: 14 passed"}
```

## 1. Where I started, and why there

Rebased clean lane/base-reds-fix-1 onto origin/land/final5 e3301fa31 (from 9a86fbee7). Reproduced both base reds: `rederive_step` had no register row, and 216 top-level scripts exceeded the 215 ceiling. Commit 4f5e128bd had split `_step` out of `rederive_docs.py` at its 84-line budget into a top-level scripts file, skipping both registration and a slot.

## 2. The recon that paid, and the recon that did not

Paid: inventory callers + reachable verdicts showed no orphan or non-live top-level script; every candidate (including `scratch_cleanup`) is live via tests and deleting it would remove protected functionality. Recon also showed `rederive_step` is a 47-line library seam with no CLI, no product facts, imported only by `rederive_docs` and tested through `rederive_docs._step`. Did not pay: looking for a dead script to retire; none exists.

## 3. Decisions, and what decided them

**Reframe + Ambition.** The red is not "one row missing": a library helper was placed at the top-level scripts floor, and the ceiling law says never raise silently. **Altitude:** keep the 215 ceiling and the seam's behavior, not a register bump. **Depth:** read the actual split commit, inventory, reachable and MAP decision rules; the seam is a library with no argv and no product facts, so `harness/core/` (MAP's library layer) is its home. **Range:** applied the Graduation/ceiling rule and ADR-0189's scripts-to-harness direction without widening scope. Moved the file with `git mv`, removed the now-redundant sys.path preamble, and repointed `rederive_docs._step` (public seam preserved, no test changed).

## 4. Dead ends, with their price

Checked retiring `scratch_cleanup`: no invoker beyond its own tests, but deleting it would remove a lane's tested tool and its test; rejected as unproven dead and outside scope. Considered inlining back into `rederive_docs`: exceeds the 84-line budget; rejected (no budget raise, no compression). Considered a ceiling raise: rejected because a compliant route kept 215.

## 5. What I could not find

No duplicate top-level script with zero references; no tested script safe to retire. `make lane-start` timed out once under the guarded Makefile path, then ran directly via `uv run python scripts/evidence.py --lane-start base-reds-fix-1`. After the e3301fa31 rebase, verify-changed also surfaced a third pre-existing base red from PR #135: two new corpus-referencing backend tests were absent from `CORPUS_QUALITY_FILES`. Main directed the 2-line list update in `scripts/land_suite_config.py`; `test_land_suite_scope.py` passes (14), no gate or test changed.

## 6. Where I waited

No long waits; `rederive.py` ran to completion on the dirty tree, then clean-tree refresh is pending this commit.

## 7. What I would delete, and what I would keep

Keep the harness/core seam; it is one owner of the check-write-verify step. No top-level script deleted.

## 8. What I would tell the next lane, in three lines

Register and budget a new top-level script in the same commit. A shared no-argv seam belongs in harness/core, not scripts/. Keep rederive_docs at 84 lines; its import pragma needs both noqa E402 and pyrefly ignore on one line.

## 10. Tools I did not use, and why

- `make explain`: `not_used` — read MAP, scripts.toml and the gate source directly.
- `make lanes`: `not_used` — sole owner of this isolated worktree.
- `make cost`: `not_run` — no heavy suite started.
- `make verdict`: `not_run` — review requested before merge.
- `make find`: `not_used` — located files by brief paths and grep.

## Ambition and reframe

**Goal beyond the goal:** keep the scripts ceiling honest and the rederive seam alive without a silent raise or a deleted feature. **Types:** Altitude (hold the 215 law and all behavior), Depth (traced the split commit, caller graph, register/ceiling rules and line budgets), Range skipped (single narrow fix). **Outside judge:** the two base-red tests red→green on the same input, the scripts inventory gate, 64 relevant tests, size/comment/lint/type checks. **Honest limits:** moving a live library seam to `harness/core/` changes its path and derived census/concepts/EXPECTED pins; no top-level script was retired and no ceiling or size budget was raised. A reviewer should confirm the layer choice (MAP library layer/ADR-0189 direction) is acceptable; the alternative is an owner-approved dated `[[raise]]` to 216 for the split.

## 11. Checks

- Both base-red tests: 2 failed before, 10 passed after moving the seam (same tests).
- `scripts_inventory.py --gate`: 215 top-level scripts, all registered, ceiling holds, inventory current; `reachable.py --check`: live 384/manual 8/one-shot 1/orphan 0 as pinned.
- 64 passed in 40.12 s across inventory, rederive, docs, size pins, CLI imports, product facts, primitive duplication, p8 toy.
- `check_sizes.py --changed e3301fa31` 0 over budget/ceiling (rederive_docs 84/84, moved seam under 50 exempt); `check_comments.py --changed e3301fa31` 0 unmarked comments; ruff/format/pyrefly green.
- `rederive.py`: clean-tree green; parameter-proofs (84.5 s) and scenarios (11.1 s) walls re-read at 80c66629b; report unchanged; context-map green.
- `make lane-finish LANE=base-reds-fix-1 BASE=e3301fa31`: green at 6440f55c4 (worklog blocks, derived pins, context map, log-lint, verify-static-changed); `make log-lint` green (349 enforced, 0 red).
- `scripts/land_suite_config.py` 2-line repair: focused `test_land_suite_scope.py` 14 passed; full fresh `TDTOBS_VERIFY_CACHE=0 make verify-changed BASE=e3301fa31` rerun follows at the final clean tip.
