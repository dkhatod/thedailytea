# ci-green-after-land74-1-pass2 — work log

**Base:** `origin/land/final5` @ `9c079cb3b`; worktree `/tmp/wt-cig1p2`; brief `harness-local/agent-workflow/briefs/ci-green-after-land74-1-pass2.md`.

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git cowworktree add -b lane/ci-green-after-land74-1-pass2 /tmp/wt-cig1p2 lane/ci-green-after-land74-1; git merge --no-edit origin/land/final5", "exit": 0, "why": "worktree from the lane tip eff777597; floor 9c079cb3b already an ancestor"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tip_audit.py -q", "exit": 1, "why": "baseline red at eff777597 before any change: 2 failed (test_the_flag_and_the_default_are_one_gate, test_the_real_tree_carries_no_stale_certificate), 49 passed in 25.87 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "baseline at eff777597: 82/84 checks, 2 red (suite receipt + STALE sabotage certificate), 1 of 4 walls STALE, tree clean"}
```

## Where I started, and the recon that paid

Started from the SHARED review `reviews/ci-green-after-land74-1.json` (`trustworthy with the stated gap`, 3 blockers,
one root cause): `eff777597` changed `evidence/projection/census.json`, a derived input of the sabotage wall, and
left the rederived `scripts/tip_stamps.json` uncommitted. Reproduced the baseline in one command each:
`pytest scripts/tests/test_tip_audit.py` 2 red and `tip_audit.py --require-tip` 82/84 with 1 of 4 walls STALE.
Reading `scripts/tip_audit.py` (`inputs_digest`, `walls`) and `scripts/rederive.py` (`main`) showed the order:
worktree-derived pins first, then the commit-pinned report and wall stamps only on a clean tree.

## Dead ends and their price

None: the brief and the review agreed on the root cause and the fix is derived-only. The one sequencing trap was
that adding a tracked lane work log itself moves the census (`evidence/` markdown is counted as a tip-audit
consumer), so the work log was written and committed first and the wall re-read once at the final input set.

## What I could not find

Nothing open. The single remaining red at the final commit is the lander's `evidence/suite_green.json` receipt,
which only `make land-suite` on the merged tree can re-earn; this lane never runs land-suite/verify-fast/verify-full.

## Where I waited

The sabotage wall re-read (`make sabotage` inside `make walls-refresh` / `rederive.py`) is the only real clock
time; everything else is seconds.

## The one deletion I believe in

None in this pass: no code change. The fix is committing the refreshed `scripts/tip_stamps.json` that belongs to
the tip's census, rather than weakening `tip_audit` or the pins comparison.

## Three lines for the next lane

- After any commit that moves a wall input (including a lane work log that changes `evidence/projection/census.json`),
  run `uv run python scripts/rederive.py` on a CLEAN tree and commit the refreshed `scripts/tip_stamps.json`.
- Write and commit the work log before the last rederive so the census and the wall stamp settle on one input set.
- Re-check `uv run python scripts/tip_audit.py --require-tip` on the clean final tree; a stamp is only green when
  its `inputs` digest matches `git ls-tree HEAD` of the wall's paths.

## Estimates

- Fix scope: 0 code files, derived only (`evidence/projection/census.json` + projection quote + `scripts/tip_stamps.json`
  + work log + `STATE.md`); evidenced by the 3 blockers naming one root cause.
- Remaining risk: the stale lander suite receipt, which is outside this lane; evidenced by the baseline 82/84 showing
  the suite red is independent of the sabotage STALE red.

## Review followups (unchanged)

- Systemic pre-push signal (a changed wall-input file leaving `scripts/tip_stamps.json` stale): recorded as a lane
  proposal, not fixed in this pass.
- `make verify-docs` pre-existing scrub findings: `docs-scrub-pre-existing-1` / `-2` (files this lane did not touch).
- `verify-changed` deletion-rung whole-suite fallback at `BASE=db5085eb`: by design.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the review named the files and the baseline commands reproduced both reds.
- `make explain`: `not_used` — the red gates were read directly from `scripts/tip_audit.py` and `scripts/rederive.py`.
- `make cost`: `not_used` — the only long run is the sabotage wall re-read (~157 s recorded), well inside budget.
- `make verdict`: `not_used` — no merge or landing step was taken in this lane.
- `make lanes`: `not_used` — all edits are in this lane's own worktree; no shared tracked path was edited.
