# lane/defect-classes — the class step closes the review loop

**Base:** `522b01138` (`origin/land/final5`). **Branch:** `lane/defect-classes` in `/tmp/wt-dcls`.
**Reckoning:** ~24 min, 3 commits, 2 files new + `REVIEW.md` + `STATE.md` + this log.

## Where I started

Read the brief's loop: verdict JSON `followups` → `FOLLOWUPS.md` → fix; the missing step is
*class* → guard. Existing machinery (`scripts/defect_replay.py` + `defect_corpus.json`) replays
historical `fix:` shas and cannot represent a class that has no commit — so the class step is
**data + a test**, not a replay entry. Chose `scripts/defect_classes.json` (data, beside
`size_budgets.json`) and `scripts/tests/test_defect_classes.py` (gate) rather than a new
`scripts/*.py`, because a new script moves `test_script_cli_imports.py`'s pinned population
(169) and the reachability census for no gain.

## Recon that paid

- The brief's candidate nodeids were all real at the tip: `test_taxonomy.py::test_a_queue_built_without_the_cost_signal_reds`,
  `test_config_explain.py::test_the_printed_env_names_are_the_ones_settings_reads`,
  `test_explain_provenance.py::test_every_target_has_one_row_and_no_row_is_a_ghost`,
  `test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now`,
  `test_check_sizes_write.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget`.
  Four are rows; the fifth (pin-stale) was verified green and left for the manager to classify.
- `harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner`
  red on my first draft (`subprocess.run` under `scripts/`) — fixed with `harness.core.proc.run`;
  the parity trio is 76 passed after.
- `make brief-check` refused `FOLLOWUPS.md` as ABSENT in the worktree: it is untracked workspace
  (`harness-local/agent-workflow/FOLLOWUPS.md` in the main checkout), not a tracked premise.
  Read it from `/Users/dkat/Documents/cs/tea-pgstack/`.

## Dead ends and prices

- First red proof left `guard: ""` in the runtime test, which ran `pytest "" ...` and collected the
  whole tree: **175 s** for a proof that should take <1 s. Fixed with `class_problems(document) == []`
  as the runtime test's precondition — same red, fast.
- `make verify-docs` fails at `harness.py scrub` on **3 pre-existing** tracked findings
  (`evidence/worklogs/lanes/arm-b1.md:23`, `test-value-queue.md:111`,
  `scripts/tests/test_arm_trace.py:75`, all present at `522b01138`), not on this diff. Its other
  steps (`check_doc_headings`, `check_doc_freshness`, `vocab`, `harness_docs`) are green.
- My REVIEW.md rule pushed the page from 8017 B to 8871 B, over the 8192 B read cut and without a
  TL;DR — `harness_docs.py` warned; added the TL;DR. Pushing a page past the cut is a defect of
  its own; `harness_docs.py` exits 0 while warning, which is why I read its line.

## What I could not find

- No existing nodeid-checker helper to reuse: `test_value.py` reads a cached collection of every
  test (slow, and cached under `.cache/`). AST + one `pytest` over the actual guard nodeids is
  smaller and proves the guard runs, not just that a name exists.
- `scripts/defect_replay.py`'s `corpus_problems()` checks historical shas; a class has no sha.
  Deliberately not merged into the corpus shape.
- A `gate` field (`file:line`) was left out of the row shape: line numbers rot and nothing would
  test them; the guard nodeid is the one verifiable pointer.

## Where I waited

- One slow first red proof (above), otherwise no blocking waits.

## One deletion I believe in

- Deleted the local `pytest_raises_json_error` context-manager doodle in favour of `pytest.raises`
  (smaller, one less name).

## Next lane, three lines

- Migrate older class rows from `FOLLOWUPS.md` (`walk-half-fixed` suppressions-only,
  `pin-stale` `PINNED_WRITTEN_50`, the `env-claim` "2 of 30 fields" gap) into the file — each needs
  its guard nodeid re-verified at the tree it lands on.
- The rule does not force the manager to add a row when the reviewer writes a class: a `--class`
  mode in `review_verdict.py --followups` could, but that changes a script whose population is
  pinned. Ask the owner first.
- `verify-docs` scrub findings at base are a real red for anyone touching docs; reproduce or fix
  them in their own lane.

## Estimates

- ~30 min total (evidenced: ~24 min clock, 3 commits).
- Guard run cost 3.5 s for 4 rows (evidenced), scales linearly with rows until one pytest run
  becomes the bottleneck (~1.5 s/row).
