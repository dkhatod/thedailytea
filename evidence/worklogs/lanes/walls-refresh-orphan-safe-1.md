# walls-refresh-orphan-safe-1 — work log

**Wall clock:** 2026-12-18T03:04:55-05:00 → (open)   **Commands:** 39   **Guarded seconds:** unknown
**Tip at start:** 08386e4eb   **Tip at end:** pending final commit   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-18T03:04:55-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin land/final5 && git coworktree add -b lane/walls-refresh-orphan-safe-1 /tmp/wt-wros1 origin/land/final5", "exit": 0, "why": "start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_refresh_safety.py -q --timeout=30", "exit": 1, "why": "red-first: 8 failed, 2 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tip_stamps.py scripts/tests/test_tip_audit.py scripts/tests/test_sabotage.py scripts/tests/test_wall_refresh_safety.py -q --timeout=60", "exit": 0, "why": "owning tests: 89 passed before adding sabotage SIGTERM test"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_refresh_safety.py -q --timeout=40", "exit": 0, "why": "safety tests: 11 passed"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check scripts/tip_stamps.py scripts/sabotage.py scripts/wall_process.py scripts/tests/test_wall_refresh_safety.py", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed HEAD", "exit": 0, "why": "sizes: 0 over budget"}
{"t": null, "stamp": "none", "cmd": "mutation 1a: wall_process.py start_new_session=True -> False; pytest test_sigterm...", "exit": 1, "why": "mutation proof: orphan survives"}
{"t": null, "stamp": "none", "cmd": "mutation 1b: wall_process.py WallRunner signal tuple -> (); pytest test_sigterm...", "exit": 1, "why": "mutation proof: orphan survives"}
{"t": null, "stamp": "none", "cmd": "mutation 1c: wall_process.py restore_on_terminate signal tuple -> (); pytest test_sabotage_sigterm...", "exit": 1, "why": "mutation proof: mutant survives"}
{"t": null, "stamp": "none", "cmd": "mutation 2a: tip_stamps.py _pid_alive live check -> False; pytest live lock tests", "exit": 1, "why": "mutation proof: second refresh runs"}
{"t": null, "stamp": "none", "cmd": "mutation 2b: tip_stamps.py stale check -> True; pytest stale lock test", "exit": 1, "why": "mutation proof: stale lock never clears"}
{"t": null, "stamp": "none", "cmd": "mutation 3: tip_stamps.py after != before -> False; pytest concurrent tree tests", "exit": 1, "why": "mutation proof: stamp signed on moved tree"}
```

## 1. Where I started, and why there

I read `docs/harness/HEAD.md`, the three HOWTOs, the brief and `SELF-IMPROVE.md` rot #2. The brief
names `scripts/tests/test_wall_signal.py` as an owning test, but no such file exists at floor
`08386e4eb`: it lives on the unlanded branch `lane/wall-signal-followups-1` (`d81132368`). I
said so and put the safe-refresh proofs in the new `scripts/tests/test_wall_refresh_safety.py`.

## 2. The recon that paid, and the recon that did not

Paid: `scripts/tip_stamps.py` (refresh/record/RUN_CAP), `scripts/sabotage.py` (`run_catalogue`
restores in `finally`; `run_gate` already starts a session), `scripts/tip_audit.py` `WALLS`
(`Makefile`, `census.json` and `wall_process.py` are wall inputs), `scripts/size_budgets.json`
(`sabotage.py` was exactly at its 704-line debt budget). Did not pay: re-reading the 200-line
`census.py` consumer table; the worklog path was under `harness-local/`, not the tracked
`evidence/` tree.

## 3. Decisions, and what decided them

- **One process owner in `scripts/wall_process.py`.** Keeping the runner in `tip_stamps.py`
  crossed the 700-line ceiling (710) and left `sabotage.py` over its 704 debt budget. Moving
  `run_gate`, `WallRunner`, `stop_group` and `restore_on_terminate` into one 200-line module
  gives the second caller a shared owner and leaves both callers under budget.
- **Owner file in the git dir.** `<absolute-git-dir>/walls-refresh.lock` keeps the tree clean
  without a new ignore rule and names `{pid, start, lane}`; `LANE` wins over branch name.
- **Pre/post tree snapshot, not a watcher.** A wall legitimately mutates and restores its own
  file, so only the endpoint pair (full HEAD + `status --porcelain`) can say the tree held still;
  a transient concurrent edit restored before exit cannot be distinguished and is named in the
  docstring/report. The test that signs a mutate-then-restore wall is the neighbour guard.
- **`sabotage` restores on SIGTERM.** SIGTERM first lets the in-memory cache put the mutant back
  before SIGKILL; `run_gate` likewise kills its gate session on any exception.

## 4. Dead ends, with their price

- I first put the runner inside `tip_stamps.py`; `check_sizes --changed` showed 710 lines and
  `sabotage.py` 745, costing one extraction pass (~4 min) and a re-run of tests. Never compress
  to pass; split.
- I tested `_detached_refresh` by monkeypatching `subprocess.Popen`, which also stubbed
  `tip_audit.git`'s process runner and failed with `_FakePopen has no context manager`; the
  `_popen` seam costs one indirection and keeps git's subprocess real.

## 5. What I could not find

`scripts/tests/test_wall_signal.py` is not on the floor tree; the next lane should know whether
it lands before this lane or the two test files will collide on names. The census record-count
rot (#3) is still open, so this worklog still moves `evidence/projection/census.json` and the
sabotage wall input digest — I run rederive before the detached refresh and commit the refreshed
stamp.

## 6. Where I waited

The 180–230 s detached `make walls-refresh ARGS=--detach` (all four walls stale after the
`Makefile` and `sabotage.py` edits); no foreground long refresh was run.

## 7. What I would delete, and what I would keep

Delete the duplicate `run_gate`-shaped timeout/group logic that used to sit separately in
`tip_stamps` and `sabotage`; keep `RUN_CAP` and the "a run that printed none signs nothing"
rule exactly as written — both are unchanged and tested.

## 8. What I would tell the next lane, in three lines

Run `make walls-refresh ARGS=--detach`, read the printed `harness-local`-independent log path
under the git dir, then `make tip-audit`; do not edit tracked files while it runs. The lock is
`$(git rev-parse --git-dir)/walls-refresh.lock` — a dead pid is cleared, a live one refuses.
A wall is signed only when HEAD and the tracked tree match before and after; a concurrent commit
or dirty file returns 2 and leaves the old stamp byte for byte.

## 9. Honest numbers

- Red-first safety suite: 8 failed / 2 passed before, 11 passed after (evidenced: command lines
  above). Mutations 1a/1b/1c/2a/2b/3 each reddened the named tests (evidenced: six runs).
- `check_sizes --changed HEAD`: 0 over budget after split (evidenced). `sabotage.py` 681/704.
- Estimated 180 s saved per killed refresh by not orphaning a mutation wall; **unevidenced**
  (the incident's own 120 s tool cap is the only prior datum).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (I knew the owning files from the brief and grep)
- `make explain` — not_used (the brief and docstrings owned the gate contracts)
- `make cost` — not_used (the tests are fake-wall, under 20 s; no wide suite)
- `make verdict` — not_used (lane runs owning tests, never land-suite/verify-fast/verify-full)
- `make lanes` — not_used (single lane worktree; no shared file claimed)
- `make verify-fast` / `verify-full` — not_run (lane standard forbids; scoped gate only)
