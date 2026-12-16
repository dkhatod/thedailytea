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

## Pass 2 — the lake schema fix and the rebase onto a moved `land/final5`

**Base moved.** `origin/land/final5` fetched at `97479997c` (the brief named `42680a27b`). Rebasing
`fbd312df5..lane/knob-rename` hit 10 conflicts across 6 of the 11 commits: `STATE.md`,
`docs/projection-layer-design.md` (x2), `scripts/tip_stamps.json` (x2), `harness/report/report.{html,md}`
(x2), `evidence/projection/census.json`. Resolved by keeping the rename where it collided and
re-deriving every generated pin at the merged tree (`census.json`, the projection doc's orphan and
consumer counts, report page, wall stamps); post-base living `knob-proofs` mentions in
`.github/workflows/nightly.yml` and `harness/tests/test_nightly_jobs.py` were renamed too.

**The gap that was real.** The rename changed `env_snapshots.knobs` to `parameters` in the DDL with
no migration and no `SCHEMA_VERSION` bump: on a v2 lake the readers raised `BinderException`,
positional ingest silently wrote the old column, and old→new `merge_lake_file` intersected the two
names to nothing and skipped the table. Fixed at the cause: `SCHEMA_VERSION = 3` (a v2 reader
merging a v3 lake would silently drop every env row, so the bump makes it refuse), a guarded
`RENAME COLUMN` in `schema.apply_column_renames` (DuckDB has no `RENAME COLUMN IF EXISTS`) run on
writable connect, federation aliasing `knobs AS parameters` for an older source, and a named-column
ingest INSERT. Reads still never migrate (the existing reports doctrine); the doc names the
rebuild path. Budgets forced prose re-wrapping in the four touched modules (no ceiling raised).

**Red then green.** New v2-lake fixture (current shape with `parameters` renamed back to `knobs`,
stamp `2`): 3 tests failed before the fix (migration left `knobs`, repair reader hit the binder
error, merge returned `env_snapshots=0`) and passed after (migration preserves the row and stamps 3,
ingest writes `parameters`, `parameter-flips` renders, merge maps `knobs` into `parameters`).

**Checks at `dac9ddbb8`.** lake suite 543 passed / 1 skipped; spot tests 167 passed; parity trio 76
passed; ruff check 0, format 0, pyrefly 0; `check_sizes --changed land/final5` 0 over budget;
`report.py --check` 0; `tip-audit --require-tip` 60/60 at a clean tree.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T11:30:21-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -l -i knob", "exit": 0, "why": "recon: 208 tracked files carry the token"}
```
