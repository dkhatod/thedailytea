# knob-rename — `knob` → `parameter` in living code, docs and the wall

**Where I started.** `origin/land/final5` fetched at `fbd312df5` (the prompt named `4faad4ca5`;
the fetch had moved it). Worktree `/tmp/wt-knob-rename`, branch `lane/knob-rename` (an old
branch of that name at `3965f73b2`, 1262 commits behind, was renamed `lane/knob-rename-tdt-ns`).

**Recon that paid.** `git grep -l -i knob` → 208 tracked files; token census (`knobs` 136,
`knob-proofs` 77, `knob_proofs.py` 53, `AccentKnobs` 19, `NEUTRAL_KNOB` 13, `MODAL_KNOBS` 15);
`git ls-files | grep -i knob` → 11 files to `git mv`. Exclusions: `docs/adr/*` (10),
`docs/archive/*` (1), `evidence/worklogs/lanes/*.md` (8), `evidence/reds.jsonl` (1) — historical
records, left untouched and listed in the report.

**Recon that did not pay.** None wasted; the `census.py` CLASSES path and `size_budgets.json`
key list were read before editing, which is why the renames stayed consistent.

**Dead ends and their price.**
- `ruff format` / `ruff check --fix` wrapped long lines after `knob`→`parameter` grew them by 5
  chars; 31 files went over their recorded `size_budgets.json` budgets. A naive comment/docstring
  wrapper also lost `#` on continuation lines (syntax errors, caught by ruff, reset hard). Fixed
  by rewrapping prose within the existing line counts; `check_sizes --changed fbd312df5` → 0 over.
- `land/final5` local branch pointed at a stale commit (`45e0668f2` then `45e0668f2`-like); the
  lane's base is `fbd312df5` and `origin/land/final5` moved to `522b01138` during the lane. All
  checks are against `fbd312df5`, the tree the lane branched from.

**Could not find.** `docs/harness/STANDARD-CHANGELOG*` does not exist on this tree (nothing to
leave). Untracked `harness-local/agent-workflow/briefs/knob-debt.md` is external to the repo;
`scripts/tests/test_brief_check.py` now points at `parameter-debt.md` and skips when absent.

**Waited.** `make walls-refresh` twice (2 m 35 s and 2 m 34 s) because the rewrap moved wall
inputs; `make parameter-proofs` 17 proved / 48.5 s and 55.5 s; sabotage 38/38 93.0 s / 108.7 s.

**One deletion I believe in.** None — the rename removes no code; lingering `knob` in living
code is gone (`git grep -i knob` = only the 20 historical files).

**Next lane.** If you edit a renamed file, keep `size_budgets.json` keys in sync with
`scripts/parameter_proofs.py` / `harness/parameter_proofs.toml` paths; re-run
`uv run python scripts/rederive.py`, commit, then `make walls-refresh`.

**Estimates.** 208 tracked files / 11 renames (`evidenced`: `git grep -l -i knob` + `git ls-files`);
lines wrapped to stay in budget 31 files (`evidenced`: check_sizes output); wall times above
(`evidenced`: logs under `/tmp/knob-inv/`).
