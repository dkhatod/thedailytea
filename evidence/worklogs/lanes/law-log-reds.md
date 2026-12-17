# law-log-reds — work log

**Wall clock:** 2026-12-16T13:46:45-05:00 → (open)   **Commands:** see LOG   **Guarded seconds:** unknown
**Tip at start:** 314f05206   **Tip at end:** see `git log -1`   **Files touched:** 31 (29 logs + LAW-QUEUE + STATE + this log)

## LOG

```jsonl
{"t": "2026-12-16T13:46:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git coworktree add -b lane/law-log-reds /tmp/wt-llr origin/land/final5", "exit": 0, "why": "worktree off origin/land/final5 = 314f05206"}
{"t": null, "stamp": "none", "cmd": "make law-check", "exit": 1, "why": "before: 1 red — LAW-QUEUE.md:588 §82 NOT PRESENT AT 9c0ab736f: scripts/probes/engine_ab.py"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 2, "why": "before (make rc): §10 28 red of 47 enforced; LOG 22 red of 49 enforced"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=law-log-reds", "exit": 0, "why": "opening row at 13:46:45"}
{"t": null, "stamp": "none", "cmd": "make law-check", "exit": 0, "why": "after: 0 red, 54 audited = 18 LANDED + 2 UNMERGED + 21 PROSE + 9 dated + 4 terminal"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "after: §10 48 enforced 0 red; LOG 50 enforced 0 red"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest harness/devx/tests/test_worklog_lint.py scripts/tests/test_law_check.py scripts/tests/test_law_absence.py scripts/tests/test_evidence_lane_start.py -q", "exit": 0, "why": "owning tests 115 passed in 17.44s"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=314f05206", "exit": 0, "why": "no python changed; doc sweeps green; static stage 10.5 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree; walls-refresh 0 of 4"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "65/65, 0 red, 0 of 4 STALE"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md`, then reproduced both reds at `origin/land/final5` =
`314f05206` in a fresh coworktree. `make law-check`: 1 red, §82 `NOT PRESENT AT 9c0ab736f:
scripts/probes/engine_ab.py`. `make log-lint`: §10 28 red of 47 enforced (brief said 26) and LOG
22 red of 49 enforced (brief said 21). The brief's `law-check` premise was half wrong: the row
already named the *new* path; the pin is older than the move.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/law_check.py`'s LANDED-tree check (`has_path(status.value, real)`), then
`git show ad3bfc320 -- docs/harness/LAW-QUEUE.md` — the move commit rewrote the row's path to
`scripts/probes/engine_ab.py`, which did not exist at the 9c0ab736f pin. Paid: the linter's own
docstrings (`worklog_log.py`, `worklog_lint.py`) and commit `2654a3cb9`'s backfill convention
(derived from the first commit, not `observed`). Not paid: assuming the linter exempted the
tracked logs in the baseline; the two pinned lists are separate and the LOG list is a literal.

## 3. Decisions, and what decided them

- §82 keeps its `9c0ab736f` pin (the retirement) and names only paths true at both the pin and
  HEAD (`harness/selftest.toml`, `scripts/tests/test_engine_ab.py`); the later move is named by
  sha (`ad3bfc320`), never by a path the pin's tree lacks. Rule unchanged.
- Worklog reds are data: backfill `## LOG` (opening row `derived` from the commit that added the
  log, command rows `none` where the log records no clock) and `## 10` (`not_known`, recorded
  after the fact from each log's own commands). No baseline or lint change.

## 4. Dead ends, with their price

None: the brief's log-lint counts were 28/22 at this tip, not 26/21 — re-derived before editing.
`make verify-docs BASE=314f05206` exits 2 on 4 pre-existing scrub findings (home paths in
`arm-b1.md:23`, `scripts-roles.md:4`, `test-value-queue.md:111`, `scripts/tests/test_arm_trace.py:75`);
each line is byte-identical at the base, and none is this change's.

## 5. What I could not find

Nothing blocked. `worklog_log_baseline.txt` is absent because `LOG_BASELINE` lives as a literal in
`worklog_log.py`; the §10 baseline is `worklog_baseline.txt`.

## 6. Where I waited

`make lane-start` and `make log-lint` each waited in the capacity queue (~6 s and ~30 s) on a
busy shared checkout.

## 7. What I would delete, and what I would keep

Delete: the stale new path in a `LANDED @ <old sha>` row — the gate caught it and the fix is the
row's own form. Keep: the linter's `NOT PRESENT AT <sha>` check; it turned a silent move into a
red.

## 8. What I would tell the next lane, in three lines

- A `LANDED @ <sha>` rule must name paths present at that sha *and* HEAD; moved paths cannot be
  named in it — name the stayers and the move sha.
- `make log-lint`'s two baselines are separate: `worklog_baseline.txt` (§10) and the
  `LOG_BASELINE` tuple in `harness/devx/worklog_log.py`.
- Re-derive `make law-check` / `make log-lint` counts at your own tip before trusting a brief's.

## 9. Honest numbers

Before: law-check 1 red; log-lint §10 28 red / 47 enforced and LOG 22 red / 49 enforced (both
reproduced at 314f05206). After: law-check 0 reds; log-lint §10 48 enforced 0 red, LOG 50 enforced
0 red (60 logs counted because the untracked corpus had one log in this worktree); owning tests 115
passed; static_delta PASS; tip-audit 65/65.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and the linter docstrings named every owner directly
- `make explain` — `not_used`: no unexplained red gate; the two gates are one script each
- `make cost` — `not_used`: both lints are ~1 s and verify-changed is scoped
- `make verdict` — `not_used`: no landing or merge; commit on the lane only
- `make lanes` — `not_used`: no shared tracked-file claim needed
