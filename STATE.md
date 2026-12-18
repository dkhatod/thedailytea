# STATE — lane/workflow-eval-truth-1-pass3

## Done
- `evidence/workflow/superseded_lanes.json`: every one of the 14 rows now carries `by_sha`
  (the replacement's reviewed full sha) and the note states the proof. All 14 are ancestors of
  `8b4a44baa` and equal the replacement's `reviews/<by>.json` sha.
- `scripts/workflow_eval_evidence.py`: `_replacement_merge(..., by_sha)` proves the recorded sha
  by `git merge-base --is-ancestor` (a wrong recorded sha returns "" rather than falling back);
  rows without `by_sha` keep ref/review fallback. `_has_word` and the `_landed_named` token
  pattern include `_` in the token class.
- `scripts/tests/test_workflow_eval.py`: shipped-ledger test asserts every row has `by_sha` and
  proves it; new test proves a recorded `by_sha` with no ref/review and that a wrong recorded
  sha does not fall back; new `_has_word` underscore test.
- Docs: `docs/harness/WORKFLOW-EVAL.md` ledger paragraph (recorded `by_sha` proof + fallback).
- Pass-2 worklog §3 count line corrected to 4 -> 2 awaiting_rereview / 14 superseded / 0
  unverified at the 177-review set.
- Shared snapshot resynced with `workflow_eval --write` at the final tree (writes latest.md
  + latest.json + a timestamped snapshot; as_of 2026-12-18T22:51:18Z, tip 8b4a44baa,
  snapshot 2026-12-18T225118Z); hygiene alert whys carry the rules re-measure (free_disk_gb
  floor 42.6, worktrees floor 271; live values excluded from `--check` by design).
  `workflow_eval --check` exits 0.
- Worklog: `evidence/worklogs/lanes/workflow-eval-truth-1-pass3.md`.

## Checks at the final tree
- Fresh-clone sim (only `refs/heads/land/final5`, no `harness-local`):
  `pytest scripts/tests/test_workflow_eval.py -q` — 20 passed, 1 skipped (the skip is the
  shared-snapshot copy test, absent by construction).
- Normal worktree: `pytest scripts/tests/test_workflow_eval.py -q` — 21 passed, 0 skipped.
- `uv run python scripts/workflow_eval.py --check` — exit 0, snapshot matches this tree
  (as_of 2026-12-18, tip 8b4a44baa).
- `make verify-changed BASE=8b4a44baa` — green: 32 passed, 0 failed, 0 skipped, 4 test
  files selected.
- `uv run python scripts/check_sizes.py --changed --base 8b4a44baa` — exit 0, 4 changed,
  0 over budget, 0 over ceiling (test_workflow_eval.py 653/700).
- `uv run python scripts/static_delta.py --base 8b4a44baa` — PASS (0 introduced, 11
  pre-existing).
- `uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa` — exit 0, no seam.
- `scripts/rederive.py` — done, every pin matches this tree; walls parameter-proofs 75.2 s
  green, scenarios 7.5 s green at 52e9fef9c.
- `scripts/tip_audit.py --require-tip` — 91/92, 0 of 4 walls STALE; the one red is the suite
  receipt (lander's `make land-suite`).
- `make log-lint` — 0 red (our worklog §10 enum rows added).
- `scripts/context_map.py --write` — run last after docs/worklog/STATE edits.

## Next command
Land the lane (no merge/push was done here). The lander runs `make land-suite` at the landed
tree for the suite receipt and re-runs `workflow_eval --write` if the floor moves.

## Last thing that worked
Fresh-clone sim `/tmp/wet1p3-sim3` at `4c4730d18`: 20 passed, 1 skipped; `workflow_eval --check`
exit 0; `static_delta --base 8b4a44baa` PASS.
