# workflow-eval-truth-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-18T21:26:23Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor a17500e63b30756637001e471fdbf914e9e6df01 8b4a44baadfae9eda5bf3687944d309b621eda72", "exit": 0, "why": "git proof for base-reds-fix-pass2 -> base-reds-fix-redo-1"}
{"t": null, "stamp": "none", "cmd": "git show lane/base-reds-fix-redo-1:evidence/worklogs/lanes/lane-base-reds-fix-redo-1.md | grep -n 3de1e22e5", "exit": 0, "why": "artefact proof redo-1 carried the pass2 doc truth fixes"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor d029e2104fe00e13b669b94799df16cba7ab6df0 8b4a44baadfae9eda5bf3687944d309b621eda72", "exit": 0, "why": "git proof for base-reds-fix-redo-1-pass2 -> docs-art-direction-recuth-1"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q (3 new tests, implementation before them)", "exit": 0, "why": "first green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --write --now 2026-12-18T21:34:50Z", "exit": 0, "why": "regenerate shared snapshot after the manager row-8 edit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --check", "exit": 1, "why": "first check: alerts still carried the pre-edit why"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --write --now 2026-12-18T21:34:50Z (after rules why edit)", "exit": 0, "why": "rewrite snapshot with final rules"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/workflow_eval.py --check", "exit": 0, "why": "snapshot matches this tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_workflow_eval.py -q", "exit": 0, "why": "19 passed"}
```

## 1. Where I started, and why there

Brief `workflow-eval-truth-1-pass2` on `lane/workflow-eval-truth-1` @ `b59dcf243` in
`/tmp/wt-wet1p2`. Read the pass-1 review JSON first: one blocker (ledger missing
`base-reds-fix-pass2` -> `base-reds-fix-redo-1`) and five followups (row-8 shared-store drift,
freshness wording vs code, landed-row/STATUS_WORDS test gaps, stale line-count citations,
trainability note for the land-train owner).

## 2. The recon that paid, and the recon that did not

Paid: running the review's own git commands (ancestor checks for `a17500e63b3` and
`d029e2104fe`, `git log --format=%s 8b4a44baa | grep eval-loop-followups-2-pass2` showed the
land-77 merge subjects are `Merge commit '<sha>'` and the lane is named only by its own
`docs(lane)` worklog commit). Also paid: reading the other left-out branches' diffs
(`git diff $(git merge-base lane/base-reds-fix 8b4a44baa) lane/base-reds-fix`) — `base-reds-fix`
only bumped `verified:` dates and re-derived census/walls, its commits are not in the floor, so it
stays counted.

Did not pay: trying to find a replacement for `base-reds-fix` through `git log --grep base-reds-fix`
(commits on the unlanded stack only) or through patch-id (`git cherry` lists all six as unapplied).

## 3. Decisions, and what decided them

- **Two ledger rows, not one.** The review named only `base-reds-fix-pass2`; the brief asked to
  re-check the whole `base-reds-fix*` family. `docs-art-direction-recuth-1`'s brief title says
  "re-cut the only surviving truth edit from base-reds-fix-redo-1-pass2 on the new floor" and its
  worklog §1 says it read the pass2 review first; its branch tip and review sha `d029e2104fe` (0
  blockers) are ancestors of `8b4a44baa`. That is the same git + artefact proof as the blocker row
  (different pass2->redo-1), so `base-reds-fix-redo-1-pass2` -> `docs-art-direction-recuth-1` is in.
  `base-reds-fix` is out: unmerged tip, no artefact names a carrier, its data-model/verified bumps
  are the false claims other lanes fixed.
- **Counts at the live shared store.** At the review's 177-review set with the 14-row ledger the
  rows move awaiting_rereview 4 -> 2, awaiting_superseded 12 -> 14, unverified 0. Two more review JSONs
  landed in the shared store while I ran (`workflow-eval-truth-1.json` at 21:22Z and
  `backend-reds-at-land77-1-pass2.json` at 21:31Z), so the final 21:51:11Z snapshot derives
  awaiting_rereview 3 (of 5 blocked off-train kept) / awaiting_superseded 14 / unverified 0,
  reviews_total 179, register.landed_drift 0, wall_cost 373.3 s after this lane's wall re-read.
- **Freshness: refuse any differing tip.** `stored_tip != floor` is simpler than the ancestor test
  and matches the docs' "behind/differs"; a behind tip and an unrelated orphan-floor tip both refuse
  with `STALE — snapshot at <tip>, floor <floor> — run workflow_eval`, while `--allow-behind` still
  compares.
- **Whole-token status words.** `_has_word(text, word)` with `(?<![a-z0-9-])…(?![a-z0-9-])` now
  gates both `_landed_named` and the fix-state derivation, so `landed-systemic-1` is tracked, not
  landed, and cannot suppress its row.
- **Snapshot/rule loop.** `--write` stores the rules' `why` inside `alerts`, so the rules edit has
  to precede the final write; `--now` pinned at 21:34:50Z kept reviews frozen while I re-wrote.

## 4. Dead ends, with their price

- **Editing rules after the first `--write`**: `--check` exited 1 on the alerts why (one extra
  write + sync, ~5 s). The fix is order, not code.
- **Reading the worktree `harness-local/.../latest.json` after `--write`**: it is the worktree's
  copy, not the shared store the CLI writes to (0.5 min). The shared path is
  `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/workflow-eval/latest.json`.

## 5. What I could not find

- Any record naming a replacement for `lane/base-reds-fix`: its tip `5958df356` is not an ancestor
  of `8b4a44baa`, `git cherry` marks all six commits unapplied, no merged lane's brief/worklog
  names it, and its diff is verified-date bumps plus census/wall churn. Left counted.
- A way to make the snapshot immune to concurrent shared-store edits after the write: reviews are
  frozen by `as_of` mtime, but `SELF-IMPROVE.md` is read live at `--check` time.

## 6. Where I waited

- Owning tests: 27.9 s and 36.4 s per run (three runs); no wait >= 30 s elsewhere.

## 7. What I would delete, and what I would keep

- **Delete:** the duplicated `_ancestor`-based freshness predicate — gone; `tip != floor` is one
  comparison and the docs say exactly that.
- **Keep:** the shipped-ledger git-proof test; it would have caught the pass-1 blocker (the row is
  now asserted by name and every shipped row is re-proved against `measured_at`).

## 8. What I would tell the next lane, in three lines

1. `--write` embeds the rules `why` into `alerts`, so edit `workflow_eval_rules.json` first, then
   write with a pinned `--now`, then sync `workflow_eval_floor_snapshot.json` to that snapshot.
2. The worktree's `harness-local/` is a copy; `--write` and the floor-copy test both use
   `shared_checkout()`'s store, and other lanes add reviews while you run (freeze with `--now`).
3. A supersession row needs both git (replacement tip or review sha ancestor of the floor) and an
   artefact naming the blocked lane; read the replacement brief and worklog §1 before adding.

## 9. Honest numbers

**Provenance note:** the LOG block opens with the first clock reading I observed (`date -u`,
2026-12-18T21:26:23Z); the lane itself started earlier, untimed, and no minute is invented for it.

- 2 ledger rows added, 14 total, 0 unverified claims: **evidenced** (`workflow_eval --write` at
  21:34:50Z: awaiting_rereview 3, awaiting_superseded 14, awaiting_unverified_claims []).
- 3 new tests, 19 passed in `scripts/tests/test_workflow_eval.py`: **evidenced** (pytest run).
- `workflow_eval.py` 607 lines, `workflow_eval_evidence.py` 542 lines after this pass (537 at the
  reviewed tip), both under the 700 ceiling: **evidenced** (`wc -l`).
- Manager row-8 edit moved `register.landed_drift` 1 -> 0 and fix_states landed 9 -> 10,
  tracked 1 -> 0, open_rows 6 -> 5: **evidenced** (snapshot rot block).
- `make verify-changed BASE=8b4a44baa` green (30 passed, 78.3 s), `workflow_eval --check` exit 0,
  sizes 4 changed / 0 over, static delta PASS, seam exit 0, log-lint 0 red, rederive 0 pins moved,
  tip-audit 91/92 (suite receipt is the lander's): **evidenced** (runs at 27b3baa2f).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (known file list from the brief)
- make explain — not_used (no red gate to explain; owning tests are direct)
- make cost — not_used (longest run ~36 s)
- make verdict — not_used (no suite-wide run started; scoped checks named in the brief)
- make lanes CLAIM — not_used (single-lane worktree; no overlapping edit)
- make lane-start — not_present (not invoked; worklog written from the LOG block)
