# STATE — lane/comment-pins-rebaseline-1 — COMPLETE

## Done (base 746ebe584, no merge, no push)
- `a01766302` **owner-approved one-time rebaseline** (`docs/decisions.md`, 18 Dec 2026):
  `scripts/comment_pins.json` backend 10 200→9 124, scripts 3 988→4 347, harness 2 388→2 426,
  evidence 14→38, frontend 6 234→5 668, other 470→477 (tree 23 294→22 080, +428 red → 0). Direct data
  edit: `--write`'s raise refusal untouched, guarded by `test_whole_tree_write_refuses_a_raise_on_any_row`;
  docstring rows guarded by `test_docstring_counts_match_the_shipped_pins` (27 passed, 0.46 s).
- `c8c3fe291` **the gate now runs in CI**: `scripts/land_check.py` eighth stage `comments`
  (`check_comments.py` whole tree, 2.0 s, before the pins); eight-stage prose in land_check,
  land_train, both explain tables, Makefile, verify.yml, HOWTO-tooling; test pins the stage argv to
  the whole-tree form. Finding: the whole-tree pin gate lived only in `make verify-static`, which no
  CI job and no landing-floor verb called — the cause of the +428.
- `f69410109` sweep: `--write --area scripts` lowered 4 347 → 4 344 after this lane deleted three
  unmarked comments of its own (docstring rows follow: 22 077 / 16 409).
- `5b5765f93` worklog + STATE; `d633e841d` context-map (LAST); `f81b2b16c` rederive (scripts
  inventory, census, projection quotes); `78e699a14` wall stamps refreshed at f81b2b16c.

## Checks at 78e699a14 (the tree the receipt names)
- `make verify-changed BASE=746ebe584`: green — 56 of 883 test file(s), 818 passed, 1 skipped,
  0 failed, 456 s, peak 1 243 MB. (First run red on wall-signal only: 4 stale walls → stamps commit.)
- `uv run python scripts/check_comments.py`: exit 0, all six rows at their pins.
- `--changed 746ebe584`: 0 added; a probe unmarked comment reds (exit 1); removing it, 0 again.
- `static_delta --base 746ebe584`: PASS (new 0, pre-existing 0). `check_sizes` whole tree: 0 over
  budget, 29 over ceiling (recorded debt). `check-sizes-changed BASE=746ebe584`: 9 files, 0 over.
- seam: no seam touches. `make log-lint`: 0 red. Doc sweeps: green. `context_map --check`: green.
- `make tip-audit ARGS=--require-tip`: 96/97 — the one red is the lander's suite receipt
  (`evidence/suite_green.json` read at f3dab3b70fdc), which only `make land-suite` at the merge tip
  can refresh.

## Next command
- Owner/lander: review `comment-pins-rebaseline-1`, then land as land-79 (no merge or push by this
  lane), then `make land-suite` at the merged tip for the receipt.

## Open question
- None blocking. The 18 Dec `OWNER_TESTS_CAP` entry's "other six stages" now reads "other seven";
  noted in the new decisions entry rather than rewriting a dated record.
