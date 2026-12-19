# land-train-pass2 — work log

**Wall clock:** ~22:05 → 22:30 (25 min, derived; `make lane-start` ran late at 22:24:51)   **Commands:** 8   **Guarded seconds:** unknown
**Tip at start:** 4084304d0 (lane/land-train)   **Tip at end:** 281694196   **Files touched:** 3 (+ this log)

## LOG

```jsonl
{"t": "2026-12-16T22:24:51-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~22:05", "stamp": "derived", "cmd": "git rev-parse --short lane/land-train; git merge-base --is-ancestor lane/land-train origin/land/final5", "exit": 0, "why": "base is 4084304d0, NOT in origin/land/final5 (8abaa7ce6); created /tmp/wt-lt2 with git coworktree add"}
{"t": "~22:11", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_train.py scripts/tests/test_land_train_refusals.py scripts/tests/test_land_check.py -q", "exit": 0, "why": "32 passed (18 + 5 + 9) before first commit"}
{"t": "~22:12", "stamp": "derived", "cmd": "mutation in place: scripts/land_train.py `if remote_sha != base_sha:` -> `if False:`", "exit": 0, "why": "red proof: test_land_train.py + test_land_train_refusals.py -> 2 failed, 21 passed; restored"}
{"t": "~22:13", "stamp": "derived", "cmd": "mutation in place: add --force to the push argv in scripts/land_train.py", "exit": 0, "why": "red proof: 1 failed (test_the_push_argv_is_a_plain_fast_forward_push), 22 passed; restored"}
{"t": "~22:16", "stamp": "derived", "cmd": "make verify-changed BASE=4084304d0", "exit": 0, "why": "green: static 8.0 s + tests 16.5 s = 26.2 s, 23 passed"}
{"t": "~22:17", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 4084304d0", "exit": 0, "why": "PASS, 0 introduced / 0 pre-existing"}
{"t": "~22:18", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/66 pass, 1 red = stale suite receipt at 281694196 (the lander's; never ran land-suite)"}
```

## 1. Where I started, and why there

Brief `harness-local/agent-workflow/briefs/land-train-pass2.md`, review `reviews/land-train.json`:
`lane/land-train` @ `4084304d0` is not in `origin/land/final5` (`8abaa7ce6`), so I based on the
lane branch as the brief's first clause says. Opened `/tmp/wt-lt2` with `git coworktree add -b
lane/land-train-pass2`. Read `run()` in `scripts/land_train.py` around the remote guard and push,
then `scripts/tests/test_land_train.py` (569/569 lines, at budget).

Correction to the brief's premise: the blocker was exactly as stated — the pytest `tmp_path` for
`test_a_moved_remote_stops_without_force` contains `.../test_a_moved_remote_stops_with0/...` and
the `land-train: train tree <path>` line prints it, so `"moved" in out.lower()` passed with the
guard removed. I confirmed the guard message in `run()` is
`land-train: STOP: the remote {remote}/{integration} moved: expected the floor {base[:10]}, found
{found} — nothing pushed, never forced`.

## 2. The recon that paid, and the recon that did not

- Paid: reading `run()`'s exact refused lines (`STOP at {lane}: per-branch proof exit {code}`,
  `STOP at the tip: floor check exit {code}`, `STOP at the tip: tip-audit exit {code}`) made each
  new refusal test assert its own line and the remote staying at the floor, not a substring.
- Paid: `_git`/`_remote_sha` take a `run: Runner` seam that defaults to `proc.run`, and
  `land_train.run(..., run_proc=...)` threads it everywhere — a wrapper recording argv closes the
  `--force` mutant (`add --force, guard intact` survived 18/18 before).
- Did not pay: paging `ctx_search` to read files that `read` had shown only as a cut stub; the
  files were small enough to read directly with `offset`/`limit`. Cost ~4 min, untimed.

## 3. Decisions, and what decided them

- Assert the exact guard stop line in `test_land_train.py` rather than renaming `tmp_path`: same
  two lines, file stays 569/569, and the phrase cannot be manufactured by a path. Reversible: one
  line.
- Put all new tests in `scripts/tests/test_land_train_refusals.py` (149 lines, new file inherits
  the 700 ceiling): `test_land_train.py` is at 569/569, and the brief forbids raising a budget row
  by hand. Reversible: delete the file.
- Subclass `lt.Recorder` in the new file (`Refusing`) instead of extending the budget-full fixture;
  imported the temp-git-repo fixture from the sibling test module (`import test_land_train as lt`).
- Recorded push argv through a `run_proc` wrapper and also asserted a moved remote issues **no**
  push argv at all; the remote-ref-unchanged assertion alone cannot distinguish "no push" from
  "server rejected a non-ff push" (the blocker's exact ambiguity).
- No change to `scripts/land_train.py`: no test proved a behavioural bug; production is safe by
  inspection (argv has no force, guard before push).

## 4. Dead ends, with their price

- First `make verify-changed` red: ruff E501 on line 1 of the new docstring (102 > 100) and one
  formatter fold; both fixed in the same edit round. Price: 2 runs, ~15 s. Signal: the scoped gate
  names the file and line.
- `make verdict` exits 2 `UNKNOWN, unmeasurable` on this worktree ("nothing measured at 28169419").
  I read it as the verdict needing a measured claim at the sha, not a code red; reported, not
  chased. Price: ~30 s.
- Looked for the worklog under `harness-local/agent-workflow/records/worklogs/lanes/` first; the
  enforced tracked set is `evidence/worklogs/lanes/`, and `make lane-start` is the writer. Price:
  ~1 min plus running `make lane-start` after the fact.

## 5. What I could not find

- The previous `land-train` lane's worklog on this tree (`evidence/worklogs/lanes/land-train.md`
  is absent; only `landing-*.md` exist). I could not read what that lane already knew about the
  vacuous assertion it shipped — a tool printing the owning lane per reviewed file would have
  saved the hunt.
- Any way to make `make verdict` answer at a lane sha without a claim/receipt; it printed exit 2
  UNKNOWN both before and after the commit.

## 6. Where I waited

- None ≥ 30 s. Longest commands: tip-audit ~15 s, `verify-changed` 26.2 s, three-file pytest
  17.8 s. The machine was not the bottleneck; context read cuts cost more than the tools.

## 7. What I would delete, and what I would keep

- Delete: `assert "moved" in out.lower()` (done here) — an assertion that passes on a test's own
  `tmp_path` is worse than none because it turns a red proof green.
- Keep: `make verify-changed BASE=<base>` — static + owning tests in 26 s, and its ruff/format red
  was the only correction this lane needed before the final commit.
- Keep the `run_proc` argv recorder: it is the only seam that catches a `--force` that never runs
  because the guard short-circuits.

## 8. What I would tell the next lane, in three lines

- On this fixture, never assert an output word that a pytest `tmp_path` line can contain; assert
  the exact `land-train: STOP: ...` line and check `_remote(root) == floor`.
- Push argv is only visible through `land_train.run(..., run_proc=recording_runner)`; add `--force`
  to the argv in a copy and watch the test go red before trusting it.
- Run `make lane-start LANE=<lane>` before the first probe: it creates the tracked
  `evidence/worklogs/lanes/<lane>.md` with the LOG block `make log-lint` requires.

## 9. Honest numbers

- `evidenced`: guard mutation -> 2 failed / 21 passed (this lane's pytest run); `--force` mutation
  -> 1 failed / 22 passed; `verify-changed` -> 23 passed, static 8.0 s + tests 16.5 s = 26.2 s;
  `check_sizes --changed 4084304d0` -> 2 files, 0 over budget (`test_land_train.py` 569/569);
  `static_delta --base 4084304d0` -> PASS 0 introduced; `tip-audit --require-tip` -> 65/66, 1 red
  (stale suite receipt).
- `unevidenced`: ~10 min saved for the next lane by the three-line trap list; the claim that no
  other refusal branch in `run()` is apposite to this brief (only per-branch/floor/tip-audit were
  cheap gaps, and own-tests/after-push checks are out of scope).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (I knew the two file paths from the brief/review).
- `make explain ARGS=<gate>` — not_used (no gate red needed decoding; tip-audit names its own red).
- `make cost CMD=… ARGS=--cap` — not_used (no children near a watchpoint; verify-changed printed
  its own caps).
- `make verdict` — wrong_shape (ran it, exit 2 UNKNOWN "nothing measured at this sha").
- `make reds` — not_run (tip-audit was the brief's gate).
- `make lanes CLAIM=… LANE=…` — not_used (single-lane worktree).
