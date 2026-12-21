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
  Read it from the main checkout's `harness-local/agent-workflow/`.

## Dead ends and prices

- First red proof left `guard: ""` in the runtime test, which ran `pytest "" ...` and collected the
  whole tree: **175 s** for a proof that should take <1 s. Fixed with `class_problems(document) == []`
  as the runtime test's precondition — same red, fast.
- `make verify-docs` fails at `harness.py scrub` on **3 pre-existing** tracked findings
  (`evidence/worklogs/lanes/arm-b1.md:23`, `test-value-queue.md:111`,
  `scripts/tests/test_arm_trace.py:75`, all present at `522b01138`), not on this diff. Its other
  steps (`check_doc_headings`, `check_doc_freshness`, `vocab`, `harness_docs`) are green.
- My REVIEW.md rule pushed the page from 8017 B to 8871 B, and the TL;DR later added makes
  the tip 9,232 B (over the 8192 B read cut, with TL;DR — `harness_docs.py` exits 0 clean).
  Pushing a page past the cut is a defect of its own; `harness_docs.py` exits 0 while warning,
  which is why I read its line. Pass 2 restored the blank line before "The lander runs …" and
  added the class-marker rule (page 9,496 B, TL;DR still present, harness_docs 0).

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
- The rule does not force the manager to add a row when the reviewer writes a class: pass 2
  closed this — every follow-up carries `class: <name>` or `one-off: <why>`, and `--check` exits 1
  (`CLASS WITHOUT A ROW`) when a named class has no row in `scripts/defect_classes.json`.
- `verify-docs` scrub findings at base are a real red for anyone touching docs; reproduce or fix
  them in their own lane.

## Estimates

- ~30 min total (evidenced: ~24 min clock, 3 commits), plus ~15 min on pass 2.
- Guard run cost 3.5 s for 4 rows (evidenced), scales linearly with rows until one pytest run
  becomes the bottleneck (~1.5 s/row).

## Pass 2 (blind review `e0acc40e`: trustworthy with the stated gap)

- Rebased onto `origin/land/final5` `42680a27b` (STATE.md conflict resolved to this lane); census
  re-derived: tip-audit docs 2→3 / records 9→11 / total 45→48, projection §6 row + consumer sum 252→255.
- `scripts/review_verdict.py`: every follow-up now needs exactly one of `class` or `one-off`
  (missing/both/empty reds `BAD VERDICT FILE`); `--check` reds `CLASS WITHOUT A ROW` when a named
  class is absent from `scripts/defect_classes.json` (falsifier: unknown class → 1, known → 0,
  one-off → 0). REVIEW.md paragraph + blank line restored; worklog home path removed.
- `class_problems()` now guards `measured: {at, base}` and ISO `since` dates (falsifiers red).
- Owning tests 53 passed (defect_classes + defect_corpus + review_verdict); parity trio 76;
  ruff/format/pyrefly 0; check_sizes --changed 0 over; doc checks 0; scrub 3 pre-existing only.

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
{"t": "2026-12-16T11:06:07-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-docs", "exit": 1, "why": "scrub red on 3 pre-existing tracked findings, not this diff"}
```
