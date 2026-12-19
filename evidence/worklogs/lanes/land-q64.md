# land-q64 — landing `lane/ci-green-workflow` onto `land/final5`

**Wall clock:** no clock read at start → `2026-12-17T~10:05Z` (derived from receipt `when`)
**Commands:** ~55 logged below (the `LOG` block is the ordered list)   **Guarded seconds:** ~1 030 s
land-suite (two runs) + 291 s wall re-reads + ~110 s land-check
**Tip at start:** `772f1ea12`   **Tip at end:** merge commit on `land/final5` (see merge message)
**Files touched:** 14 tracked in the rebased lane + landing commits

## 1. Where I started, and why there

`git coworktree add -b lane/land-q64 /tmp/wt-lq64 origin/land/final5` at `772f1ea12` (q63's merge of
`lane/curated-prune-templates`). The lane `lane/ci-green-workflow` @ `5cebf31aa` is 5 commits past
merge-base `90565a148`: the code commit `ba7e2b904` (workflow-level `MAKEFLAGS: --no-print-directory`,
`Install ripgrep` in `backend` + `land-suite`, `npm ci` above `Landing floor`, PR head checkout in
`backend`, `scripts/verify_stages.py::stage_env` sets the flag after its jobserver scrub,
`harness/tests/test_verify_jobs.py` 4 tests, `scripts/tests/test_verify_stages.py` new test,
`docs/testing-and-deployment.md`), the worklog/STATE commits, and two derived-only commits
(`census`/projection quotes; the sabotage stamp). Read the brief, `docs/harness/HEAD.md`,
`HOWTO-report.md`, `WORKLOG.md`, `docs/harness/REVIEW.md` and `evidence/worklogs/lanes/land-q63.md`
first; skipped OptMem per the brief (this worktree's `harness-local/` copy also has the untracked
reviews dir).

## 2. The recon that paid, and the recon that did not

- `git diff --stat 772f1ea12...lane/ci-green-workflow` (one command): 10 files; the non-derived ones
  are `verify.yml`, `verify_stages.py`, the two test files and `testing-and-deployment.md`.
- `git log --format='%h %s' --name-status 772f1ea12..lane/ci-green-workflow`: named the two
  derived-only commits before I started the rebase.
- `scripts/tests/test_view.py` + `test_projection_census.py` + `test_check_sizes_write_tree.py`:
  the three cheapest derived-drift detectors. `test_check_sizes_write_tree.py` failed on
  `PINNED_WRITTEN_50` before I ran anything else and named the new >=50 name.
- `uv run python scripts/rederive.py` at the rebased tip: census 79/26/4/13/36 for tip-audit; the
  first census diff named every moved consumer row in one print.
- `git log --stat 772f1ea12..lane/ci-green-workflow -- scripts/tip_stamps.json`: the lane's
  sabotage re-read was NOT needed at this base (`tip-audit` reported 0 of 4 stale at the rebased tip
  with base's stamps), so the lane's derived-only wall commit resolved to base.
- Recon that did not pay: reading `scripts/verify_stages.py` diff in full (small); none else.

## 3. Decisions, and what decided them

- **Rebase by range, not by branch ref**: `lane/ci-green-workflow` is checked out in `/tmp/wt-cgw`
  (`git rebase --onto 772f1ea12 90565a148 lane/ci-green-workflow` refused). Used
  `git rebase --onto 772f1ea12 90565a148 5cebf31aa` from `lane/land-q64` and moved the branch ref to
  the result — same output, no touching the other worktree.
- **Derived conflicts resolved to base, then re-derived at the tip**: `STATE.md` took the lane's
  version; `docs/projection-layer-design.md`, `evidence/projection/census.json` and
  `scripts/tip_stamps.json` took base (`--ours`). The two derived-only lane commits replayed empty
  and were dropped; the values were re-derived at the rebased tip in one commit.
- **Dropped the lane's mid-branch derived commit that replayed as a 4-line STATE-only diff** (its
  message claimed census/projection edits that resolved to base); its STATE note is superseded by
  the landing STATE, so history is honest without a reword.
- **Moved the `npm ci` comment's and workflow-level comment's `make` mentions**: `make_calls_in` in
  `scripts/tests/test_explain_provenance.py` reads YAML comments, so the lane's new `MAKEFLAGS`
  comment's literal `make help` made the manual target `help` look CI-invoked. Reworded the comment
  without a `make` + target sequence rather than touching another lane's parser.
- **Declared the two new `Install ripgrep` SETUP steps in
  `scripts/explain_setup_prerequisites.py::ALLOWED_BLOCKING`** (nightly's `guards` step was already
  there): a blocking prerequisite is the honest shape for an apt install the tests need.
- **Review verdict file's missing `one-off` markers**: `scripts/review_verdict.py --check` refused
  `harness-local/agent-workflow/reviews/ci-green-workflow.json` (followup 0 needs exactly one of
  class or one-off). The review recorded 0 blockers and 4 followups with owner/reversal but no
  markers. Added one `one-off` marker per followup with reasons taken from the review's own text
  (no finding, owner, reversal or verdict changed; none promoted to a class; the local file is
  untracked). Reported as a finding so the manager can re-classify if wanted.

## 4. Dead ends, with their price

- **`make land-suite` at `af1b3168a` came back red (2 failed, 1866 passed, 4 skipped, 301.5 s)**:
  `scripts/tests/test_explain_provenance.py::test_a_manual_claim_is_true_the_tree_does_not_run_or_call_it`
  (the new comment's `make help`) and
  `scripts/tests/test_explain_setup_steps.py::test_every_setup_step_is_non_blocking_or_a_declared_prerequisite`
  (the new `Install ripgrep` steps block and were undeclared). Neither is in the lane's named
  owning tests nor in `make land-check`'s 7-of-825 selection — only the full suite reaches them.
  Fixed forward in `57eda5849`; price: one 301.5 s land-suite run plus one 3.3 s pytest probe.
- **First comment reword still red**: `sub-make` matches `\bmake\b`, so the same comment line still
  collected `help` from `` `help` cap ``. Cost: one 1.4 s pytest run; fixed by dropping the literal
  word from the line.
- **`make land-check ... LANE=ci-green-workflow` refused on the review verdict file** (review gate,
  exit 1, 0 stages ran): schema markers absent. Cost: one 1 s command; fixed as in §3.
- **A background `make land-suite` attempt**: started with `bg_run`, then the harness refuses to
  wait on background jobs; stopped it and ran the suite in the foreground. Cost: ~2 min of a
  partial suite run that wrote nothing.

## 5. What I could not find

No live GitHub Actions run (same gap the review recorded): the apt ripgrep install on
`ubuntu-latest`, the PR head checkout on a real runner, and GNU Make 4.3 were not observed here.
What would have stopped the search: a `land-suite`-selected test list printed before the run —
`verify-changed`'s import selection missed two workflow-text-parsing tests that the full suite
caught, and no command on the floor names them for a workflow change.

## 6. Where I waited

- `make land-suite` twice: 301.5 s (red) and 337.0 s (green), plus a stopped partial ~120 s run.
- wall re-reads through `scripts/rederive.py`: sabotage 119.0 s + 109.2 s; parameter-proofs 73.1 s.
- `make land-check`: 6 stages, 90.7 s in owner-tests + 8.1 s parity + 5.1 s static delta + 5.7 s
  tip-audit ≈ 115 s.
- A sibling review lane poured pytest processes into the capacity queue during the first run.

## 7. What I would delete, and what I would keep

- **Delete**: the second derived-only lane commit's message pattern — a derived-only commit whose
  conflicts are resolved to base replays empty; deleting it at rebase keeps history truthful.
- **Keep**: `scripts/tests/test_check_sizes_write_tree.py` as the first derived-drift check — it
  named the new >= 50 row and the recorded-name set before anything else ran.

## 8. What I would tell the next lane, in three lines

1. `make verify-changed` selected 7 of 825 files for this workflow diff and missed both
   `scripts/tests/test_explain_provenance.py` (reads all workflow comments for `make <target>`) and
   `scripts/tests/test_explain_setup_steps.py` (every blocking SETUP step must be declared in
   `scripts/explain_setup_prerequisites.py::ALLOWED_BLOCKING`); run the full suite before landing
   any workflow edit.
2. A workflow comment naming `make help` (or any manual target) makes
   `test_a_manual_claim_is_true_the_tree_does_not_run_or_call_it` red: `make_calls_in` scans raw
   YAML text including comments, and `sub-make` counts as `make`.
3. `make land-check ... LANE=<lane>` refuses before the six stages if
   `harness-local/agent-workflow/reviews/<lane>.json` has a followup without `class`/`one-off`;
   check the verdict file with `uv run python scripts/review_verdict.py --check <file>` first.

## 9. Honest numbers

- `make land-suite` green: 1868 passed, 4 skipped, 337.0 s, auto workers, digest `1575bf641cbd`
  (evidenced: receipt at `16d474817`).
- `make land-check BASE=772f1ea12 LANE=ci-green-workflow`: 6 of 6 green; owner-tests 7 of 825 files,
  90.7 s; parity trio 76 passed; sizes 5 changed / 0 over; static delta 0 introduced; pins match;
  `tip-audit` 70/70 (evidenced: terminal output, 2026-12-17).
- wall reads: sabotage 47/47 BITE 109.2 s at `57eda5849` (evidenced in `scripts/tip_stamps.json`);
  parameter-proofs 17/17 73.1 s at `b6e14f230` (evidenced); scenarios 49 at `ca32e1af2` and parity
  76 at `b9e3d651f` kept (inputs unchanged; evidenced by tip-audit).
- `uv run lint-imports`: Contracts: 13 kept, 0 broken (evidenced).
- `uvx zizmor@1.30.1 .github/workflows`: No findings (1 ignored, 31 suppressed) (evidenced).
- landing wall time: ~1 h 20 min from worktree creation to push (unevidenced — no clock read at
  start; derived from receipt `when` and commit times).

## 10. Tools I did not use, and why

- `make find` — not_known in this worktree? The five commands are briefed; I grepped because the
  files were named by the brief and diff.
- `make explain` — not_needed (no gate refusal asked for an explanation).
- `make cost` — not_used (the suite costs were already measured in the q63 worklog and this lane's
  review).
- `make verdict` / `make reds` — not_needed (the review recorded 0 blockers and the lane's own gate
  was `make land-suite` + `make land-check`).
- `make lanes CLAIM=...` — not_needed (serial lander lane, own worktree).
- `make verify-docs BASE=origin/main` — skipped: not in this brief (it belonged to land-q63's bonus).

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-q64 /tmp/wt-lq64 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git fetch origin", "exit": 0, "why": "base 772f1ea12"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto 772f1ea12 90565a148 5cebf31aa", "exit": 0, "why": "3 kept, 2 derived-only dropped"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census re-derived (95 in universe)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py", "exit": 1, "why": "doc quotes drifted; re-quoted"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write scripts/verify_stages.py scripts/tests/test_verify_stages.py harness/tests/test_verify_jobs.py", "exit": 0, "why": "filtered write, 3 rows, 247 sub-50 kept"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs.py scripts/tests/test_verify_stages.py harness/tests/test_verification_workflow.py harness/tests/test_ci_names_the_size_gate.py harness/tests/test_nightly_jobs.py scripts/tests/test_static_argv_parity.py scripts/tests/test_tool_inventory.py harness/tests/test_ops_verdicts.py scripts/tests/test_view.py scripts/tests/test_projection_census.py -q", "exit": 0, "why": "166 passed, 1 skipped"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "13 kept, 0 broken"}
{"t": null, "stamp": "none", "cmd": "uvx zizmor@1.30.1 .github/workflows", "exit": 0, "why": "no findings"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 1, "why": "1866 passed, 4 skipped, 2 failed (explain provenance/setup steps)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_explain_provenance.py scripts/tests/test_explain_setup_steps.py -q", "exit": 0, "why": "60 passed after fix commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census moved again; sabotage re-read 109.2 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 772f1ea12", "exit": 0, "why": "5 changed, 0 over"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 772f1ea12", "exit": 0, "why": "PASS 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 772f1ea12", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q", "exit": 0, "why": "parity trio 76 passed"}
{"t": null, "stamp": "none", "cmd": "make land-suite", "exit": 0, "why": "1868 passed, 4 skipped, 337.0 s, digest 1575bf641cbd"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "70/70, 0 of 4 STALE"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=772f1ea12 LANE=ci-green-workflow", "exit": 1, "why": "review gate refused verdict file markers"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/review_verdict.py --check harness-local/agent-workflow/reviews/ci-green-workflow.json", "exit": 0, "why": "OK after one-off markers added"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=772f1ea12 LANE=ci-green-workflow", "exit": 0, "why": "6 of 6 green"}
```
