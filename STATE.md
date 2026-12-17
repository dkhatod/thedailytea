# STATE — lane curated-prune-levers-2

**Lane:** `lane/curated-prune-levers-2` @ base `origin/land/final5` = `c7178e1f5`, stacked on
`lane/curated-prune-templates` @ `528fb141b` (merged `--no-ff` first, as the brief says: not in
`origin/land/final5`). **Worktree:** `/tmp/wt-cpl2` · **Branch:** `lane/curated-prune-levers-2`.
**Merge base for checks:** `3b2992c3e` (the stack merge).

**Next command:** re-run the probe (issues 6..10) on the paired scratch DBs after the code edit.

**Open question:** whether the `+0.5`/`+1.0` scale-step prune can be taken without shrinking the
axis allowance (analysed: no — `composed_calls` drops, `layout.candidate_budget` 5 -> 3 and the
editorial trials 10 -> 6/issue; the 14 Dec ruling forbids it; recorded as deferred on the
budget-as-input design).

**Last thing that worked:** post-templates probe on the merged tree: warm issues 1..5 compose p50
9.72 s (load light), families: settle_pinned 3 291 ms/iss, arrangements 2 412, axes_trials 1 222,
crowns_step 439; every unpinned `best_at` chose step 0.0 (24/24 warm, 27/30 with issue 0);
`news:brief_columns` 0 wins / 12 and an exact rank tie + identical papers; crowns' incumbent
`best_at` 20/20 composes exact `(frame, cand, step)` duplicates.
