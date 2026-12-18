# STATE — lane ci-owner-tests-timeout-1

**Status: implemented on branch `lane/ci-owner-tests-timeout-1` (no merge, no push).**
Floor: origin/land/final5 @ 3b048f13b. Worktree: /tmp/wt-cot1.
Brief: harness-local/agent-workflow/briefs/ci-owner-tests-timeout-1.md.

## What changed
- `scripts/impact_deletion.py`: `renames()` reads `git diff -M --name-status --diff-filter=R`;
  `deletions()` passes `-M`; `gone()`, `with_moved_naming()` and `deletion_sentence()` own
  the moved/deleted path attribution. A renamed-away path's stale importers (still naming the old
  path at HEAD) now seed beside the new path's closure; a true removal with no namer keeps the
  deletion fallback (the sentence is decided from the deleted paths' own namers before moved
  namers seed).
- `scripts/impact.py`: 697 lines (was 698 at floor; ceiling 700 untouched) — calls the helpers,
  names the `rename (N moved path(s))` clause, docstring updated.
- `scripts/tests/test_impact_base.py`: red-first tests for the pure rename mapping, the stale
  importer, a true removal with and without a rename beside it, and a stale rename importer not
  answering for a true deletion.
- `docs/testing-visibility.md`: the ladder paragraph says a rename is mapped old -> new, not
  "not inferred".
- `scripts/sabotage_catalogue_edges.py`: five RENAME_ENTRIES mutation rows (one per new guard in
  test_impact_base.py; unproved pin stays 6); `pyproject.toml`: dropped deleted app.composition /
  app.rankers from the telemetry contract (pre-existing floor red at 3b048f13b, 1 BASELINE RED).

## Numbers (evidenced)
- Pure rename scratch commit (`9cbc70195` on floor: `git mv flow/cuts.py cut_tables.py` +
  `book.py` import line) vs 3b048f13b: 295 files; before and after the fix the same 295 files
  (the fix does not shrink the honest closure: git already reported R100, so `removed == []`
  and nothing seeded the old path; 295 is the reverse closure of `flow/book.py` through
  `flow/__init__.py`). Tests on a fresh clone: 2648 collected (2178 passed, 453 skipped,
  13 pre-existing base failures, 4 xfailed) in 141.21 s pytest / 151.26 s wall at 4 workers on a
  laptop-shared clamp of 2, peak RSS 1.32 GB (`/tmp/m1_selection.log`).
- Land-76 tree rename selection: 316 files / 2953 tests (reproduced), still 316/2953 after the
  fix; the lake's killed local run `20261218T142927` (corpus present, 2 workers) hit 600 s at
  543 passed.
- PR base `db5085eb`: `impact.py --base db5085eb` falls back ("deletion: ... is gone") ->
  `make verify-fast`. Fresh-clone 2-worker (laptop-shared) not-slow suite: 71% in 880 s under
  load 33-42 (alarm-killed, `/tmp/m2b_fullsuite.log`); the 4-worker CI-profile measurement is in
  the worklog. `land_check.py`'s 900 s cap was NOT edited and `Makefile` `TIMEOUT` was left
  at 600 s (a CI-only 1200 s attempt was reverted: the fresh-clone selection is 141 s, four
  times under the guard, and a Makefile edit invalidates all four wall certificates).

## Next command
Commit this tree, then `uv run python scripts/rederive.py` (re-reads the walls our input moved)
and commit `scripts/tip_stamps.json`, then run the final scoped checks.
