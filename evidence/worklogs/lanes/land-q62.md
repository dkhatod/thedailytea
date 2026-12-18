# land-q62 — landing `lane/base-reds-2` onto `land/final5`

**Where I started.** `git coworktree add -b lane/land-q62 /tmp/wt-lq62 origin/land/final5` at
`8ed86c438` (the moved floor `Merge lane/ci-calls-floor-pass2`). The lane is 4 commits past merge-base
`8c4d8e04f`: `62fc08369` (code), `dbecb75a3` (budget/pin), `4ff46727b` (worklog), `236aaa82a`
(stamps). `uv run` built its own `.venv` in the worktree in 0.2 s; `rg` is not on PATH — it lives at
`~/.pi/agent/bin/rg`, so every command that shells to it ran with `PATH="$HOME/.pi/agent/bin:$PATH"`.

**Recon that paid.** `git diff --stat 8c4d8e04f..lane/base-reds-2` and `git show` on each of the four
lane commits told me inside one command which commits were code and which were derived: the floor at
`8ed86c438` already carried `332`/`131` in `scripts/size_budgets.json` and its own
`PINNED_WRITTEN_50` (`d4bef777e9…`), so `dbecb75a3` was superseded whole and `236aaa82a` named a
dead sha. `grep -rn law_share` confirmed no caller outside the lane's three files.

**Recon that did not pay.** Nothing expensive; I did not re-review the lane (0 blockers in
`reviews/base-reds-2.json`), and the brief's own `make verdict`/`make reds` were unnecessary — the
tip-audit and land-check pages answer the same question faster.

**Dead ends with their price.** `make land-suite` ran three times because each derived fix after it
moved the tree: (1) 377 s, red on `test_concepts`; (2) 396 s, red on two `test_tip_audit` tests
because the concepts commit moved a wall input; (3) 414 s, green. The lesson priced: commit every
derived file and re-read the walls *before* starting the same-tree suite, or pay another 7 minutes.
The lane's own worklog is tracked, so landing it moves the census (land-q61's history was the clue:
"re-derive census after the land-q61 worklog").

**One deletion I believe in.** `dbecb75a3` — the floor already holds both shrunk budget rows and its
own `PINNED_WRITTEN_50`, so replaying it would only conflict with a newer pin.

**What I could not find.** No `rg` binary on PATH (`command -v rg` empty; `~/.pi/agent/bin/rg` works).
`check_sizes --changed 8ed86c438` prints "cannot split: no claim was made in this checkout" after the
verdict line — expected, the claim was never made here.

**Three lines for the next lane.**
1. Replay only the code commit first (`git cherry-pick --no-commit 62fc08369`; drop `STATE.md`), then
   the worklog; drop the budget/pin commit when the floor already has the rows.
2. Commit worklog + STATE + rederive (census/projection/concepts/walls) BEFORE `make land-suite`; the
   receipt digest is over `git ls-files -s`, so any later tracked edit stales it.
3. `PATH="$HOME/.pi/agent/bin:$PATH"` for anything that runs `rg`; `perl -e 'alarm 1500; exec @ARGV'`
   for the suite.

**Fixed forward.** `docs/concepts.md` was stale at the rebased tip (`load_style` consumers 203→202,
`law_share` lines 13→10) — `make concepts ARGS=--write`, committed before the walls were re-read.
Walls: `parameter-proofs` 17/17 and `scenarios` 49 re-read at `34c759b1e`; `sabotage` 47/47 BITE
exit 0 re-run at `082739e03` (stamp kept at `c5e9f4860`, inputs unmoved).

**Estimates.** Suite 414 s (evidenced, this tree, auto workers). Land-check 145 s (evidenced:
owner-tests 126.4 s + parity 8.4 s + pins/tip-audit ~10 s). Wall re-read after a doc commit: ~70 s
(evidenced: parameter-proofs 58.7 s + scenarios 8.8 s). Landing cost overall ~35 min wall
(unevidenced — no clock read at start; derived from the three suite runs plus ~10 min of probes).

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-q62 /tmp/wt-lq62 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git cherry-pick --no-commit 62fc08369", "exit": 1, "why": "conflict STATE.md"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "13 kept, 0 broken"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins + walls"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70, suite stale"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 2, "why": "1 failed test_concepts"}
{"t": null, "stamp": "none", "cmd": "make concepts ARGS=--write", "exit": 0, "why": "ledger"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 2, "why": "2 failed tip_audit walls"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls re-read"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 0, "why": "1867 passed 414.3s d8e03350464f"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "70/70"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=8ed86c438 LANE=base-reds-2", "exit": 0, "why": "6/6"}
{"t": null, "stamp": "none", "cmd": "make sabotage", "exit": 0, "why": "47/47 BITE 143.7s"}
```

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_needed`: the brief's own `make verdict`/`make reds` were unnecessary — the tip-audit and land-check pages answer the same question faster.
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
