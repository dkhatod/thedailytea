# STATE — lane/workflow-eval-truth-1-pass3

## Done
- `evidence/workflow/superseded_lanes.json`: every one of the 14 rows now carries `by_sha`
  (the replacement's reviewed full sha: 9436a19a0…, 8df09e31c…, d2f6fc44d…, 0b9c59888…,
  102cb490f…, 624f7ed18…, 945a819b9…, 694a07d8c…, 5b7a9682e…, d738f8433…, a17500e63b3…,
  d029e2104fe…) and the note states the proof. All 14 verified ancestors of `8b4a44baa` and
  equal the replacement's `reviews/<by>.json` sha.
- `scripts/workflow_eval_evidence.py`: `_replacement_merge(..., by_sha)` proves the recorded sha
  by `git merge-base --is-ancestor` (a wrong recorded sha returns "" rather than falling back);
  rows without `by_sha` keep ref/review fallback. `_has_word` and the `_landed_named` token
  pattern include `_` in the token class.
- `scripts/tests/test_workflow_eval.py`: shipped-ledger test asserts every row has `by_sha` and
  proves it; new test proves a recorded `by_sha` with no ref/review and that a wrong recorded
  sha does not fall back; new `_has_word` underscore test. Normal worktree 21 passed; fresh-clone
  sim (only `refs/heads/land/final5`, no `harness-local`) 20 passed, 1 skipped.
- Docs: `docs/harness/WORKFLOW-EVAL.md` ledger paragraph (recorded `by_sha` proof + fallback).
- Pass-2 worklog §3 count line corrected to 4 -> 2 awaiting_rereview / 14 superseded / 0 unverified
  at the 177-review set.
- Shared snapshot resynced with `workflow_eval --write` (as_of 2026-12-18T22:37:42Z, tip
  8b4a44baa, snapshot 2026-12-18T223742Z); hygiene alert whys now match the rules re-measure.
- Worklog: `evidence/worklogs/lanes/workflow-eval-truth-1-pass3.md`.

## Checks at the final tree
(pending final run; see report)

## Next command
Land the lane (no merge/push here). The lander runs `make land-suite` and may re-run
`workflow_eval --write` if the floor moves.

## Last thing that worked
Fresh-clone sim `/tmp/wet1p3-sim2` at `ffb972c8b`: 20 passed, 1 skipped; `workflow_eval --check`
exit 0.
