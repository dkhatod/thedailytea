# land-q61 — work log

**Wall clock:** 2026-12-16T22:34-05:00 → (open)   **Guarded seconds:** unknown
**Tip at start:** `c0ca5ef29`   **Lane:** `lane/ci-calls-floor-pass2` @ `102cb490fa`   **Worktree:** `/tmp/wt-lq61`

## 1. Where I started, and why there

`git fetch origin` then `git rev-parse origin/land/final5 lane/ci-calls-floor-pass2` → `c0ca5ef29`
and `102cb490fa`; merge-base `0aab0be8e` (70 commits of `final5` and 21 lane commits since).
`git coworktree add -b lane/land-q61 /tmp/wt-lq61 origin/land/final5`; the reviewed lane branch was
checked out in `/tmp/wt-cicf2`, so I rebased a local copy `q61-rebased` @ `102cb490fa` onto
`origin/land/final5` and left the reviewed ref untouched (backup `backup/ci-calls-floor-pass2`).

## 2. The recon that paid, and the recon that did not

- Diffing both sides' file sets first named the 14 files both sides touched, so I knew before the
  first conflict which were derived (`census.json`, `reachable_pins.json`, `tip_stamps.json`,
  `suite_green.json`, `report.{md,html}`, projection doc, `size_budgets.json`) and which needed a
  hand merge (`Makefile` comment, `land_check.py` docstring, `HOWTO-tooling.md`, the `PINNED_WRITTEN_50`
  comment).
- `git show origin/land/final5:evidence/worklogs/lanes/land-q60.md` gave the two merge-only pins up
  front (`PINNED_WRITTEN_50`, `RECORDED_BASELINES["tip-audit checks"]`) and the wall-cost pattern.
- Did not pay: paging context-mode's truncated `HEAD.md` through `ctx_search`; small `sed -n` ranges
  were cheaper.

## 3. Decisions, and what decided them

- Derived conflicts resolved to the base during rebase, re-derived once at the tip: the 12
  derived-only commits (receipts, wall reads, census/report/projection pins) dropped empty. 9
  non-derived commits applied, three with additive doc/comment conflicts merged by hand.
- `PINNED_WRITTEN_50` re-pinned to `d4bef777e9…` with the comment extended in place (file stays 49
  lines, below the 50-line written set) — the lane's `harness/tests/test_ci_names_the_size_gate.py`
  grew past 50 lines.
- `RECORDED_BASELINES["tip-audit checks"]` measured 70/70 with all four walls fresh and stays 70
  (the earlier 74 was the stale-wall denominator: 70 checks + 4 `sha` findings); `tip-audit` page
  baseline stays 413 B (computed clean page: 412 B render + newline).

## 4. Dead ends, with their price

- `checkout lane/ci-calls-floor-pass2` failed (owned by `/tmp/wt-cicf2`) → used a local copy branch;
  nothing lost.
- The first `make land-check` (296 s) was run before committing the re-derived report page: 5 of 6
  stages green, `pins` red "stale pin(s) rewritten (harness/report/report.{md,html})". One 296 s run
  bought the finding; the page was committed at `8137bb15e` and `rederive` then read green.
- `tip_audit.py --json` does not exist (`no such argument ['--json'] - nothing audited`); the page
  is text only.

## 5. What I could not find

Nothing missing. `base-reds-2` has not landed, so the `lint-imports` `flow → styles` break stays
pre-existing and reported.

## 6. Where I waited

`make walls-refresh` 127.7 s (sabotage) + 49.8 s (parameter-proofs) + 5.0 s (scenarios) + 8.1 s
(parity), total 221.6 s at `b9e3d651f`; `make land-check` 295.7 s; owning tests 85 s; `make
land-suite` on the clean tree.

## 7. What I would delete, and what I would keep

Keep the derived-to-base rebase rule: 12 of 21 commits carried only derived files and would have
merged wrong numbers at every step. I would delete the `--json` guess from a lane's instinct list:
`make explain ARGS=tip-audit` names the real flags in one second.

## 8. What I would tell the next lane, in three lines

- Run `uv run python scripts/rederive.py` on the clean tree BEFORE `make land-check`: a skipped
  report page is the only pin the dirty-tree rederive cannot see, and it costs a 296 s land-check.
- Compare tip-audit's denominator with the wall state: 74 is 70 + 4 stale `sha` findings, not a
  changed check set — measure both before changing a baseline.
- Write STATE.md and this worklog before the final `make land-suite`; they are tracked files and the
  receipt digest covers them.

## Estimates (evidenced | unevidenced)

- Rebase conflicts are derived-only plus three additive doc/comment overlaps (evidenced: 14 shared
  files, 6 hand-resolved hunks, 0 code-logic conflicts).
- `make land-suite` at this rebased tip ~330–460 s at auto workers (evidenced on the base: 333.9 s
  in land-q60; unevidenced at this tip until the run below).
- `make walls-refresh` after a rebase that moved Makefile/explain/workflow inputs is all four walls
  (evidenced: 221.6 s at `b9e3d651f`).

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named the lane, the base and the owning tests.
- `make explain` — `not_used`: the reds named their own repair commands (`make walls-refresh`,
  `rederive.py`, `make land-suite`).
- `make cost` — `not_run`: priced from land-q60's receipts and the wall cost line above.
- `make verdict` — `not_needed`: `make land-check` answered the diff's own reds; the one red outside
  the diff is the pre-existing `lint-imports` break.
- `make lanes` — `not_needed`: own worktree `/tmp/wt-lq61`; the main checkout was never touched.

## 11. What I got wrong, and what caught it

I ran `make land-suite`-scale work in the wrong order: `make land-check` before committing the
report page re-derived on a clean tree, so the `pins` stage was red and 296 s were spent twice. The
owning test `test_projection_census.py` plus `rederive.py`'s "skipped on a dirty tree" line were the
signal; committing every pin before `land-check`/`land-suite` makes the next pass one run.

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T22:55:12-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git rev-parse origin/land/final5 lane/ci-calls-floor-pass2", "exit": 0, "why": "after git fetch origin: c0ca5ef29 and 102cb490fa; merge-base 0aab0be8e (70 commits of final5 and 21 lane commits)"}
```
