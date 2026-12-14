# STATE — lane/no-compat

**Branch:** `lane/no-compat` off `land/queue` @ `3796715ab` (44 commits ahead of
`feat/postgres-slices-a-f` @ `27c2b20dc`, so land/queue is the base). Worktree `/tmp/wt-nocompat`.

## Next command

```
cd /tmp/wt-nocompat && uv run python scripts/harness_docs.py && uv run pytest scripts/tests/test_harness_docs.py -q
```

Both green as of the last commit. `harness-docs: 18 old paths stay deleted · 11 pages under the
8192 B read cut · 7 over it with a TL;DR`, `10 passed`.

## Status at this commit

- **Sweep 1 (pointers): DONE.** 18 old paths deleted, references 163 → 0 live, guard asserts
  absence (`scripts/harness_docs.py`), tests rewritten (10), `static_delta --base 1084f1eaa` PASS,
  `check_sizes --changed 1084f1eaa` 0 over budget.
- **Sweep 2 (legacy rows): NOT PRESENT as briefed** — `lake_receipts.py` has no `schema` token,
  `harness/session/` is on unlanded `lane/session-adapters`. The one real legacy reader
  (`test_coverage.runner IS NULL` → `'pytest'`) is **KEPT** with the reason in the work log: 0
  rows here, silent mis-attribution elsewhere, and its marker would be a 6th code path.
- **Sweep 3 (retired-target aliases): NOT PRESENT** — `lane/harness-audit` is not landed; the
  census on this base is `63 targets · 0 unclassified · 0 duplicated · 1 alias`, and the alias is
  `docs` = a composer of two live targets, not a retirement shim.

## The one thing a successor must not redo

`docs/harness/` was a **stale snapshot** of the standard; `harness-local/agent-workflow/` held the
fresher copy (MANAGER.md +91 lines, including the §Break-first ruling). Promoting first was the
whole job. Do not "restore" an old path to make a reference resolve — the guard is now red on
exactly that, and it is right.

## Last thing that worked

`uv run python -m harness.scorecard --capture && uv run python -m harness.scorecard` — re-takes
the study table from `docs/harness/STUDIES.md` and re-renders the page, which is how the 21
scorecard findings became 0 without touching a rendered file by hand.
