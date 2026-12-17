# Lane land-train — state

`scripts/land_train.py` + `make land-train LANES="lane/a lane/b"` on `origin/land/final5` =
`c7178e1f5` (my base). Worktree `/tmp/wt-landtrain`; branch `lane/land-train`; worklog
`evidence/worklogs/lanes/land-train.md`. No merge, no push.

What is built: the train plans first (every lane's `review_verdict.check`, branch ref, skip if
already an ancestor, `merge-tree` predicted conflicts), refuses the whole train on a missing
verdict (exit 2) or `blockers` (exit 1, lane + count), merges `--no-ff` in order, resolves
derived-only conflicts (`DERIVED` = rederive outputs + receipt) and `STATE.md` (`TRAIN_OWNED`)
mechanically then re-derives, stops naming the lane + files on any other conflict at the last good
merge, runs `verify_changed` + `check_sizes --changed` per branch, then at the tip `rederive` ->
`land_check.run_suite` once -> receipt alone -> floor check -> tip-audit -> remote-at-floor guard
-> fast-forward push -> ls-remote == pushed sha -> tip-audit + owning tests again. 18 tests in
`scripts/tests/test_land_train.py` with injected command seams and a temp git repo + bare origin.

Findings to report: `land_check.suite_argv` is not on this base (unlanded lane/land-suite-parallel)
so the train calls `land_check.run_suite`; `STATE.md` conflicts on 22/25 queued lanes (train-owned
now); `docs/projection-layer-design.md` 15/25 and `test_check_sizes_write_tree.py` 5/25 still stop
the train (pass-2 work); `docs/concepts.md` is a generated pin missing from `rederive.py`.
`evidence/projection/census.py`'s `CLASSES` moved to `census_classes.py` (929/929 budget, split
per its recorded debt reason).

Checks so far at this tree: `static_delta --base c7178e1f5` PASS (0 new, 0 pre-existing);
`check_sizes --changed c7178e1f5` 0 over budget (census.py 782 lines named debt, was 929);
walls re-read green (sabotage 43/43 BITE, parameter-proofs 17/17, scenarios 49, parity 76);
18 land-train tests + 307 owning tests green after the last fixes.

Next: final commit of the three land-suite reds' fixes -> `rederive.py` -> commit pins ->
`make land-suite` -> commit receipt alone -> `make tip-audit ARGS=--require-tip` -> report.
