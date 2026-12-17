# floor-land-check-sizes-base-pass2 — work log

**Wall clock:** 2026-12-17T12:02-05:00 → (open)   **Commands:** ~12   **Guarded seconds:** walls 176.3 s
**Tip at start:** 34d5c55b4 (+ merge of lane/floor-land-check-sizes-base @ 3f7571191)   **Tip at end:** see `git log -1`
**Files touched:** 15 code/tests/docs + derived pins

## LOG

```jsonl
{"t": "2026-12-17T12:02:16-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T12:05:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/floor-land-check-sizes-base-pass2 /tmp/wt-fcsb2 origin/land/final5 && git merge --no-edit 3f7571191", "exit": 0, "why": "stacked merge; 6 conflicts resolved to base for derived/STATE/doc"}
{"t": "2026-12-17T12:12:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_check_sizes.py -q", "exit": 1, "why": "red first: 4 failed (sizes_argv missing, land_train argv unpaired, verify_commit proof RED no summary line, sweep 5 offenders)"}
{"t": "2026-12-17T12:14:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_verify_commit.py::test_nothing_changed_against_the_base_is_named_vacuous -q", "exit": 1, "why": "red first: Fake argv lacked --base"}
{"t": "2026-12-17T12:20:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_check_sizes.py scripts/tests/test_verify_commit.py -q", "exit": 0, "why": "green after one-owner helper + all callers switched"}
{"t": "2026-12-17T12:24:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census updated; reachable land_gate manual row healed -> deleted; report page rewritten; walls refreshed 4/4 green at 84b038679"}
{"t": "2026-12-17T12:34:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after §3/§6 and wall-matrix re-quote"}
{"t": "2026-12-17T12:36:00-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 0, "why": "lowered budgets recorded (land_train 681, verdict 517, verdict_sources 534); PINNED_WRITTEN_50 re-pinned c3ef569e..."}
```

## 1. Where I started, and why there

The review's blocker was exact at `34d5c55b4`: `scripts/verify_commit.py:297` ran
`check_sizes.py --changed ctx.base` with no `--base` (at HEAD == BASE the real child exited 2
`refused (... no --base)` and the proof row read RED `no summary line`), `test_verify_commit.py`'s
Fake answered exit 0 for any argv naming `check_sizes.py`, and the merged `scripts/land_train.py:148`
brought a second unpaired caller. The pair was hand-spelled in nine places, so one owner was the
class fix.

## 2. The recon that paid, and the recon that did not

- Paid: `git grep -- "--changed" scripts/*.py Makefile` plus an AST sweep of non-docstring string
  literals found every caller including the split-line `verify_commit` (`script = ...` on one line,
  `--changed` on the next), which the first lane's grep-on-one-line sweep missed.
- Paid: reading `scripts/size_budgets.json` before editing: `verdict_sources.py` (537), `land_train.py`
  (685), `verdict.py` (518), `static_delta.py` (341), `sabotage_catalogue.py` (259) and
  `verify_commit.py` (565) were all at their recorded budget; the edits stayed within them by
  moving `executed` to `verdict_answer`, dropping a redundant `default_suite` wrapper, and passing
  the script-inclusive argv in `static_delta`.
- Paid: running the real HEAD == BASE child through `verify_commit.measure` in a scratch repo — the
  new test reproduced the review's exact exit 2 before the fix and the vacuous green after.
- Did not pay: assuming `verdict_sources` could grow; adding `sizes_argv` made it 539/537, so the
  optional `sizes_pair` was dropped and `executed` (a pure path-matching rule) moved to
  `verdict_answer` with a re-export.

## 3. Decisions, and what decided them

- **One owner:** `verdict_sources.sizes_argv(base, script="scripts/check_sizes.py")` returns
  `(script, "--changed", base, "--base", base)`; `SIZES_COMMAND` derives from it. Every caller
  imports it: `land_check`, `land_gate` (`sizes_argv("{base}")[1:]`), `quick`, `ops_queue`,
  `verdict`, `static_delta` (`sizes_argv(base, str(script))`), `sabotage_catalogue`,
  `verify_commit`, `land_train`, and `verdict_sources` itself. The Makefile cannot import; its
  two spellings stay pinned by `test_land_check_sizes.py`.
- **`verify_commit._check_sizes` uses the helper** (relative `scripts/check_sizes.py` under
  `cwd=ctx.tree`) and its proof-row label names both flags; **`land_train.default_per_branch`**
  uses `(sys.executable, *verdict_sources.sizes_argv(base))`.
- **Sweep:** `test_land_check_sizes.py::_unpaired_size_callers` parses every non-test `scripts/*.py`
  with `ast` (skipping docstrings and `Makefile::` guard ids), scopes `--changed` to the nearest
  call/list/tuple, requires `--base` in that expression, and scans non-comment Makefile lines that
  name `check_sizes` + `--changed`; `check_sizes.py` itself is the one exempt file (it defines the
  flag). `sabotage_discovery`'s Makefile guard regex now also requires `--base`.
- **`executed` moved** from `verdict_sources` to `verdict_answer` (pure rule, its stated home) and
  is re-exported as `sources.executed`; this bought the budget room without shrinking the reader.

## 4. Dead ends, with their price

- First helper draft had `sizes_pair` too: 539 lines vs 537 budget. Cost: one wc + red budget
  check; fixed by dropping the unneeded second helper and moving `executed`.
- Tried `python3 -m pytest` for mutation runs: returncode 1 with no output (system Python has no
  pytest). Cost ~1 min; switched to `uv run pytest`.
- Believed census IR was computed from imports only: `IR["escalation"]` matches the literal
  `verdict_sources`, so every module that now imports the helper gained `escalation`; the
  projection doc's §3 IR cells redded and were re-quoted from `census.json`.

## 5. What I could not find

No remaining unpaired caller or untracked refusal: `scripts/check_sizes.py`'s exit 2 when no
`--base`, no claim and no diff is kept (its docstring item 6). The Makefile still owns two shell
copies because make cannot import Python; the test pins both.

## 6. Where I waited

- Four-wall refresh at `84b038679`: 176.3 s measured (sabotage 167.5 s, parameter-proofs 76.8 s,
  scenarios 6.1 s, parity 11.3 s, run concurrently in the refresh); all four signed green.
- `test_projection_census.py`: 92 s first run (it re-ran census from a head tree), 4 s after.

## 7. What I would delete, and what I would keep

Delete: the two Makefile spellings would go if a make helper existed; until then keep them pinned.
Keep: `sizes_argv` as the only Python spelling and the AST sweep — a new caller now reds the gate
test instead of silently reaching HEAD == BASE.

## 8. What I would tell the next lane, in three lines

- Use `verdict_sources.sizes_argv(base)` for any new size-gate call; the sweep reds an unpaired
  literal in `scripts/*.py` or Makefile, including a split-line argv.
- `verdict_sources.py` is at its budget: adding a helper means moving a rule out (as `executed`
  went to `verdict_answer`) or trimming a wrapper.
- A worklog that names tools moves the projection census consumer counts again; re-run
  `rederive.py` after the worklog commit and re-quote §6.

## 9. Honest numbers

- Red-first: `test_land_check_sizes.py` 4 failed before the fix (helper AttributeError, land_train
  argv missing `--base`, verify_commit proof RED `no summary line` from exit 2, sweep 5 offenders:
  land_train:148, verify_commit:297 + label, sabotage_discovery:94 regex twice); `test_verify_commit.py`
  vacuous Fake pin failed (argv ended `--changed origin/main`).
- Mutations: unpair verify_commit → 3 tests red (Fake pin, real proof row, sweep); unpair
  land_train → 2 red (argv test, sweep); add an unpaired Makefile caller → sweep red.
- Budgets held: `verify_commit.py` 565/565, `land_train.py` 681/685, `verdict_sources.py` 534/537,
  `verdict.py` 517/518, `static_delta.py` 341/341, `sabotage_catalogue.py` 259/259,
  `test_verify_commit.py` 471/471.
- Walls: sabotage 47/47 BITE, parameter-proofs 17/17, scenarios 49, parity 76 passed at
  `84b038679`; census 96 universe / 88 orphans, tip-audit consumers 93|27|5|15|46, sum 307,
  reachable live 306 / manual 8, `PINNED_WRITTEN_50` c3ef569e...
- Checks: `verify-changed BASE=34d5c55b4` red once (`test_static_delta_base_env` saw the sweep's
  uncommitted `ast.AST` annotation) then green; `static_delta --base 34d5c55b4` PASS 0 introduced /
  0 pre-existing; `check_sizes --changed 34d5c55b4 --base 34d5c55b4` 17 files 0 over budget; seam
  gate 0 touches; `tip-audit --require-tip` 69/70 with the suite receipt red (the lander's) and
  0 of 4 walls STALE; `log-lint` own log green (36 historical logs red on base).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief named the files; `git grep` + AST was the exact inventory).
- `make explain` — not_used (read docstrings and tests directly).
- `make cost` — not_used (every child bounded; wall refresh 176 s measured).
- `make verdict` — not_used (no unattributed red after rederive; the lake read is the verdict's).
- `make lanes` — not_used (no claim conflict; single lane worktree).
- `make land-suite` / `verify-fast` / `verify-full` — not_run (forbidden in a lane; suite receipt
  red is the lander's).
