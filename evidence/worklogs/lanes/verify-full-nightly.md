# lane/verify-full-nightly — work log

## LOG

Backfilled by `ci-green-after-land76-1` (make log-lint red at `3b048f13b`): the lane wrote no block; its Wall clock line reads 20:17 → 20:56 (~40 min) without a date, so the rows carry `stamp: "none"` and the commands its worklog records.

```jsonl
{"t": null, "stamp": "none", "why": "lane start", "note": "backfilled by ci-green-after-land76-1: wall clock 20:17 (undated); base origin/land/final5 = c7178e1f5"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/verify-full-nightly /tmp/wt-vfn origin/land/final5", "exit": 0, "why": "worklog §1: fresh worktree off final5"}
{"t": null, "stamp": "none", "cmd": "git merge lane/ci-calls-floor-pass2", "exit": 0, "why": "worklog §1: the stacked lane was not in final5, merged first (102cb490f, 33 files)"}
```

**Wall clock:** 20:17 → 20:56 (~40 min)   **Commands:** ~55   **Guarded seconds:** unknown
**Tip at start:** `origin/land/final5` = `c7178e1f5`   **Tip at end:** the `chore(receipt)` commit that closes this lane
**Files touched:** 2 workflows, 6 docs pages, 1 test file, 2 explain registries, 5 derived pins

## 1. Where I started, and why there

Brief first, then `git worktree list` (643 worktrees) → `/tmp/wt-vfn` free →
`git coworktree add -b lane/verify-full-nightly /tmp/wt-vfn origin/land/final5`. The brief says the stack
`lane/ci-calls-floor-pass2` may need merging first: `git merge-base --is-ancestor` said **not in final5**, so I
merged it (`102cb490f`, 33 files) before touching `verify.yml`.

**Two premise corrections, worth more than the diff:**

1. `verify.yml`'s backend job **still runs the slow lane on every PR today** (`backend-slow` step, line 241,
   `pytest backend/tests harness/tests -q -m slow`). The brief's "the slow half runs nowhere in CI once PR CI
   stops running it" is a forecast, not today's state — PR CI has not stopped. I built the nightly job anyway
   (the owner ruling needs a runner for that half, and the PR-side removal is explicitly out of scope) and said
   so in the job comment so the next reader does not think verify.yml already dropped it.
2. The doc/test line numbers in the brief (`docs/testing-and-deployment.md` l.67–74, `AGENTS.md` l.93–96) had
   moved to l.92–99 and l.103–109 — the *sentences* were the target and matched verbatim, so I edited by text,
   not by line.

**Four pages the brief did not name carried the same stale claim** (`the weekly soak ... make verify-full`):
`docs/decisions.md` l.144, `docs/testing-visibility.md` l.368, `docs/composition-engine-operating.md` l.216
("the full local suite is not covered by that job") and `docs/development-setup.md` l.200 (the command table).
A grep for `weekly soak` found them in one command; they are contradicted by the ruling in the same way the
four named lines were, so they were corrected in the same lane (ADR 0034 stays as written — an ADR is the
record of the decision it made, and the 16 Dec ruling supersedes it, not rewrites it).

## 2. The recon that paid, and the recon that did not
Paid:
- `grep -n '^  [a-z0-9_-]+:' .github/workflows/nightly.yml` — 10 jobs in 1 001 lines; `coverage` (l.117) and
  `drills` (l.547) already carry the Postgres 17 service, so the new job copies a block that exists instead of
  inventing one. One command, the whole design.
- `grep -rn "slow" .github/workflows/verify.yml` — found the `backend-slow` step and killed premise 1 above.
- `grep -rln "nightly.yml" harness/tests scripts scripts/*.py` — 8 owners; `test_verification_workflow.py` (at its
  782-line budget) and `test_nightly_jobs.py` (61 lines, un-budgeted). Choosing the un-budgeted file avoided a
  split that had nothing to do with this change.
- `scripts/rederive.py` — one command for census, EXPECTED, reachable, report and stamps; the merge's 7
  derived conflicts cost 3 commits instead of 7 hand bumps.
- `evidence/suite_green.json` carries `seconds` (645.6) — priced `make land-suite` before running it.

Bought nothing:
- `git worktree list` in full (643 lines, 51 KB returned as a stub) — the grep for `/tmp/wt-vfn` answered it.
- Counting the slow tests: `--collect-only` took **155 s** for "903/7413 collected (6510 deselected)". The count
  is good for the job comment, but 155 s of wall clock for a number. Cheap version: `grep -c` is not possible
  (the markers are parametrised), so this one is genuinely expensive.

## 3. Decisions, and what decided them

- **Merge the queued stack, do not rebase around it.** `verify.yml`'s header block is rewritten by
  `ci-calls-floor-pass2` (`Four jobs:` → `Seven jobs:`) and my edit is line 19 of the same block. Merging cost
  7 derived-artifact conflicts; not merging would have handed the lander a comment-block conflict on the one
  file the brief warned about. Reversal: `git revert -m 1 223c44f80`.
- **A new `slow-tests` job, not a step inside `coverage`.** `coverage` is the lake-filling job (30 min, serialised
  concurrency, actions:read, merged-lake steps, 430 lines); the slow lane fills no lake and must not lengthen
  that chain. A separate job is parallel, its own 30 min, its own red. Reversal: delete one block.
- **Bare `pytest`, no `observe run` wrapper.** verify.yml wraps its slow step because it ingests for the lake;
  nightly's slow lane reports and nothing reads its run row. One less verdict, same command the Makefile runs.
- **`timeout-minutes: 30`.** Not a guess: verify.yml budgets 40 min for the slow suite *plus* the fast cut, the
  drills, the seam gate and the observer.
- **Test file = `test_nightly_jobs.py`.** `test_verification_workflow.py` is at 782/782 (a new line reddens the
  budget gate); `test_nightly_jobs.py` already owns "what a nightly job's runner must carry" (its docstring is
  about the postgres service and `dailytea_test`), which is exactly the invariant the slow job needs.
- **Doc-string assertions on the old sentences**, not on the new prose: `"Run `make verify-full` on the final"`
  absent, `"the weekly soak"` absent, `"on the machine making the change"` absent from both workflow headers.
  Asserting my new wording would freeze a copy edit; asserting the old one fails if anyone restores the claim.

## 4. Dead ends, with their price

- **A new CI job has two registrations nobody's brief mentions.** `make verify-changed` came back red on
  `test_explain.py::test_every_ci_step_is_either_a_gate_we_explain_or_a_declared_setup`
  ("unclassified CI steps: nightly/slow-tests/Run slow tests …") and on
  `test_explain_setup_steps.py::…` (the three blocking SETUP steps of the new job). The fix was two files:
  a `StepRule` in `scripts/explain_shape_ci.py` (NOT `explain_shape_steps.py` — it is at 74/74 and its
  own docstring says a rule moves to the CI block rather than the budget being raised) and three
  `(workflow, job, step)` rows in `scripts/explain_setup_prerequisites.py`. Price: one 4-minute
  `verify-changed` that I could not read in full (see below) + about 3 minutes of finding the owners.
- **Editing `AGENTS.md` stale-ifies the `scenarios` wall.** `tip_audit --require-tip` after the doc commits:
  "scenarios: its certificate was read at 3f7455e43 and this tree is 4b76578f7: 1 of 127 input(s) have changed
  since (AGENTS.md)". The wall's input set includes `AGENTS.md`, so the last doc wording edit moves it; re-read
  is 8.4 s (`make scenarios` → 49 cases), and `rederive.py` does it and stamps it. Cost: one stale red, found
  only because I re-ran tip-audit after the doc commits — a lane that re-derives before its last doc edit ships
  a stale wall.
- **`make verify-changed | tail -40` loses the failure names.** verify-changed prints them above the
  summary; the names survive in `.cache/tdt-last-failures.txt` (3 lines). Cost: one `head` that would have
  been a re-run.
- **"A comment cannot break a test" — it can.** `test_nightly_selector_escapes_cannot_leak_into_coverage_gate`
  failed because `_step_block` reads the coverage job's last step up to end-of-section, and the comment block I
  put *above* `slow-tests:` is inside that span. The word `selection` in my comment reddened a gate about the
  selector escaping into a verdict. 1 test run (~2 s) to find, one word to fix. Trap: **job-header comments
  belong to the previous job's last step block.**
- **ruff format on the new test**: `make verify-static-delta` said `format: 1 introduced`. Fixed with one
  `ruff format`, re-committed. Price: one static-delta run (~40 s).
- **The merge moved the `>= 50` written set**: `scripts/tests/test_check_sizes_write_tree.py` was red on
  `PINNED_WRITTEN_50` (`a874663a` ≠ `b23c7fd1`) because both sides' new files are in the merged tree. Took
  `--theirs` in the merge, re-pinned at the merged tree, and shrank the comment to 46 lines so the file stays
  *below* the 50-line threshold — crossing it while pinning the set would have moved the hash twice.
- **`make verify-docs BASE=…` fails at `scrub`, not at my diff**: 4 home-path findings, all pre-existing at
  `c7178e1f5` (checked each with `git show <base>:<file> | grep -c`). The four checks after scrub
  (`check_doc_citations`, `adr_index --check`, `harness_docs`, `vocab`) pass when run by hand.

## 5. What I could not find

**The slow suite's wall time.** No page records it, `evidence/suite_green.json` times `scripts/tests` only, and
I would not run a 903-test Postgres suite on this laptop to price a CI timeout. What a tool should print:
`make cost CMD='pytest backend/tests harness/tests -q -m slow'` returning a measured seconds row from the lake
(the CI `backend-slow` run row exists — `observe sql` would have it, and I did not query it). That is the
command the next lane should run first.

**Where a non-lander lane's STATE.md goes.** `STATE.md` is tracked and is the *lander's* page (`land-q57`'s);
writing a lane state there would overwrite the landing record and dirty the tree for `rederive`/`tip-audit`.
I wrote my next-command notes to `harness-local/agent-workflow/evidence/logs/verify-full-nightly-STATE.md`
instead. HEAD.md's "write STATE.md at every commit" needs a per-lane spelling, or a `.gitignore` row.

## 6. Where I waited

- `make verify-changed BASE=c7178e1f5`: 4 m 15 s the first time (red, 3 failures), 5 m 40 s the second (green). It
  attributes the whole merged stack, not just my diff — the price of the merge. The 39-file pytest run is
  310 s, the counting step behind it another ~5 min, and `pytest_counts.py` is why it is minutes and not
  seconds.
- `make land-suite` at the final tree (the stack's own receipt says 645.6 s).

## 7. What I would delete, and what I would keep

**Delete:** the `verify.yml` `backend-slow` step, once this nightly job has run green one night — the PR that
runs the slow suite twice (once blocking a merge, once at 08:17) is paying for the same proof in two places, and
the owner's ruling was about exactly that. Not mine to remove (out of scope: PR-time gates); it is the lander's
one-line follow-up.
**Keep:** `scripts/rederive.py`. Five generated pins, one command, and it refuses to run half of them on a dirty
tree instead of writing a sha it cannot know. It turned a 7-conflict merge into three commits.

## 8. What I would tell the next lane, in three lines

1. Read the `verify.yml` header *at the tip* before merging `ci-calls-floor-pass2` — its "Seven jobs" rewrite and
   the "on the machine making the change" sentence sit 15 lines apart; merge the stack first, then edit.
2. A comment block above a job you add **lands inside the previous job's last step block** for every
   `_step_block`-based gate; the coverage gate forbids `selection`, `selector` and `escapes` in that span.
3. A new node in either workflow owes two registrations: `scripts/explain_shape_ci.py` (`StepRule`) and
   `scripts/explain_setup_prerequisites.py` (`(workflow, job, step)` for each blocking setup step). The
   census test names the step; reading `.cache/tdt-last-failures.txt` is faster than re-running.
4. `git merge` on two lanes' derived pins → resolve by taking one side, then `uv run python
   scripts/rederive.py` twice (it stamps only a clean tree), then `python scripts/tip_audit.py
   --require-tip` to name what is left (for me: only `evidence/suite_green.json`, i.e. `make land-suite`).

## 9. Honest numbers

- 903 slow tests of 7 413 collected, 155 s to collect — `evidenced` (command output above).
- `make land-suite` cost of the merged stack receipt: 645.6 s — `evidenced` (`evidence/suite_green.json` at
  `c7178e1f5`).
- Merge cost: 7 derived conflicts, resolved in 3 commits, ~8 min wall — `evidenced` (commit times 20:21–20:29).
- Would the nightly job have caught what the forest of doc headers claims? 1 test red on an absent job, 1 test
  red on stale prose, 1 test red on a comment word — `evidenced` (the `test(nightly): red` commit and the
  `selection` failure).
- CI minutes added per night: slow lane wall + 30 s service/uv install — **unevidenced** (section 5).
- `make verify-changed BASE=c7178e1f5`: 39 of 821 test files selected, **628 passed, 1 skipped, 0 failed**, static
  11.7 s + tests 310.0 s = 325.9 s, exit 0 — `evidenced` (run receipt-266cfe1089b4ef0b). The first run was red
  on 3 failures (the stale `PINNED_WRITTEN_50`, and the two explain registrations) — `evidenced`.
- `make verify-static`: exit 0 (ruff check, ruff format --check, pyrefly, vulture, reachable --check, check_sizes
  2 056 files / 0 over budget / 32 named debt) — `evidenced`.

## 10. Tools I did not use, and why

- `make find` — not_known: the brief named the files; I grepped. (Briefing defect: HEAD.md lists the kit but no
  brief repeats it.)
- `make explain` — not_known: the worklog records no use of it.
- `make cost` — wrong_shape for what I needed: it prices a local command against a memory cap; the timeout
  question was a *CI* budget, answered by reading verify.yml's 40 min.
- `make lanes CLAIM=…` — not_needed: a fresh worktree at `/tmp/wt-vfn`, nothing of mine is contested.
- `make reds` — not_used: the tree has no lake runs; `make verify-static-delta` + `make verify-changed`
  answer for it.
- `make verdict` — not_used: replaced by `make verify-static-delta` + `make verify-changed` (the brief names
  them; `verdict` reads the lake and this lane's tree has no pushed runs).
- `make verify-full` — skipped by rule (HEAD.md: never start a wide gate in a lane), and by the owner ruling
  this lane exists to implement.
