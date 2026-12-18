# STATE — lane docs-scrub-pre-existing-2

**Status: complete on branch `lane/docs-scrub-pre-existing-2` (no merge, no push).**
Base: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-dsp2.
Brief: harness-local/agent-workflow/briefs/docs-scrub-pre-existing-2.md.
Review input: harness-local/agent-workflow/reviews/docs-scrub-pre-existing-1.json (followups 1-2).

## Completed
- Floor scrub had 3 findings, not the brief's 2: two home paths in
  `evidence/worklogs/lanes/curated-prune-axes-trials-pass2.md:13,14` and the synthetic
  fixture address in `harness/report/test-taxonomy-queue.json:11954` (lane 1's reviewed
  allowlist was pending, not on this floor). Redacted the two worklogs to ~/; carried the
  reviewed allowlist hunk from b6d1e287b (emails.py / scrub.py / test_scrub_reserved.py).
- Redacted `evidence/worklogs/lanes/ci-owner-tests-red.md:39` to `unix://$HOME/...` and
  narrowed `URL_PREFIX` to require a host after `scheme://`, closing the unix:// and file://
  exemption hole; `https://host/path` stays exempt.
- Added `harness/tests/test_scrub_url_path.py` (URL positive, unix/file near-miss, worklog
  guard) using the proc seam (spawn counter back at pin 112), and a
  `personal-home-path-in-worklog` row in `scripts/defect_classes.json`.
- Untracked the accidental `frontend/node_modules` symlink and made the ignore rule match
  `node_modules` (file or dir), so census wall inputs stay host-independent.
- Worklog: `evidence/worklogs/lanes/docs-scrub-pre-existing-2.md`.

## Next command
None in this lane. Lander: resolve derived files on the merge commit and re-derive;
suite_green receipt belongs to the lander.

## Last thing that worked
`uv run harness/bin/harness.py scrub` -> scrub clean (exit 0); 16 scrub tests passed;
`rederive.py` unchanged at the lane tip; `tip-audit --require-tip` 82/83, 1 red (stale
suite receipt), 0/4 walls stale.
