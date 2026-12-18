# STATE — lane docs-scrub-pre-existing-2

**Status: work in progress on branch `lane/docs-scrub-pre-existing-2` (no merge, no push).**
Base: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-dsp2.
Brief: harness-local/agent-workflow/briefs/docs-scrub-pre-existing-2.md.

## What is done
- Floor scrub had 3 findings, not the brief's 2: two home paths in
  `evidence/worklogs/lanes/curated-prune-axes-trials-pass2.md:13,14` and the synthetic
  fixture address in `harness/report/test-taxonomy-queue.json:11954` (pending lane
  `lane/docs-scrub-pre-existing-1`'s allowlist was not on this floor). Redacted the two
  worklogs to ~/ and `$HOME/`; carried the reviewed allowlist hunk from b6d1e287b
  (emails.py / scrub.py / test_scrub_reserved.py) so this branch stands alone.
- Redacted `evidence/worklogs/lanes/ci-owner-tests-red.md:39` (`unix://$HOME/...`) and
  narrowed `URL_PREFIX` to require a host, closing the `unix://`/`file://` exemption hole.
- Added `harness/tests/test_scrub_url_path.py` (URL positive, unix/file near-miss,
  worklog guard) and a `personal-home-path-in-worklog` row in `scripts/defect_classes.json`.

## Next command
Write the worklog, run rederive at the final tree, then sizes/static/seam/tip-audit/log-lint.

## Last thing that worked
`uv run harness/bin/harness.py scrub` -> scrub clean (exit 0); 16 scrub tests passed.
