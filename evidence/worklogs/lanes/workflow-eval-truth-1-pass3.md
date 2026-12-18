# workflow-eval-truth-1-pass3 — work log

## LOG

```jsonl
{"t": "2026-12-18T22:15:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git -C /tmp/wet1p3-sim fetch /tmp/wt-wet1p3 92d4aa6c0:refs/heads/land/final5 && cd /tmp/wet1p3-sim && pytest scripts/tests/test_workflow_eval.py -q", "exit": 1, "why": "reproduce the pass-2 blocker in a fresh clone with no lane refs and no harness-local"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 9436a19a0 8b4a44baa (and 13 other by_sha/merge candidates)", "exit": 0, "why": "verify every replacement review sha is an ancestor of the ledger floor"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "normal worktree: 21 passed"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_workflow_eval.py -q (fresh-clone sim /tmp/wet1p3-sim2)", "exit": 0, "why": "20 passed, 1 skipped (shared snapshot absent)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --write", "exit": 0, "why": "resync the shared latest.json after the rules re-measure"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --check", "exit": 0, "why": "snapshot matches this tree (as_of 2026-12-18, tip 8b4a44baa)"}
```

## 1. Where I started, and why there

Brief `workflow-eval-truth-1-pass3` on `lane/workflow-eval-truth-1-pass2` @ `92d4aa6c0` in
`/tmp/wt-wet1p3`. Read the pass-2 review JSON first: one blocker (the shipped ledger proof test
fails in a fresh clone / CI because `_replacement_merge` only looks at local/remote lane refs
and untracked shared reviews) and three followups (`_has_word` underscore class, stale pass-2
worklog count line, shared hygiene-alert why resync).

## 2. The recon that paid, and the recon that did not

Paid: reproducing the blocker exactly the way the review did — a temp repo with one ref
(`refs/heads/land/final5`) fetched from the worktree, `harness-local` absent, floor
`8b4a44baa` in history — gave 1 failed, 17 passed, 1 skipped with all 14 replacement pairs
listed unproven. Paid: checking every candidate sha against the floor with
`git merge-base --is-ancestor` and matching it to the replacement's `reviews/<by>.json` sha
(all 14 matched and are ancestors of `8b4a44baa`).

Did not pay: trying to use the lane branch tip as the recorded evidence where a replacement's
review sha is available — the review sha is the immutable proof (a moved tip is not), and the
14 review shas already covered every row, with two shared by docs-truth/docs-truth-pass2 and
two by lint-imports-gate/lint-imports-gate-pass2b.

## 3. Decisions, and what decided them

- **`by_sha` is the proof, and a wrong recorded sha fails loudly.** Each ledger row carries the
  replacement's reviewed full sha; `_replacement_merge(root, inputs, by, ref, by_sha)` proves it
  with `git merge-base --is-ancestor` and, when `by_sha` is present but not an ancestor, returns
  "" instead of falling back to a ref/review (so a bad row cannot be masked in a worktree that
  still has lane refs). Rows without `by_sha` keep the pass-2 ref/review fallback.
- **Tracked data only.** In CI `harness-local` has 0 tracked files and origin has none of the 12
  replacement lane refs; the proof now needs only the tracked ledger + the floor commit in
  history. The test asserts every row carries a non-empty `by_sha` and no row is skipped for
  missing evidence.
- **Underscore token.** `_has_word` now uses `[a-z0-9_-]` in both lookarounds (and the
  `_landed_named` token pattern too), so `landed_systemic-1` cannot read as `landed`.
- **Worklog count.** Pass-2 §3 now reads 4 -> 2 awaiting_rereview / 12 -> 14 superseded / 0
  unverified at the 177-review set.
- **Hygiene whys.** `workflow_eval --write` at the final tree rewrote the shared snapshot
  (as_of 2026-12-18T22:37:42Z, tip 8b4a44baa, snapshot 2026-12-18T223742Z) with the rules
  re-measured whys (free_disk_gb floor 42.6, worktrees floor 271); live values then were 36.4 GB
  / 281 worktrees (by design live-excluded from `--check`), and `--check` exits 0.

## 4. Dead ends, with their price

None material. The one near-miss was writing the ledger update with a heredoc inside a
template literal; the escaped newline broke the script, fixed by writing the updater to a file
(one minute). No git-history or branch-diff exploration was needed beyond the 18-sha ancestry
sweep.

## 5. What I could not find

No per-row artefact beyond the review JSON names the review sha in tracked git data (commit
subjects name the worklog/chore, not always the lane), so the recorded `by_sha` is an
owner-verified datum: matched here against the shared `reviews/<by>.json` for all 14 rows at
`8b4a44baa`. A future lane must still verify any new row's sha before adding it.

## 6. Where I waited

Nowhere; every command was bounded (pytest 40-42 s, git checks instant).

## 7. What I would delete, and what I would keep

Keep the fallback for rows without `by_sha` (fixture compatibility and old rows) but every
shipped row now has `by_sha`. Nothing to delete in this pass.

## 8. What I would tell the next lane, in three lines

1. A test that proves tracked data from a lane ref or untracked file is not a CI proof — put the
   evidence sha in the tracked ledger and prove ancestry against the floor commit.
2. Reproduce the no-refs/no-`harness-local` case every time: fetch one commit to
   `refs/heads/land/final5` in a temp init, check out, run the whole test file.
3. `workflow_eval --write` after any rules re-measure, then `--check` (it re-derives at the
   snapshot's as_of, so it stays stable across later shared-store arrivals).

## 9. Honest numbers

- Fresh-clone sim before fix (`/tmp/wet1p3-sim`, base `92d4aa6c0`): 1 failed, 17 passed,
  1 skipped, 36.40 s (evidenced).
- Fresh-clone sim after fix (`/tmp/wet1p3-sim2`, `ffb972c8b`): 20 passed, 1 skipped
  (only `test_floor_snapshot_copy_matches_the_shipped_shared_snapshot`, no shared snapshot in
  the sim), 41.99 s (evidenced).
- Normal worktree at `ffb972c8b`: 21 passed, 0 skipped, 40.28 s (evidenced).
- Ledger ancestry: 14/14 `by_sha` resolve, are ancestors of `8b4a44baa`, and equal the
  replacement's reviewed sha in `reviews/<by>.json` (evidenced).
- Effort estimate: <= 20 minutes of lane work (unevidenced at writing; bounded commands above).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (known files from the brief and review)
- make explain — not_used (no red gate to explain; owning tests are direct)
- make cost — not_used (longest run ~43 s)
- make verdict — not_used (no suite-wide run started; scoped checks named in the brief)
- make lanes CLAIM — not_used (single-lane worktree; no overlapping edit)
- make land-suite / make verify-fast — not_used (forbidden in a lane; the lander runs the suite)
- OptMem — not_used (skipped per the brief)
- git merge / git push — not_used (forbidden; lane left unmerged at its tip)
