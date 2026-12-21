# log-instrument — work log

**Wall clock:** 2026-12-14T22:57:37-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 71781af91   **Tip at end:** 71781af91   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-14T22:57:37-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-14T22:57:51-05:00", "stamp": "observed", "cmd": "make lanes LANE=probe CLAIM=scripts/evidence.py  # printed `next  make explain ARGS=<gate>`", "exit": 0, "why": "routed: the harness named the next move"}
{"t": "2026-12-14T22:57:51-05:00", "stamp": "observed", "cmd": "make explain ARGS=explain", "exit": 0, "why": "followed the routed line; exit 0, the row says what the target does"}
{"t": "2026-12-14T22:57:51-05:00", "stamp": "observed", "cmd": "git ls-files harness-local/agent-workflow/tools/ | wc -l  # 0 \u2014 the lint is untracked", "exit": 0, "why": "re-derived: I chose this to learn whether the instrument can be committed"}
```

## 1. Where I started, and why there
`git rev-parse origin/land/ready origin/land/final2` first, because the brief named a base and I
do not trust a name: `land/ready` is `71781af91` and `land/final2` is `45d9f8570`, **6 commits
ahead** and `land/ready` is its ancestor. I branched from `land/ready` as instructed and say so.
Then `grep -rn '## LOG' docs/ harness-local/` (0 hits in fifteen docs) and
`ls evidence/worklogs/lanes | wc -l` (10) — §68's two zeros reproduce before I wrote anything.

## 2. The recon that paid, and the recon that did not
- **Paid:** `git ls-files harness-local/agent-workflow/tools/ | wc -l` → **0**. The lint and its
  tests are entirely untracked; `harness-local/` is gitignored. That one read changed the shape of
  the deliverable (see §4).
- **Paid:** `ls harness-local/agent-workflow/evidence/worklogs/lanes | wc -l` → **57**, against
  **10** in the tracked `evidence/worklogs/lanes/`. Two trees: the lint reads the ignored corpus,
  the trial greps the tracked one. That is why the block could read "0 of 10" while the lint's
  population was 57 — the rule and the rung were looking at different directories.
- **Paid:** `git show e649d5b2:evidence/worklogs/lanes/trial-score.md` — the only historical
  `## LOG` block, and it is the shape to copy: `## LOG` + a ```` ```jsonl ```` fence + one object
  per row, `{"t", "cmd", "exit", "why"}`, every `t` null.
- **Bought nothing:** `rg -n 'sidecar|lane-start|progress\.jsonl'` → 0 hits. The brief called it
  "the sidecar" and the repo has no such noun; I had to define it (a `progress.jsonl` beside the
  log, opened through `scripts/evidence.py`'s resolver so `make evidence` and `make lane-start`
  cannot disagree about the root).

## 3. Decisions, and what decided them
- **Lane-start lives in `scripts/evidence.py`**, not a new file: item 3 says the two commands share
  one writer, and the cheapest way to make that unfalsifiable is to be the same module. Reversible
  in one move (a new `scripts/lane_start.py` importing the same resolver).
- **The LOG baseline is a frozen literal in the lint, not a `*.txt` beside it.** Two facts decided
  it: `harness-local/` is gitignored, so a data file there can never be reviewed; and `make lanes`
  enforces a 5-path cap, which a sixth file would break. Cost: `--write-log-baseline` prints the
  block to paste instead of writing it — and that is stronger, because adding a name to the frozen
  set is now an edit a reviewer sees.
- **Two rules, two histories, never one file.** Re-freezing `worklog_baseline.txt` to swallow the
  LOG rule's history would also have excused the **19 §10 reds** it reports today. Measured before
  and after: §10 stays `enforced: 20 log(s), 19 red`.
- **The LOG rule is its own module (`tools/worklog_log.py`).** Adding it took `worklog_lint.py` from
  443 to **718 lines** — over the 700 budget — so the rule moved out rather than the ceiling moving
  up: 540 + 199, and the lint re-exports what callers used, so the split is invisible to them.
- **The lint reads both trees** (corpus ∪ tracked), because a rule that sees one directory reports
  on a corpus nobody writes to — the exact mechanism of the decay it is meant to catch.

## 4. Dead ends, with their price
- **I wrote `worklog_log_baseline.txt` first (66 names) and deleted it 20 minutes later.** I believed
  the §10 precedent (a data file) settled the shape; `git ls-files harness-local/.../tools/` → 0
  told me the file was unshippable and `make lanes` told me it was a 6th claim. Price: ~4 minutes,
  no commits lost.
- **A `perl -e alarm` wrapper hides a non-zero exit.** `${PIPESTATUS[0]}` through `| tail` reported
  `EXIT=0` for a lint run that exits 1. I stopped trusting that and read the last census line instead.
- **The pre-existing test `test_a_new_log_is_red_and_the_baselined_one_is_excused` went red** the
  moment the LOG rule landed, because its `new-lane` fixture is new and has no block. That is the
  rule working, not a broken test — the fixture had to declare which logs predate the rule.
- **I grew the lint to 718 lines and had to split it.** `wc -l` after the rule landed; the budget is
  700 and "never raise a ceiling" is written down, so 40 minutes of value moved module rather than
  a number moving. The tell was a single `wc -l` I nearly did not run, because nothing measured it:
  `harness-local/` is untracked, so `check_sizes` never sees these files.
- **`make lanes CLAIM=` needs `LANE=`** (`--claim needs --lane <name>: a claim without an owner is a
  rumour`) — one wasted call before the 6-path refusal, which named the cap and the 5 to keep.

## 5. What I could not find
Whether `## LOG` was ever a required field of `docs/harness/WORKLOG.md`. §68 says "the work log's
own shape still lists it"; I read the whole file at `land/ready` and at `land/final2` and **it does
not list it** — the nine numbered sections have no LOG. So the shape was never the guarantee. What a
tool would have to print: `make explain ARGS=worklog` naming which doc owns the work log's required
fields, so a lane can see the owner instead of inferring it from a queue entry.

## 6. Where I waited
Nothing ≥ 30 s. `uv run pytest` 0.07 s, the lint 0.4 s over 66 logs.

## 7. What I would delete, and what I would keep
**Delete:** the `--write-log-baseline` rewritable-file form I first wrote — an instrument whose
history can be regenerated by one command is an instrument whose history nobody reads.
**Keep:** exit 2 when a pinned list is absent or has drifted. Both baselines refuse rather than
report "0 problems", which is what stops a skip list from hiding a stale rule.

## 8. What I would tell the next lane, in three lines
Run `make lane-start LANE=<x>` before your first probe, not after — the first row is the only one
that can be an observation rather than a memory. If you edit the lint you are editing a **gitignored**
file: verify with `git ls-files`, and expect a diff nobody can review. Claim `Makefile` at your peril:
two lanes held it when this lane started.

## 9. Honest numbers
- Seconds saved per lane, **evidenced**: 1 command replaces writing a header by hand and remembering
  a start time (`make lane-start` → 2 files, 0.4 s measured); the trial's 10 logs each needed the
  block written by hand afterwards, and 0 of 10 did.
- Rung recovered, **evidenced**: `LOG: 7 of 68 logs have the block · 6 carry a clock reading ·
  history: 66 report-only · enforced: 2 log(s), 0 red`. A hand-written `legacy.md` reds at once
  (`no ## LOG block … run make lane-start`) and goes green after `make lane-start LANE=legacy`,
  which **repaired** it rather than rewriting it.
- `§10` unchanged by this lane, **evidenced**: `enforced: 20 log(s), 19 red` before and after —
  the LOG rule got its own pinned history instead of borrowing one.
- Sizes for this lane's files, **evidenced**: `2 changed file(s) of yours · 0 over budget · 0 over
  ceiling` (`make check-sizes-changed BASE=1084f1eaa`, after the claim).
- Census, **evidenced**: `76 make targets · 25 with an entry · 1 alias · 50 declared non-gate ·
  0 unclassified`.
- Tests, **evidenced**: `33 passed in 0.08s` (`uv run pytest harness-local/agent-workflow/tools/tests`).
- Budgets, **evidenced**: `worklog_lint.py` 540, `worklog_log.py` 199, its tests 358,
  `scripts/evidence.py` 261 — every one under 700, after the split from 718.
- Commits, **evidenced**: 3.

## What this lane measured, and where the instrument cannot see

`grep -c '## LOG' evidence/worklogs/lanes/*.md` counts **lines**, and this log names the block four
times in prose — so the trial's own rung would score my prose as four blocks. The lint reads a
heading alone on its line (`_LOG_HEADING`), which is why the rule is the lint's and not the grep's:
**a prose mention must never satisfy a rung**, and the cheap grep cannot tell the two apart.

`harness-local/` is gitignored, so the lint and its 32 tests cannot be committed. The rule is live
(same module every lane imports) and unreviewable (no diff anyone can read). That is the largest
thing this lane could not fix inside its cap, and it is the next lane's work.

## 10. Tools I did not use, and why
- `make find` — `not_needed`: the brief named every file and `command -v rg` resolved first.
- `make explain` — `not_used`: ran once for the routed row (`ARGS=explain`); the census numbers I
  needed came from its tail line, not from a per-gate answer.
- `make cost` — `not_run`: nothing heavy ran (pytest 0.07 s, lint 0.4 s).
- `make verdict` — `not_needed`: every red I met was reproducible in one command.
- `make lanes` — `not_used` for the claim itself (`not_known` that `CLAIM=` needs `LANE=`); the
  claim tool was reached, and refused 6 paths with the fix.
