# land-train-tree-provision — work log

**Wall clock:** ~12:21 → 13:05 (44 min, derived; `make lane-start` ran late at 12:39:55)   **Commands:** 20   **Guarded seconds:** ~275 (walls) + ~135 (scoped gates) + ~37 (green scratch train)
**Tip at start:** 34d5c55b4 (origin/land/final5)   **Tip at end:** `d0c46d32b` (+ this worklog commit)   **Files touched:** 14 (+ STATE.md)

## LOG

```jsonl
{"t": "2026-12-17T12:39:55-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~12:22", "stamp": "derived", "cmd": "git coworktree add -b lane/land-train-tree-provision /tmp/wt-lttp origin/land/final5", "exit": 0, "why": "worktree at 34d5c55b4; brief read from the shared checkout's harness-local/agent-workflow/briefs/land-train-tree-provision.md"}
{"t": "~12:26", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_train.py scripts/tests/test_land_train_refusals.py -q", "exit": 0, "why": "baseline 23 passed before any edit"}
{"t": "~12:28", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_train_tree.py -q", "exit": 1, "why": "red-first: 5 failed (no coworktree argv, no include copy in fallback, no refusal naming the entry, no helper, verify_commit tree unprovisioned)"}
{"t": "~12:32", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_train_tree.py scripts/tests/test_land_train.py scripts/tests/test_land_train_refusals.py scripts/tests/test_verify_commit.py -q", "exit": 0, "why": "47 passed after scripts/worktree_provision.py + wiring land_train.open_tree and verify_commit.prepare_tree"}
{"t": "~12:34", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --write scripts/land_train.py scripts/verify_commit.py scripts/worktree_provision.py scripts/tests/test_land_train_tree.py", "exit": 0, "why": "record 681/564 shrinks + 2 new budgets; re-pin test_check_sizes_write_tree.py (kept 49 lines, under the 50 exempt)"}
{"t": "~12:35", "stamp": "derived", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 2, "why": "red: pyrefly missing-import on the three sibling imports inside the new tests; added pyrefly ignores; re-run green 48 passed (static 9.6 s + tests 22.0 s = 34.0 s)"}
{"t": "~12:36", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4", "exit": 0, "why": "PASS 0 introduced / 0 pre-existing"}
{"t": "~12:37", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 96 (land_train 681, verify_commit 564, orphan_lines 40044), EXPECTED 173->174, reachable live 305->306; walls re-read sabotage 47/47 147.1 s and parameter-proofs 17/17 54.8 s at 924883d92"}
{"t": "~12:38", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_script_cli_imports.py scripts/tests/test_projection_census.py -q", "exit": 1, "why": "2 red: worktree_provision had no sys.path bootstrap (probe: No module named harness) and §3 quoted 685/565; fixed both -> 13 passed (3+10)"}
{"t": "~12:40", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "69/70, 1 red = suite receipt stale at 002b1884d (the lander's; land-suite never run in a lane)"}
{"t": "~12:40", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "no seam touches detected (gated doc change)"}
{"t": "~12:41", "stamp": "derived", "cmd": "make land-train LANES='lane/coverage-fixture-pollution lane/scrub-home-paths lane/dead-code-prune-1 lane/law-log-reds' BASE=34d5c55b4 ARGS='--dry-run'", "exit": 0, "why": "all 4 verdicts OK; predicted conflicts only STATE.md / tip_stamps.json / census.json"}
{"t": "~12:44", "stamp": "derived", "cmd": "uv run python scripts/land_train.py <4 lanes> --base 34d5c55b4 --remote /tmp/lttp-scratch/remote.git --suite-cmd 'python3 /tmp/lttp-scratch/fake_suite.py' --rederive-cmd true --floor-cmd true --tip-audit-cmd true --own-tests-cmd true", "exit": 1, "why": "tree provisioned (all .worktreeinclude entries PRESENT); per-branch tests-fe ran and passed; stopped at dead-code-prune-1 per-branch exit 2 after a 9:59 python selection left 3 page-hash tests red (unrelated to provisioning); test_check_search_truth 7 passed in the tree"}
{"t": "~12:50", "stamp": "derived", "cmd": "make log-lint ARGS='--repo /tmp/wt-lttp'", "exit": 1, "why": "our log clean; 36 pre-existing tracked logs red in the baseline (un-scoped `make log-lint` timed out at 120 s while the scratch train ran)"}
{"t": "~12:52", "stamp": "derived", "cmd": "make verify-docs BASE=34d5c55b4", "exit": 1, "why": "scrub named 1 home path in this worklog + 6 pre-existing findings; removed the home path; scrub then 6 pre-existing only; seam check 'no seam touches detected'"}
{"t": "~12:54", "stamp": "derived", "cmd": "uv run python scripts/land_train.py lane/coverage-fixture-pollution lane/scrub-home-paths --base 34d5c55b4 --remote /tmp/lttp-scratch/remote2.git --suite-cmd 'python3 /tmp/lttp-scratch/fake_suite.py' --rederive-cmd true --floor-cmd true --tip-audit-cmd true --own-tests-cmd true", "exit": 0, "why": "green 2-lane scratch train in 37 s: merged both, receipt committed alone, pushed 412164c44 to the scratch remote (ls-remote == HEAD); tree had .env/node_modules/harness-local; test_check_search_truth 7 passed in 0.40 s"}
{"t": "~12:56", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census tip-audit records 44->45 after the new worklog track; re-read sabotage 47/47 137.9 s at d60010a6f; next run 0 of 4 walls to re-read"}
{"t": "~13:00", "stamp": "derived", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 2, "why": "red: test_projection_census §6 tip-audit consumer counts (91/44 -> 92/45) after rederive; re-quoted §6 and the 306 sum; re-run green 95 passed, 1 skipped, static 6.9 s + tests 75.8 s = 84.3 s, peak 392 MB"}
{"t": "~13:04", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "69/70, 1 red = suite receipt stale at d0c46d32b (the lander's; never ran land-suite); 0 of 4 walls STALE"}
{"t": "~13:05", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 34d5c55b4 && uv run python scripts/static_delta.py --base 34d5c55b4 && uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "sizes 6 changed 0 over budget/ceiling; static_delta PASS 0 introduced; seam: no seam touches detected"}
```

## 1. Where I started, and why there

Read the brief (`land-train-tree-provision.md`), `docs/harness/HEAD.md`, the land-69 worklog
(`git show 204ab7192:evidence/worklogs/lanes/land-69.md`, `## Train validation`), `scripts/land_train.py`,
`scripts/verify_commit.py` (`prepare_tree`), `.worktreeinclude`, `docs/harness/HOWTO-tooling.md`'s
landing section, `scripts/tests/test_land_train*.py`. The brief's premise was exact:
`scripts/land_train.py` line 466 opened the train tree with plain `git worktree add --detach`, and
`verify_commit.prepare_tree` had the coworktree-when-present rule with no fallback copy of the
`.worktreeinclude` entries. Slice: one shared helper (`scripts/worktree_provision.py`) that both
call, red-first tests with a recording runner in a new file (`test_land_train_tree.py`), no growth
of the budget-full `land_train.py` (685) or `verify_commit.py` (565) or `test_land_train*.py`.

## 2. The recon that paid, and the recon that did not

- Paid: reading `verify_commit.prepare_tree` first — it already owned "coworktree if
  `shutil.which('git-coworktree')` else worktree", so the rule moved to one owner and both callers
  kept their error handling (land_train's exit 2, verify_commit's `ToolFailure`).
- Paid: reading the `git-coworktree` Go source (`~/go/pkg/mod/go.dw1.io/git-coworktree@v0.1.0/`)
  rather than guessing: `include` exists in the CLI, but a host without the binary has neither
  subcommand, so the fallback must copy the entries itself (shutil), which is what the brief's
  "fallback + include copy" asks for.
- Paid: `check_sizes.py --write` on filtered paths, then recomputing the two pinned `>= 50` name
  hashes; the test file `test_check_sizes_write_tree.py` is 49 lines and grows to 50 if a comment
  line is added, which moves the pin it owns — kept at 49.
- Did not pay: paging the big `docs/harness/HEAD.md` through `read` (cut at 8 KB); read lines
  1-120 directly. Price ~2 min.

## 3. Decisions, and what decided them

- `scripts/worktree_provision.py` owns `entries`/`missing`/`copy_entries`/`add_tree`/`open_tree`.
  `add_tree` runs `git coworktree add --detach` when `shutil.which("git-coworktree")` answers,
  else `git worktree add --detach`, then copies any missing entry and **returns a non-zero `Ran`
  naming the entries still missing** — so a half tree is refused before a merge (land_train) or
  refused as `ToolFailure` (verify_commit). `open_tree` owns the `land-train-*` temp holder too,
  which kept `land_train.py` at 681 lines.
- Fallback copy parses `.worktreeinclude` lines (comments, blanks, `!` skipped; entries absent in
  the source are skipped because they cannot be copied). The wrapper path copies nothing extra:
  coworktree already placed them, `missing()` is empty.
- Tests use a recording runner that rewrites `git coworktree` to `git worktree` for the argv test
  (so it passes on a CI host without the wrapper), plus a real fallback run with
  `shutil.which` patched to answer None, plus a refusal test with `copy_entries` stubbed to a
  no-op, plus `verify_commit.prepare_tree` on the same fixture. The existing `lt.Recorder` tests
  stay untouched and green.

## 4. Dead ends, with their price

- `pytest` collection red on the first test-file run was avoided by importing
  `worktree_provision` inside the test bodies, so the red run recorded 5 behavioural failures
  rather than one ImportError. Price: none.
- `check_sizes --write` also recorded no budget for `test_check_sizes_write_tree.py` (49 lines,
  under the exempt), so the edited comment had to stay at 49 lines; the first attempt made it 50
  and reddened the pin with a new name. Price: one 0.2 s test run.
- Writing `scripts/worktree_provision.py` with `from harness.core import proc` and no `sys.path`
  bootstrap was caught by `test_script_cli_imports in_a_child_with_no_pythonpath` (new script
  population 173 → 174); fixed with `sys.path.insert(0, .../scripts)` before the harness imports
  (fits the 92-line budget by tightening the module docstring, not the code).

## 5. What I could not find

- The `land-train-69` worklog on this branch (`evidence/worklogs/lanes/land-69.md` only exists in
  commit `204ab7192` on `land69/s2be`; the brief's path `/private/tmp/wt-69b/...` was gone). Read it
  with `git show 204ab7192:evidence/worklogs/lanes/land-69.md`.
- A way to run the real `land-suite`/tip receipt in a lane: not attempted (forbidden here); tip-audit
  expects the lander's receipt at the final tree.

## 6. Where I waited

- `rederive.py` refreshed two walls (sabotage 147.1 s + parameter-proofs 54.8 s) because inputs moved;
  waited ~3.5 min for it to finish.
- The scratch train proof (4 lanes, real merges, real per-branch `verify_changed` including
  `make tests-fe`, fake suite to avoid `land-suite`) ran in the background while this log was
  written; result recorded below.

## 7. What I would delete, and what I would keep

- Delete: the duplicated `helper = "coworktree" if shutil.which(...)` line in `verify_commit.py`
  (moved into `worktree_provision`), already gone.
- Keep: the recording runner tests + refusal test in `test_land_train_tree.py`; they are the only
  proof the train tree carries `.worktreeinclude` entries and that a half tree stops the train.

## 8. What I would tell the next lane, in three lines

1. The train tree is provisioned by `scripts/worktree_provision.py`; `land_train.open_tree` and
   `verify_commit.prepare_tree` are its only callers, so change the rule there, not in either caller.
2. `test_check_sizes_write_tree.py` is 49 lines and owns the `>= 50` name pins; any new >= 50 file
   or line added to it means re-running `check_sizes.py --write <paths>` and moving both hashes.
3. A real train must be proved against a scratch bare remote (`--remote /tmp/... --base 34d5c55b4`)
   with `--suite-cmd` faked; never land `land-suite`/verify-fast in a lane and never push origin.

## Scratch train proof (end-to-end)

Scratch bare remote `/tmp/lttp-scratch/remote.git` (origin untouched) with floor `34d5c55b4`, the 4
trainable lanes, real merges + real per-branch `verify_changed`/`check_sizes`, fake `suite` (a valid
receipt, since `land-suite` is the lander's and never run in a lane) and `rederive`/`floor`/
`tip-audit`/`own-tests` `true`. Tree `/var/folders/.../T/land-train-hyj1ss_m/tree` had `.env`,
`frontend/node_modules`, `harness-local/corpus`, `harness-local/AGENTS.md`, `harness-local/review`
all PRESENT. Measured in that tree:

- `scripts/tests/test_check_search_truth.py` -> **7 passed in 0.36 s** (the 6 reds from the
  unprovisioned 2-lane train are gone).
- At the dead-code-prune-1 merge, `verify_changed --base 34d5c55b4 --plan` named `make tests-fe`
  (whole frontend suite; `frontend/src/lib/disclosure.ts` is a frontend deletion the relation
  cannot resolve) plus a 221-file python selection. The train's per-branch `verify_changed` ran
  both stages; the `tests-fe` stage passed (Vitest + Playwright; re-run directly in the same tree:
  `make tests-fe` exit 0, Vitest green, **11 Playwright smoke passed in 12.4 s**). No
  `ERR_MODULE_NOT_FOUND`.
- That 4-lane train still stopped at dead-code-prune-1 with `per-branch proof exit 2`: the
  221-file python selection took just under the 10-min memguard cap (finished, did not timeout)
  and left 3 page-hash tests red (`test_page_hashes.py::test_the_three_cheap_days_still_hash_to_their_baseline`
  and 2 `test_curated_page_compositions.py` days) — a composition/page-hash question, not the
  provisioning defect (the fake `--rederive-cmd true` also skipped derived pins for that scratch run).

A 2-lane scratch train (`coverage-fixture-pollution`, `scrub-home-paths`, same fake suite, remote
`/tmp/lttp-scratch/remote2.git`) is the green end-to-end run: **exit 0 in ~37 s** — merged both
lanes with real per-branch `verify_changed`/`check_sizes`, committed the fake suite receipt alone
(`evidence/suite_green.json`), pushed `412164c44f9dc47c29ca7602b246031205e5385c` to the scratch
remote (`ls-remote` == tree HEAD). Its tree had `.env`, `frontend/node_modules`,
`harness-local/corpus|AGENTS.md|review` all PRESENT and `scripts/tests/test_check_search_truth.py`
**7 passed in 0.40 s** (with `rg` on PATH; a stripped PATH without `rg` fails 6, the test's own
prerequisite). Origin `land/final5` stayed at `34d5c55b4`; both scratch train trees removed.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief named `scripts/land_train.py`, `scripts/verify_commit.py`,
  `.worktreeinclude`; read them directly).
- `make explain ARGS=<gate>` — not_used (no gate red needed decoding; the scoped reds named their
  own files; I read `explain.py`'s header only).
- `make cost CMD=… ARGS=--cap` — not_used (verify-changed printed its own caps; the one expensive
  command was the scratch train's per-branch, which reported its own memguard cap).
- `make verdict` — not_used (no pre-existing-red question: the owning tests ran green before the
  change and the scoped suite is direct).
- `make lanes CLAIM=… LANE=…` — not_used (single-lane worktree).
