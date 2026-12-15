# STATE — lane/verdict-seven

**Base:** `49db40b0c` (`land/final5` when the worktree was cut; that branch has since moved to
`d7e06a30a`, so `git diff land/final5..HEAD` lists 15 files that are not mine in reverse).
**HEAD:** `3ee549ac9` — 4 commits, 7 files. **Unpushed.**

**Next command:** nothing owed on the code. `make ops` once the tree is green enough to price;
`--cap` is the one item open and it is owned by `scripts/quick.py`, which this lane was told not to
touch. `tests: uv run python -m pytest harness/tests/test_ops.py harness/tests/test_ops_verdicts.py`
→ 51 pass. `law_check` → 0 reds. `check_sizes --changed --base land/final5` → 7 of mine, 0 over.

**What changed:** every step's verdict is the line its own producer prints (`selftest: exit 1 — 1
red(s)`, `reds: exit 2 — …`, `claims: exit 0 — register sound`, the recipe's `NAME: exit N — legend`,
`life: NOT MEASURED (…)`), keyed by the step's name; the detail is that line verbatim; a step that
prints none and died is `broken`, which halts. The old reader understood `quick:` only and sliced
`tail(4)[:300]`.

**Open questions for the owner.**
1. `--cap` prints `8.2 s of 5 s` and caps nothing (`scripts/quick.py:677` is its only read) — fix is
   in the held file: scale `STAGE_BUDGET` by `args.cap` before the stages run, so the denominator
   is the budget they honour.
2. `status_of` returns `red` for a timeout; §58 says a timeout is `NOT MEASURED`, never red — not
   changed here (out of scope), named in the report.
3. My branch needs a rebase on the moved `land/final5` before it can land.
