# ci-green-after-land74-1-pass2 — work log

**Base:** `origin/land/final5` @ `9c079cb3b`; worktree `/tmp/wt-cig1p2`; brief `harness-local/agent-workflow/briefs/ci-green-after-land74-1-pass2.md`.

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-green-after-land74-1-pass2 /tmp/wt-cig1p2 lane/ci-green-after-land74-1; git merge --no-edit origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tip_audit.py -q", "exit": 1, "why": "baseline red at eff777597 before any change: 2 failed (test_the_flag_and_the_default_are_one_gate, test_the_real_tree_carries_no_stale_certificate), 49 passed in 25.87 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "baseline at eff777597: 82/84 checks, 2 red (suite receipt + STALE sabotage certificate), 1 of 4 walls STALE, tree clean"}
{"t": null, "stamp": "none", "cmd": "git add STATE.md evidence/worklogs/lanes/ci-green-after-land74-1-pass2.md && git commit -m docs(lane): open ci-green-after-land74-1-pass2 work log and STATE", "exit": 0, "why": "commit 7be673588: work log + STATE first so the census sees the final lane work log before the wall re-read"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "clean tree at 7be673588: census updated (100 in universe), projection quotes updated; report and stamps skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "git add docs/projection-layer-design.md evidence/projection/census.json && git commit -m chore(rederive): census and projection quote after the pass2 worklog adds one tip-audit record", "exit": 0, "why": "commit e31105946: derived pins only"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (first clean-tree attempt, foreground)", "exit": null, "why": "harness 120 s shell cutoff killed rederive while sabotage was running; orphan make sabotage killed, tree clean after sabotage restored its mutation"}
{"t": null, "stamp": "none", "cmd": "perl -e alarm shift exec @ARGV 480 uv run python scripts/rederive.py", "exit": 0, "why": "clean tree at e31105946: report --check green; sabotage wall re-read green 60/60 guards bit in 150.4 s; tip_stamps.json rewritten"}
{"t": null, "stamp": "none", "cmd": "git add scripts/tip_stamps.json && git commit -m chore(walls): sabotage 60/60 re-read green at e31105946; tip_stamps refreshed after the census moved", "exit": 0, "why": "commit b1b265ace: refreshed scripts/tip_stamps.json (inputs b783fb78e6884c20, sha e31105946, seconds 150.4, state green); no code change"}
{"t": null, "stamp": "none", "cmd": "perl -e alarm shift exec @ARGV 120 uv run python scripts/rederive.py", "exit": 0, "why": "clean tree at b1b265ace: every pin unchanged, walls-refresh 0 of 4 to re-read, byte-identical, nothing spent"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tip_audit.py -q", "exit": 0, "why": "at b1b265ace including test_the_flag_and_the_default_are_one_gate: 51 passed in 29.60 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "at b1b265ace: 82/83 checks, 1 red (lander suite receipt only), 0 of 4 walls STALE, tree clean"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 9c079cb3b", "exit": 0, "why": "0 scoped changed files, 0 over budget (this pass changes only derived json, markdown, evidence work log and STATE)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9c079cb3b", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing, 0 fixed"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py --repo /tmp/wt-cig1p2 --verbose", "exit": 1, "why": "first run reds this lane work log for a missing lane start opening row; fixed by adding it to the ## LOG block"}
```

## Where I started, and the recon that paid

Started from the SHARED review `reviews/ci-green-after-land74-1.json` (`trustworthy with the stated gap`, 3 blockers,
one root cause): `eff777597` changed `evidence/projection/census.json`, a derived input of the sabotage wall, and
left the rederived `scripts/tip_stamps.json` uncommitted. Reproduced the baseline in one command each:
`pytest scripts/tests/test_tip_audit.py` 2 red and `tip_audit.py --require-tip` 82/84 with 1 of 4 walls STALE.
Reading `scripts/tip_audit.py` (`inputs_digest`, `walls`) and `scripts/rederive.py` (`main`) showed the order:
worktree-derived pins first, then the commit-pinned report and wall stamps only on a clean tree.

## Dead ends and their price

None in the fix itself: the brief and the review agreed on the root cause and the fix is derived-only. One sequencing
trap: a new tracked file under `evidence/` that mentions `tip-audit` moves the census consumer count, so the lane
work log was written and committed first and the wall re-read once at the final input set. One cost: the first
clean-tree rederive was run in the foreground under a 120 s tool cutoff and was killed mid-wall, leaving an orphan
`make sabotage` that had to be killed; rerunning it with `perl alarm 480` cost one extra read-the-log pass.

## What I could not find

Nothing open. The single remaining red at the final commit is the lander's `evidence/suite_green.json` receipt
(read at `cf67759f2`), which only `make land-suite` on the merged tree can re-earn; this lane never runs
land-suite/verify-fast/verify-full.

## Where I waited

The sabotage wall re-read inside clean-tree `rederive.py` (`make sabotage`, 150.4 s) is the only real clock time;
everything else is seconds.

## The one deletion I believe in

None in this pass: no code change. The fix is committing the refreshed `scripts/tip_stamps.json` that belongs to
the tip's census, rather than weakening `tip_audit` or the pins comparison.

## Three lines for the next lane

- After any commit that moves a wall input (including a lane work log that changes `evidence/projection/census.json`),
  run `uv run python scripts/rederive.py` on a CLEAN tree and commit the refreshed `scripts/tip_stamps.json`.
- Write and commit the work log before the last rederive so the census and the wall stamp settle on one input set.
- Run long wall re-reads behind an alarm (`perl -e 'alarm shift; exec @ARGV' 480 ...`); a tool-level shell cutoff can
  kill rederive mid-wall and leave an orphan `make sabotage`.

## Estimates

- Fix scope: 0 code files, derived only (`evidence/projection/census.json`, the projection quote in
  `docs/projection-layer-design.md`, `scripts/tip_stamps.json`, the work log and `STATE.md`); evidenced by the 3
  blockers naming one root cause.
- Remaining risk: the stale lander suite receipt, outside this lane; evidenced by the baseline 82/84 showing the
  suite red is independent of the sabotage STALE red.

## Review followups (recorded unchanged)

- Systemic pre-push signal (a changed wall-input file leaving `scripts/tip_stamps.json` stale): recorded as a lane
  proposal for the manager, not fixed in this pass.
- `make verify-docs` pre-existing scrub findings: `docs-scrub-pre-existing-1` / `-2` (files this lane did not touch).
- `verify-changed` deletion-rung whole-suite fallback at `BASE=db5085eb`: by design.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the review named the files and the baseline commands reproduced both reds.
- `make explain`: `not_used` — the red gates were read directly from `scripts/tip_audit.py` and `scripts/rederive.py`.
- `make cost`: `not_used` — the only long run is the sabotage wall re-read (150.4 s recorded), well inside budget.
- `make verdict`: `not_used` — no merge or landing step was taken in this lane.
- `make lanes`: `not_used` — all edits are in this lane's own worktree; no shared tracked path was edited.
