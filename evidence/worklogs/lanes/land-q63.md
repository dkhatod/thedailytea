# land-q63 — landing `lane/curated-prune-templates` onto `land/final5`

**Where I started.** `git coworktree add -b lane/land-q63 /tmp/wt-lq63 origin/land/final5` at
`90565a148` (the floor `Merge lane/base-reds-2`). The lane is 8 commits past merge-base `8c4d8e04f`
(4 after the rebased tip): the code commit `ba3e8cd45` (curated walk stops composing the template
family), the ADR/doc/worklog commit, the lane STATE/worklog commits, and three derived-only commits
(census x2, scenarios stamp). Read the brief and `docs/harness/HEAD.md` first; skipped OptMem per
the brief.

**Recon that paid.** `git log --stat 8c4d8e04f..lane/curated-prune-templates` and
`git diff --name-only 8c4d8e04f..origin/land/final5` named the overlap in one command: only
`STATE.md`, `evidence/projection/census.json` and `scripts/tip_stamps.json` conflicted, all derived.
`scripts/tests/test_check_sizes_write_tree.py`'s pin check (`PINNED_WRITTEN_50`, 49 lines at base)
told me before running anything that the lane's new 83-line test file moves the written >=50 set.

**Recon that did not pay.** No re-review: `reviews/curated-prune-templates.json` is 0 blockers and
its four one-off textual followups are recorded, left untouched. `rg` is not on PATH (it lives at
`~/.pi/agent/bin/rg`); I used `grep`/`ctx_execute` and never paid for a failed `rg` scan.

**Dead ends with their price.** Editing the pin comment in
`scripts/tests/test_check_sizes_write_tree.py` added a line, taking the file from 49 to 50 lines and
*into* its own written >=50 set, so the pin I had just computed was wrong by exactly itself — the
second test run showed a different sha. Fixed by compacting the comment block to 48 lines so the
file stays below the 50-line threshold. Price: one extra 1 s test run.

**One deletion I believe in.** The three derived-only lane commits: each conflicted on a derived
file (`evidence/projection/census.json`, `scripts/tip_stamps.json`) and resolved to base; replayed
they came out empty and dropped, and the values were re-derived at the rebased tip instead.

**What I could not find / where I waited.** The first `make sabotage` read at the rebased tip
(`49a7aaec3`, 203 s) reported one BASELINE RED in breach of the wall: `doc-citation-symbol` on the
lane's `STATE.md:18` (ambiguous `census.py:387`), recorded red by `scripts/rederive.py`'s stamp
refresh. Fixed forward by rewriting `STATE.md` with full paths; re-read with `make walls-refresh`
after the commit. Also waited ~3 min behind another lane's concurrent `make sabotage` in
`/tmp/wt-s3b` (shared CPU on the 4-core profile).

**Fixed forward (derived drift at the rebased tip).**
- `scripts/size_budgets.json`: `backend/app/curated/flow/arrange.py` 338 -> 335 (filtered
  `scripts/check_sizes.py --write backend/app/curated/flow/arrange.py`; never bare).
- `PINNED_WRITTEN_50` in `scripts/tests/test_check_sizes_write_tree.py`:
  `d4bef777e9` -> `4931a9e83809d4341c02a8af31e093afd00ed5aa62ad558b75b26c85d66ad19a` (the one new
  >=50 name is `backend/tests/test_curated_walk_templates.py`).
- `evidence/projection/census.json`: tip-audit consumers 75|26|4|12|33 -> 76|26|4|12|34 (the lane's
  worklog record names the audit), re-derived after this worklog too; projection doc §6 row and the
  `84 + 82 + 76 + 44 = 286` sum re-quoted to match.
- `STATE.md` rewritten for this landing (unambiguous citations), clearing the `doc-citation-symbol`
  baseline red in the sabotage wall.

**Three lines for the next lane.**
1. Rebase, resolve derived conflicts to base, then run `scripts/rederive.py` and
   `pytest scripts/tests/test_check_sizes_write_tree.py` first — the pin check is the cheapest
   derived-drift detector in the repo.
2. Never add a line to `scripts/tests/test_check_sizes_write_tree.py`: at 50 lines it indexes itself
   and its own pin sha moves by itself.
3. A lane `STATE.md` that cites `census.py:387` (basename only) is a sabotage baseline red; name
   the full path in landings.

**Estimates.** Rebase + derived fixes ~6 min (evidenced by this session). Sabotage re-read 195.9 s,
parameter-proofs 94.7 s, scenarios 8.9 s (evidenced by the `scripts/rederive.py` output at
`49a7aaec3`). Land-suite ~350-450 s at `auto` workers (unevidenced on this tree; brief's figure).
Landing cost overall ~45 min wall (unevidenced — no clock read at start).

```LOG
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-q63 /tmp/wt-lq63 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto origin/land/final5 8c4d8e04f", "exit": 0, "why": "4 kept, 3 derived-only dropped empty"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write backend/app/curated/flow/arrange.py", "exit": 0, "why": "338->335 filtered"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py", "exit": 0, "why": "PINNED_WRITTEN_50 re-pinned"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census + walls; sabotage baseline red STATE.md"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --strict-coverage", "exit": 2, "why": "46/47 BITE, 1 BASELINE RED doc-citation-symbol"}
```
