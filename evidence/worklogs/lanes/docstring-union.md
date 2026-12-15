# docstring-union — the work log (path, not result)

**Lane:** `land/docstring` · worktree `/tmp/wt-docu` · base `6d503521b` (== `origin/land/reviews`
at land time) · merge commit **`72976fc9f`** · reds commit `945591c39`.

**Why the lane existed:** `lane/selftest-truth2` (`5260068ca`) was blocked on one docstring hunk in
`harness/core/selftest.py` — the branch's five scan-scope sections against HEAD's `home.HOME_ENV`
paragraph. The brief called it "one hunk, five minutes". It was one hunk and four findings.

## What the merge actually was

| file | conflict | resolution |
| ---- | -------- | ---------- |
| `harness/core/selftest.py` | docstring, lines 33–71 | union: HEAD's `home.HOME_ENV` paragraph **and** the branch's five sections. The branch's `TDT_VISIBILITY_HOME` spelling is the name the 14 Dec defect retired, so HEAD's sentence wins the one place the two collide and nothing else was deleted |
| `harness/selftest.toml` | `[[instrument]]` rows | union: HEAD's `claims` row (graded on `--score`, with its four-line reason) + the branch's `reviews`/`facts`/`life` rows. The brief said "nothing else conflicts"; this one did, and it is the same union |

`land-reviews`' conflict copy (`/tmp/selftest-truth2-conflict.py`) still had `TDT_VISIBILITY_HOME` on
the branch side. Keeping HEAD's paragraph is why the merged docstring never mentions the retired
spelling except as the thing that was fixed.

## Four things the brief did not predict

1. **The widened scan found `scripts/ops.py` on its first run** — `UNREGISTERED (new)`, exit 1. `make
   ops` is a real recipe, so the file is a command by the branch's own rule. It got a
   `[[registered]]` row: a row that runs the night loop inside a 90 s gate is exactly the suite the
   docstring says this gate exists to avoid. `ARGS=--dry-run` is named in the row as the cheap probe
   a later lane could judge it with.
2. **The union took `harness/core/selftest.py` to 721 lines against a 700 budget.** The branch had
   landed at 698 *because it dropped HEAD's `_lake_env` paragraph*; a merge keeps both sides, so the
   number came back. Compressing was not an option and raising the ceiling is forbidden, so the file
   split the way the branch's own `registry.py` docstring says to: `Report`/`render` moved to
   **`harness/core/selftest_page.py`** (123 lines, `selftest.py` → 624). Runtime imports point one
   way — `selftest` imports the page, the page types against `selftest` under `TYPE_CHECKING`.
3. **The branch carried 5 E501, 1 unused import and 2 `ruff format` diffs.** Fixed mechanically in
   the merge commit so the landing introduces no static failure of its own.
4. **`selftest-manifest-registers-an-absent-instrument` was not in `evidence/reds.jsonl`** — the
   phantom `who` row lived in LAW-QUEUE §46 and nowhere a gate reads. Filed and closed in the same
   commit with the test that now guards it, rather than closing an id that did not exist. And
   `selftest-scan-harness-only` had been filed with the name of a test that never existed
   (`test_the_scan_sees_a_command_at_every_depth_and_under_scripts`); the row now points at the test
   the landing wrote, `test_a_script_a_recipe_runs_is_a_command_the_scan_sees`, and says so.

## Proof

* `make selftest ARGS=--allow-dirty` → **exit 0**, `7 instruments · 7 answer · 7 refuse · 5 invoked ·
  2.8 s · 31 registered, not judged`; `NOT ON THIS TREE (2)`: `census`, and `who` with the retirement
  paragraph; four `EXCLUDED` families each with their matched paths; **no `UNREGISTERED` line at
  all** (the page omits it when empty).
* `harness/tests/test_selftest.py` → **41 passed**. The registry six by name: `test_every_entry_point_
  on_disk_is_registered_in_the_manifest`, `test_a_script_a_recipe_runs_is_a_command_the_scan_sees`,
  `test_a_row_for_a_script_that_is_not_on_the_tree_is_a_phantom_red`,
  `test_an_unlanded_name_that_is_on_the_tree_is_a_phantom_red`,
  `test_an_exclusion_that_matches_nothing_is_a_phantom_red`, `test_no_phantom_on_this_tree`.
* `static_delta --base 6d503521b --only format --only ruff` → **PASS**, 0 introduced. Against
  `1084f1eaa` it reports one: `backend/app/curated/contracts/picture_marks.py|E501`, a file that did
  not exist at `1084f1eaa` and that carries the same E501 at my base (`git show 6d503521b:… | ruff
  check -` → 2 errors). A `land/reviews` lane's, reproduced on the base.
* `check_sizes --changed 6d503521b` → **0 over budget, 0 over ceiling, exit 0**. The brief's
  `--changed 1084f1eaa` shows one over: `backend/app/curated/flow/pieces.py` 701 vs budget 694 — 701
  lines at `6d503521b` too, so it predates this landing.
* `make explain` → `0 unclassified` (33 gates, 73 targets, 24 with an entry, 1 alias, 48 non-gate).
* `make reds` → `13 open · 17 accepted · 10 fixed`, exit 1 for one `STILL RED` and nine `UNTRACKED`
  rows in `scripts/tests` that are **identical at `6d503521b`** (dumped both and diffed; base says
  `13 open · 18 accepted · 8 fixed`). Not this landing's; reproduced on the base per AGENTS.

## Handoff

What I would put on screen at the start: `land/reviews` moved twice under this lane
(`1084f1eaa → 6d503521b`) and both `static_delta` and `check_sizes` must be read against the
**newest pushed head**, not the brief's base, or you spend the first ten minutes chasing another
lane's E501 and 7 lines of 701. Second: the branch was green at 698 lines only because it had
dropped HEAD's `_lake_env` paragraph — any merge of both re-breaks the 700 budget, so expect the
split, it is not a surprise you caused. `make reds` exits 1 on this tree for `report-page-stale` and
nine `scripts/tests` rows; do not read that as yours without diffing the two dumps.

Cost more than one command: `make reds` needs a commit to speak (it exits 2 on a dirty tree), so the
register row always lands in a second commit; and `check_sizes --changed <base>` is silent about
whose growth it is unless you also ask the base commit for the file's line count.

**Commands run, in order, capped at 300 s each** (`perl -e 'alarm shift; exec @ARGV' 300 …`, log
`wc -c`-checked before any green was trusted): `git coworktree add` · `git merge --no-ff` ·
`tomllib` load of the manifest · `make selftest ARGS=--allow-dirty` ×3 · `pytest
harness/tests/test_selftest.py` ×4 · `check_sizes --changed 1084f1eaa / 6d503521b` · `static_delta
--base 1084f1eaa / 6d503521b` · `ruff check` + `ruff format` · `make explain` · `make reds` ×2 ·
`pytest scripts/tests/test_lanes_claim_verbs.py` (both trees, to reproduce). Skipped: `make
cost` (no selection worth pricing — the gate is 3 s), `make verify-full` (the brief's four checks,
and the merge touches no backend surface).
