# land-q59 — work log

**Wall clock:** 2026-12-16T20:31:38-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 6296bfc74   **Tip at end:** 6296bfc74   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T20:31:38-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T20:32:00-05:00", "stamp": "observed", "cmd": "git fetch origin && git rev-parse origin/land/final5 lane/land-suite-parallel", "exit": 0, "why": "re-derived: floor 480625e49, lane 718f1c833cbf, merge-base 0aab0be8e"}
{"t": "2026-12-16T20:34:00-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/land-q59 /tmp/wt-lq59 origin/land/final5", "exit": 0, "why": "re-derived: own worktree; the main checkout was dirty and left alone"}
{"t": "2026-12-16T20:37:00-05:00", "stamp": "derived", "cmd": "git rebase --onto origin/land/final5 0aab0be8e (9 commits)", "exit": 0, "why": "re-derived: 3 empty wall/receipt commits dropped; 6 conflicts, all derived, re-derived"}
{"t": "2026-12-16T20:38:00-05:00", "stamp": "derived", "cmd": "python3 evidence/projection/census.py (repeated at each resolution)", "exit": 0, "why": "re-derived: census 95 universe; tip-audit consumer row re-derived with it"}
{"t": "2026-12-16T20:39:00-05:00", "stamp": "derived", "cmd": "python3 scripts/concepts.py --write", "exit": 0, "why": "re-derived: ledger 1165 shared from 2608"}
{"t": "2026-12-16T20:40:00-05:00", "stamp": "derived", "cmd": "uv run pytest (owning 8 files, serial)", "exit": 1, "why": "expected two reds: census/doc row drift and stale wall certificates naming Makefile"}
{"t": "2026-12-16T20:42:00-05:00", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "all four walls re-read at d3cee8c7a: sabotage 43/43 BITE, parameter-proofs 17/17, scenarios 49 cases, parity 76 passed"}
{"t": "2026-12-16T20:43:00-05:00", "stamp": "observed", "cmd": "uv run pytest (owning 13 files, -n auto --dist loadfile -p no:randomly)", "exit": 0, "why": "207 passed, 1 skipped (test_view clean-read baseline waits for the suite receipt)"}
{"t": "2026-12-16T20:44:44-05:00", "stamp": "observed", "cmd": "make land-suite  (clean tree, rg on PATH, 1500 s alarm)", "exit": 0, "why": "parallel receipt: 1847 passed / 4 skipped / 0 failed, 413.8 s, workers auto, digest 0a15e05c67ac"}
{"t": "2026-12-16T20:47:00-05:00", "stamp": "derived", "cmd": "make land-check BASE=480625e49", "exit": 0, "why": "6 of 6 green: owner-tests, parity 76, sizes 0 over, static delta 0 introduced, pins match, tip-audit 66/66"}
{"t": "2026-12-16T20:49:00-05:00", "stamp": "derived", "cmd": "uv run ruff check . && uv run ruff format --check . && uv run pyrefly check . --project-excludes harness-local/** ...", "exit": 0, "why": "0 findings; 2394 files formatted; 0 pyrefly errors"}
{"t": "2026-12-16T20:50:00-05:00", "stamp": "derived", "cmd": "uv run lint-imports", "exit": 1, "why": "12 kept, 1 broken: app.curated.flow -> app.curated.styles (pre-existing floor red, reported not fixed)"}
{"t": "2026-12-16T20:51:00-05:00", "stamp": "observed", "cmd": "make log-lint", "exit": 1, "why": "my own log was red: no §10 block and LOG held only the opening row — fixed here, then the receipt is re-taken at this tree"}
```

## 1. Where I started, and why there

`git fetch origin` then `git rev-parse origin/land/final5 lane/land-suite-parallel` → `480625e49` and
`718f1c833cbf`; merge-base `0aab0be8e` (40 commits behind the floor). Worktree `/tmp/wt-lq59` via
`git coworktree add -b lane/land-q59 /tmp/wt-lq59 origin/land/final5`; `git rebase --onto
origin/land/final5 0aab0be8e` on a copy of the lane branch (`lane/land-q59`), leaving the reviewed
lane branch untouched. First read was the brief and `docs/harness/HEAD.md`.

## 2. The recon that paid, and the recon that did not

- `git diff --stat <mb>..lane` before rebasing named the 17 files and told me the conflicts would
  be derived-only (`STATE.md`, `census.json`, projection doc §6, `docs/concepts.md`,
  `tip_stamps.json`) — no code conflict occurred.
- `git grep -l -E "tip-audit|tip_audit"` with and without the commit prefix explained the census
  drift: `STATE.md` is in the `docs` bucket (39 KB read, one 5-line diff explained docs 3→2) and
  the lane's new worklog is a `records` row (24→25).
- Did not pay: a full `grep -rn PINNED_WRITTEN_50` over the tree (it reads 20 log pages before
  reaching `scripts/tests/test_check_sizes_write_tree.py`); the test that owns the pin is what
  answered it.

## 3. Decisions, and what decided them

- Wall-only commits (`699e11105`, `8df2a7a80`) arrived empty against the floor's `tip_stamps.json`
  and were resolved to base, per the brief: walls re-read once at the rebased tip, never signed
  from a stale input.
- The receipt commit arrived empty too; the receipt is re-taken at the rebased tip and committed
  alone (the digest is over `git ls-files -s` minus the receipt).
- `docs/projection-layer-design.md` §6 tip-audit consumer row follows `census.json` at the final
  tree (the doc test owns that equality).

## 4. Dead ends, with their price

- First `scripts/rederive.py` run on the dirty tree reported only census and skipped the report
  page and stamps: the two commit-pinned artefacts need a clean tree (one extra run, seconds).
- Read the brief's `harness.toml` premise (`[profile.ci] max_njobs = 4`) against the tree: at the
  floor `[profile.ci]` names no width (the one rung that must not clamp) and
  `[profile.laptop-shared]` is 2; the brief's number is stale, the tree's clamp is the design.

## 5. What I could not find

Nothing missing so far; `make evidence REL=…` exists at this base (only `make evidence PATH=…` is
the broken spelling).

## 6. Where I waited

`make lane-start` printed `capacity: waiting` (other lanes' `parameter_proofs` held 4/4 CPU);
waited ~38 s, then it proceeded. The owning test batch ran serial (123.8 s) because the lane's
parallel argv is in `land_check.py` and `make land-suite`, not bare `pytest`.

## 7. What I would delete, and what I would keep

Keep `scripts/rederive.py`'s clean-tree refusal for the report page and stamps: it is the reason a
lane cannot commit a dirty-tree report. I would delete the four stale one-off review followups'
repeat cost by naming the followup file in the brief, but the brief already carries them.

## 8. What I would tell the next lane, in three lines

- Re-derive census after the worklog and STATE exist: both are tracked files whose text changes the
  consumer buckets (`tip-audit` docs/records).
- Wall-only and receipt-only lane commits rebase to empty; drop them and re-read/re-run once at the
  tip — never carry a base-tip certificate.
- `scripts/rederive.py` skips report+stamps on a dirty tree; commit the derived pins first, then run
  it clean.

## Estimates (evidenced | unevidenced)

- Rebase conflicts are derived-only (evidenced: 6 conflict files, all derived).
- `make walls-refresh` after the Makefile move re-signs all four walls (evidenced: 2 tip-audit tests
  red naming `Makefile` stale).
- Parallel `make land-suite` wall at this tip ~380 s at 2 workers (unevidenced until the run).

## 10. Tools I did not use, and why
- `make find` — `not_needed`: the brief named the files and `rg` was on PATH after `export PATH=~/.pi/agent/bin:$PATH`.
- `make explain` — `not_used`: the gates I met were named by their own tests' `next  …` lines; no per-gate lookup was needed.
- `make cost` — `not_run`: the only heavy commands were priced by their own receipts (land-suite 413.8 s, walls 177 s).
- `make verdict` — `not_needed`: `make land-check` and the owning tests answered "is this red mine" directly.
- `make lanes` — `not_needed`: worked in `/tmp/wt-lq59` on a fresh branch; the main checkout's dirty tree was never touched.

## 11. What I got wrong, and what caught it
The first worklog I wrote was red in `make log-lint`: no §10 block, and `## LOG` carried only the
opening row. I had read `WORKLOG.md`'s block shape and still wrote prose; the lint is the reason it
was caught in the same lane. Fixing it changed a tracked file, so the receipt committed before the
fix no longer matched the tree; I uncommitted it, restored the base receipt, committed the log fix
and re-ran `make land-suite` on the final tree rather than leaving a digest that named another tree.
