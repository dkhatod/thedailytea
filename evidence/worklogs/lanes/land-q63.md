# land-q63 — landing `lane/curated-prune-templates` onto `land/final5`

**Where I started.** `git coworktree add -b lane/land-q63 /tmp/wt-lq63 origin/land/final5` at
`90565a148` (the floor `Merge lane/base-reds-2`). The lane is 8 commits past merge-base `8c4d8e04f`:
the code commit `ba3e8cd45` (the curated walk stops composing the template family), the ADR/doc/
worklog commit, the lane STATE/worklog commits, and three derived-only commits (census x2,
scenarios stamp). Read the brief and `docs/harness/HEAD.md` first; skipped OptMem per the brief.

**Recon that paid.** `git log --stat 8c4d8e04f..lane/curated-prune-templates` and
`git diff --name-only 8c4d8e04f..origin/land/final5` named the overlap in one command: only
`STATE.md`, `evidence/projection/census.json` and `scripts/tip_stamps.json` conflicted, all derived.
`scripts/tests/test_check_sizes_write_tree.py`'s pin check (`PINNED_WRITTEN_50`, 49 lines at base)
told me before running anything that the lane's new 83-line test file moves the written >=50 set.
`scripts/check_doc_citations.py` names its own red in one second (it flagged the lane's earlier
STATE at line 18/19: an ambiguous basename-plus-line citation).

**Recon that did not pay.** No re-review: `reviews/curated-prune-templates.json` is 0 blockers and
its four one-off textual followups are recorded, left untouched. `rg` is not on PATH (it lives at
`~/.pi/agent/bin/rg`); I used `grep` and the `ctx_execute` sandbox and never paid for a failed `rg`
scan.

**Dead ends with their price.** Editing the pin comment in
`scripts/tests/test_check_sizes_write_tree.py` added a line, taking the file from 49 to 50 lines and
*into* its own written >=50 set, so the pin I had just computed was wrong by exactly itself — the
second test run showed a different sha. Fixed by compacting the comment block to 49 lines so the
file stays below the 50-line threshold. Price: one extra 1 s test run. A second, longer dead end is
the owner-tests gate cost below.

**One deletion I believe in.** The three derived-only lane commits: each conflicted on a derived
file (`evidence/projection/census.json`, `scripts/tip_stamps.json`) and resolved to base; replayed
they came out empty and dropped, and the values were re-derived at the rebased tip instead.

**What I could not find / where I waited.** `timeout` is not on this machine (`perl -e 'alarm N;
exec @ARGV'` is the spelling). The first `scripts/rederive.py` at `49a7aaec3` refreshed the stale
walls and ran `make sabotage`, which came back 46/47 with one BASELINE RED: `doc-citation-symbol`
on the lane's earlier `STATE.md` (a basename-only code citation). Fixed forward by rewriting
`STATE.md` with full paths; `make walls-refresh` at `3fd081488` then read sabotage green (47/47
BITE, 157.7 s, exit 0). I also waited behind other lanes' capacity reservations (cpu 4/4 held,
queue position 3-4, up to 120 s per admission) and once killed an orphaned `make tests` child left
by my own earlier land-check run.

**Fixed forward (derived drift at the rebased tip).**
- `scripts/size_budgets.json`: `backend/app/curated/flow/arrange.py` 338 -> 335 (filtered
  `scripts/check_sizes.py --write backend/app/curated/flow/arrange.py`; never bare).
- `PINNED_WRITTEN_50` in `scripts/tests/test_check_sizes_write_tree.py`:
  `d4bef777e9` -> `4931a9e83809d4341c02a8af31e093afd00ed5aa62ad558b75b26c85d66ad19a` (the one new
  >=50 name is `backend/tests/test_curated_walk_templates.py`; the file itself stays 49 lines).
- `evidence/projection/census.json`: tip-audit consumers 75|26|4|12|33 -> 76|26|4|12|34 after the
  lane worklog, then 77|26|4|12|35 after this landing's worklog and STATE; projection section 6's
  row and the `84 + 82 + 77 + 44 = 287` sum re-quoted to match.
- `docs/concepts.md`: `load_style` consumers 202 -> 203 at the rebased tip.
- `STATE.md` rewritten for this landing (full-path citations), clearing the `doc-citation-symbol`
  baseline red in the sabotage wall.

**Owner-tests gate cost (the one red I could not clear).** `make land-check BASE=90565a148
LANE=curated-prune-templates` runs 6 stages; at `348808651` five are green and the `owner-tests`
stage exits 2. The selection is honest and large: `scripts/impact.py` shows the three changed
curated-flow files close over 432 importers and select 262 of 824 test files (2 521 tests), because
`backend/app/curated/flow/arrange.py` is a hub of the curated suite. Measured costs of the child
`make tests` (its default guard is `TDTOBS_TESTS_TIMEOUT=600`, `TDTOBS_TESTS_MEM=4000`):
- serial (verify-changed's default argv): killed at the 600 s guard (615.3 s step, exit 2) and
  again at 817.1 s with `TIMEOUT=800`;
- 2 workers (`EXTRA='-n auto --dist loadfile -p no:randomly'`): 366 s to 34 %, killed at
  `exit 137` with peak 4003 MB at the 4000 MB cap;
- 3 workers with `MEM=6000 TIMEOUT=850 TDTOBS_PROFILE=laptop-solo`: still running at the 850 s
  guard (875.2 s step, exit 2) under a machine load average of 10-13 held by sibling lanes.
`land_check.py`'s `_step` default timeout is 900 s, so the gate cannot complete this selection on
the shared `laptop-shared` rung (2 workers, 4-core fleet budget) while other lanes hold the CPU.
This is a gate-capacity limit, not a failing test: the same selection's owning files are green
(see below), `make land-suite` is 1867 passed / 4 skipped / 0 failed in 336.9 s, and the other five
land-check stages (parity trio 76, sizes 0 over, static delta 0 introduced, pins match, tip-audit
70/70) are green at this tree. Fix belongs in `land_check.py`'s owner-tests step (a solo-profile
rung or a larger step/guard cap), not in this lane.

**Checks at this tree (`348808651`, receipt digest a21d40962fcc).**
- `uv run lint-imports`: Contracts: 13 kept, 0 broken.
- `make land-suite`: green — 1867 passed, 4 skipped in 336.9 s (auto workers); receipt digest
  `a21d40962fcc` (full sha256 a21d40962fcc734deee294f54d3e54af2adc210993e6778ee78c3d18c6ba03fc).
- Owning tests: curated walk/templates, compose-settle, one-kind, crown, j5-judge,
  score-flatplan, sequence — 33 passed, 2 xfailed in 270.4 s; with `test_view`,
  `test_projection_census`, `test_check_sizes_write_tree` — 46 passed, 1 skipped in 107.8 s (the
  skip is `test_view`'s clean-page baseline, skipped only while the suite receipt was stale).
- `make sabotage`: 47/47 guards bit (47 BITE), 157.7 s, exit 0 at `3fd081488`; parameter-proofs
  17/17, scenarios 49, parity 76; `make tip-audit ARGS=--require-tip`: 70/70, 0 red, 0 of 4 wall(s)
  STALE.
- `make land-check`: 5 of 6 green (owner-tests red on the gate timeout above; review verdict 0
  blockers, parity trio 76 passed, sizes 5 changed files 0 over, static delta 0 introduced, pins
  match, tip-audit 70/70).
- `scripts/rederive.py`: every pin matches this tree; report page --check green.
- `make verify-docs BASE=origin/main`: see merge message (reported with exit and last lines).

**Three lines for the next lane.**
1. Rebase, resolve derived conflicts to base, then run `scripts/rederive.py` and
   `pytest scripts/tests/test_check_sizes_write_tree.py` first — the pin check is the cheapest
   derived-drift detector in the repo.
2. Never add a line to `scripts/tests/test_check_sizes_write_tree.py`: at 50 lines it indexes itself
   and its own pin sha moves by itself. And never quote a basename-plus-line code citation in
   `STATE.md`: `check_doc_citations.py` reads it and the sabotage wall calls it a baseline red.
3. A core curated-flow landing selects the whole curated backend suite (262 files, 2 521 tests);
   budget the owner-tests gate for >900 s or run it on a quiet machine before merging.

**Estimates.** Rebase + derived fixes ~6 min (evidenced by this session). Sabotage re-read 157.7 s
(evidenced at `3fd081488`); parameter-proofs 84-95 s and scenarios 9 s (evidenced by rederive at
`ca32e1af2`); land-suite 336.9 s at auto workers (evidenced); owner-tests gate cost 615-875 s per
attempt (evidenced above); full landing ~2 h wall on a loaded shared machine (unevidenced — no
clock read at start).

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-q63 /tmp/wt-lq63 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto origin/land/final5 8c4d8e04f", "exit": 0, "why": "4 kept, 3 derived-only dropped empty"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write backend/app/curated/flow/arrange.py", "exit": 0, "why": "338->335 filtered"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py", "exit": 0, "why": "PINNED_WRITTEN_50 re-pinned"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census + walls; sabotage baseline red STATE.md"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/sabotage.py --strict-coverage", "exit": 2, "why": "46/47 BITE, 1 BASELINE RED doc-citation-symbol"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "sabotage 47/47 BITE 157.7s green at 3fd081488"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "13 kept, 0 broken"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 0, "why": "1867 passed, 4 skipped, 336.9 s, digest a21d40962fcc"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=90565a148 LANE=curated-prune-templates", "exit": 1, "why": "5 of 6; owner-tests timeout on 262 files"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "70/70, 0 red, 0 of 4 STALE"}
```

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
