# cost-git — work log

**Wall clock:** 2026-12-15T00:54:44-05:00 → 2026-12-15T01:15:00-05:00   **Commands:** ~35 (unevidenced; the counter would be adapter B, which this lane does not have)   **Guarded seconds:** 0 of them over 60 s — every call under `perl -e 'alarm shift'` (120 s, 180 s, 240 s or 300 s)
**Tip at start:** cdeefdeb0   **Tip at end:** 1bd2d82df (+1 for this log)   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-15T00:54:44-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~00:57", "stamp": "derived", "cmd": "make lanes CLAIM='scripts/ Makefile harness/tests/' LANE=cost-git", "exit": 2, "why": "the brief's own claim expands to 323 files and is refused; five named paths claimed instead"}
{"t": "~01:00", "stamp": "derived", "cmd": "git log --format --numstat --summary (probe in /tmp)", "exit": 0, "why": "one call can carry churn AND create/delete modes — that fact decided the adapter's shape"}
{"t": "~01:03", "stamp": "derived", "cmd": "pytest harness/tests/test_lane_cost.py", "exit": 2, "why": "red first: ModuleNotFoundError: No module named 'harness.cost', 823 B log, committed before any product code"}
{"t": "~01:09", "stamp": "derived", "cmd": "pytest harness/tests/test_lane_cost.py", "exit": 0, "why": "green after one fixture fix: the re-add must be a mode creation, not a line count (10 passed)"}
{"t": "~01:10", "stamp": "derived", "cmd": "make lane-cost ARGS='--repo /tmp/portability-demo --base main'", "exit": 0, "why": "the portability proof: 2 commits, 1/1 files, churn 2, revert 1, span 60m, a.txt (2), nm x6"}
{"t": "~01:11", "stamp": "derived", "cmd": "make lane-cost (default window, 210 lanes)", "exit": 0, "why": "25.6 s serially, 3.9 s after a pool of 8 — the number that made the pool a decision"}
{"t": "~01:11", "stamp": "derived", "cmd": "make lane-cost ARGS='--base origin/land/final5'", "exit": 0, "why": "the base this repo actually integrates into: 7 lanes, 0.1 s, and rows that mean something"}
{"t": "~01:12", "stamp": "derived", "cmd": "make selftest / static_delta / ruff / ruff format / log-lint / law-check", "exit": 0, "why": "0, PASS, 0 findings, 0 unformatted; log-lint red on this log's missing §10 (fixed); law-check 2 NOT MEASURED"}
```

## 1. Where I started, and why there

At the collision: the brief names `make cost` and `scripts/cost.py`, and both already exist —
`scripts/cost.py` is a tracked 659-line tool that prices a pytest command you have not run, with its
own documented exit 1, registered in `scripts/explain_non_gates.py:128`, `harness/selftest.toml:263`
and `docs/harness/HEAD.md`'s five kit questions. So the first ten minutes went to reading the four
files that own that name, not to the row. The correction is at the top of the report and in
`make lane-cost`'s docstring: new names, existing contract untouched.

## 2. The recon that paid, and the recon that did not

**Paid (4 minutes, saved the design):** a probe repository in `/tmp` asking whether
`git log --format=… --numstat --summary` works in one call. It does, and `--summary` prints
`create mode` / `delete mode`, which is the only cheap way to answer "did this commit delete a path an
earlier commit of the branch added" — the second half of the `reverts` cell. Without that probe the
adapter would have needed two `git log` calls per branch (800 subprocesses instead of 400).

**Paid:** `harness/core/registry.py` and `harness/selftest.toml` before naming the package. A file
under `harness/<dir>/` counts as a command only if it imports argparse or carries `__main__`, so
keeping `harness/cost/*` as libraries means no manifest row, no valid/invalid probe, and no
`make selftest` change beyond one `[[registered]]` line for the CLI.

**Did not pay:** `make lanes CLAIM="scripts/ Makefile harness/tests/"` — the brief's own command
expands a directory to 323 files and the ledger refuses more than 5, exit 2. Cost: one call, ~20 s
including the read. The five-path claim works.

**Did not pay:** `make explain ARGS=…` on the *existing* `cost` row to learn its exit contract; the
module docstring said the same thing in one read. Cost: ~10 s.

## 3. Decisions, and what decided them

1. **New names, not a takeover.** `make lane-cost` / `scripts/lane_cost.py`. Taking `make cost` would
   have changed a documented public contract (exit 1 = "the lake cannot price some file") for a
   different subject, which AGENTS.md reserves for the owner. Reversal is a rename of one file, one
   target and three registry rows.
2. **One `git log` per branch, read by a pool of 8.** Measured: 210 rows serially = **25.6 s**,
   pooled = **3.9 s** (`make lane-cost`, 42000 B log). Rows are independent, so the pool is a
   constant and not a scheduler; `--lane` and `--base origin/land/final5` (7 rows) run in 0.1 s.
3. **The default window opens at the base's tip.** One sentence to explain ("what lanes have done
   since the last integration"), one `git log -1 --format=%ct` to compute, and it is the reason a
   default run is 210 refs and not 415. `--since <ISO date>` overrides it; `--since 1970-01-01` is
   every branch.
4. **`nm` is a word and `0` is never it.** The six recorder cells are constants in `git.py`, printed
   by `render.py`, and the JSON carries `"nm"` per cell rather than `null`. One test counts the six
   `nm` tokens in the row; the header prints `adapters: git`.
5. **Exit 0 or 2, never 1.** `scripts/cost.py` has a meaningful exit 1; a second tool with a
   different one would teach a lane to read a measurement as a red. Five cases are tests, including
   "no lane in the window" — an empty table reads as "everything was cheap", so it is 2 with the
   window named.

## 4. Dead ends, with their price

- **The `landed` definition after a squash-merge.** I first wanted "the branch's commits are in the
  base OR its tip is an ancestor". A squash-merge leaves no ancestry at all, so the honest answer is
  the measured one: `base..ref` empty = landed, and the docstring says a squash-merged branch is *not*
  landed by this definition. Cost: ~3 minutes of thinking about reflog-based reconstruction, rejected
  because it needs the reflog of another clone.
- **`make check-sizes ARGS=--changed`.** The recipe takes no `ARGS`, so the brief's command ran the
  whole-repo gate (1409 near-budget rows, 4172 B of log) instead of the lane's answer. Cost: one run,
  then the direct `.venv/bin/python scripts/check_sizes.py --changed` (346 B, rc 0). Finding: use the
  script, not the target, when you want `--changed`.
- **`make lanes CLAIM=…` with a directory.** Refused at 323 files; see §2.
- **`STATE.md`.** HEAD.md says write it at every commit, and the base file is the *landing*
  lane's page (`# STATE — land/final5 (landing lane \`land-devx\`)`: "a landing lane's page is
  the tree it was rendered on"). My wip commit replaced 124 lines of it with 13 of mine; it
  was reverted in `1bd2d82df` and this tracked log carries the next command instead. Cost: two
  minutes and one commit. Finding: the instruction and a tracked shared path disagree — the
  landing lane's `STATE.md` lives where every lane's would, so a lane writing one is a
  guaranteed merge conflict and a lost page.

## 5. What I could not find

- **`harness-local/agent-workflow/LAW-QUEUE.md`** — `scripts/law_check.py:78` hardcodes it, and it is
  in neither this worktree, the main checkout, nor `docs/harness/`. So `make law-check` is exit 2
  `NOT MEASURED` on this machine, on the base as well as here (the script is identical to the base).
  Reported, not fixed: it is another lane's file and my change adds no rule.
- **`make check-sizes --changed`** as a target — see §4.

## 6. Where I waited

Nowhere long. The longest single call was the 210-lane default run at 25.6 s before the pool, and
`make selftest` at 3.4 s. Every call carried an `alarm` cap and a log `wc -c`.

## 7. What I would delete, and what I would keep

**Delete:** `harness/tests/test_cli_split.py`'s assumption that `scripts/` tools are all `backend`-facing
— irrelevant here, not touched. **Keep:** `harness/core/proc.run`. The adapter owns zero
`subprocess` calls because that primitive already exists; `test_primitive_duplication` now proves a
raw runner under `scripts/` would be red, and `scripts/lane_cost.py` imports the harness instead.

## 8. What I would tell the next lane, in three lines

1. `make lane-cost ARGS='--base origin/land/final5'` — the default base is `origin/HEAD` = `main`, and
   against `main` every lane carries the whole `land/*` history (688 commits, churn 214 128): a true
   number that answers the wrong question.
2. Adapter B (the recorder) fills `cmds`, `fails`, `retry`, `readfirst`, `edits`, `mb` by joining on
   the branch — the row and the renderer do not change, only `RECORDER_CELLS` stops being all-`nm`.
3. `reverts`' second half needs `--summary`'s create/delete lines; if someone drops that flag, the
   re-add rule silently reads 0 and no other test would notice.

## 9. Estimates, tagged

- **Evidenced:** 210 lane rows in 3.9 s pooled / 25.6 s serial; 7 rows against `origin/land/final5`
  in 0.1 s; the portability row's seven cells; 10 tests pass in 1.30 s; `make selftest` 36
  registered, 7 instruments, 3.4 s.
- **Unevidenced:** ~35 commands run in ~20 minutes of wall clock (no counter in this lane, by design);
  adapter B would land in "~80 lines" (the brief's number, not measured).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the collision was found by reading `Makefile`, `scripts/cost.py` and
  `explain_non_gates.py` directly; a term search for "cost" would have returned the same three plus
  60 unrelated rows.
- `make explain` — `not_used` to learn what a tool does; used as the *proof* that the new target is
  classified: `make explain ARGS=lane-cost` prints its row, and the census counts it as a non-gate.
- `make cost` — `not_used`: every command here is a local git read under an `alarm` cap; the heaviest
  was 3.9 s. (And its subject is a pytest selection, which this lane never runs.)
- `make verdict` — `not_used`: the two reds I found were proved by content at the base, not by a test
  run — `test_primitive_duplication` fails identically because `scripts/claim_kit.py`,
  `scripts/evidence.py` and the test file are byte-identical to `origin/land/final5`.
- `make lanes` — `not_used` for discovery: `blocked` at the claim (`a claim covers at most 5 code
  paths`, the directory expanded to 323), then five named paths, exit 0.
