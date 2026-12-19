# STATE — lane/comment-pins-rebaseline-1

## Done (all committed on lane/comment-pins-rebaseline-1, base 746ebe584)
- `a01766302` **owner-approved one-time rebaseline** (`docs/decisions.md`, 18 Dec 2026):
  `scripts/comment_pins.json` backend 10 200→9 124, scripts 3 988→4 347, harness 2 388→2 426,
  evidence 14→38, frontend 6 234→5 668, other 470→477 (tree 23 294→22 080). Whole-tree
  `check_comments.py` exit 0. Direct data edit: `--write`'s raise refusal untouched, guarded by
  `test_whole_tree_write_refuses_a_raise_on_any_row`; docstring rows guarded by
  `test_docstring_counts_match_the_shipped_pins` (27 passed, 0.46 s).
- `c8c3fe291` **the gate now runs in CI**: `scripts/land_check.py` eighth stage `comments`
  (`check_comments.py` whole tree, 2.0 s, before the pins); eight-stage prose updated in
  land_check/land_train/explain tables/Makefile/verify.yml/HOWTO-tooling; new test pins the stage
  argv to the whole-tree form. Found: `check_comments.py` whole-tree lived only in
  `make verify-static`, which no CI job and no floor verb called — the cause of the +428.
- `f69410109` sweep: this lane deleted three unmarked comments of its own, so
  `--write --area scripts` lowered 4 347 → 4 344; docstring rows follow (22 077 / 16 409).
- Worklog: `evidence/worklogs/lanes/comment-pins-rebaseline-1.md` (log-lint 0 red).

## Next command
- `uv run python scripts/context_map.py --write` (LAST), then `uv run python scripts/rederive.py`,
  commit, then the gate battery on the final tree (`make verify-changed BASE=746ebe584`,
  `static_delta --base 746ebe584`, `check-sizes-changed`, seam, `tip-audit --require-tip`).

## Checks so far (at c8c3fe291/f69410109)
- `check_comments.py` exit 0; `--changed 746ebe584` 0 added / a probe unmarked comment reds (exit 1).
- 100 passed: test_check_comments, test_land_check*, test_explain_targets, test_land_train.
- `make check-sizes-changed BASE=746ebe584`: 9 files, 0 over budget, 0 over ceiling.
- `static_delta --base 746ebe584`: PASS (new 0, pre-existing 0, fixed 0).
- seam: no seam touches. Doc sweeps (headings/freshness/citations): green.

## Open question
- None blocking. The 18 Dec `OWNER_TESTS_CAP` decisions entry's "other six stages" now reads
  "other seven"; noted in the new decisions entry rather than rewriting a dated record.
