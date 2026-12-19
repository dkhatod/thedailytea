# STATE — lane/curated-more-source-truth-1

- Worktree /tmp/wt-more1 from lane/curated-oracles-repin-1 @ d04faa03d (corpus present).
- DONE: legacy closing restore in book.py (close_pages before More + move_close ending; desk path keeps more_ending); test re-pin theverge 14 -> 18 with why marker; phone back-cover 17-row pin; worklog written.
- Tests: owning files 10 passed in 670.47 s untimed (pre-code-refactor equivalent); fast book/more handle/page hashes 35 passed; composition oracle 6 passed 171.56 s; mutation proof 2 failed 16 == 17.
- Checks: sizes 0 over (book 651/651, test 186/186); comments 0 unmarked; static_delta PASS; context-map green; rederive clean.
- Next: commit, re-run owning files at final sha, verify-static-changed BASE=d04faa03d, seam, rederive on clean tree, worklog_lint, tip_audit.
