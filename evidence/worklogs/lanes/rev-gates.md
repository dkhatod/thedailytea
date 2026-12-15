# lane/rev-gates — the gates themselves, reviewed

**Task.** `harness-local/agent-workflow/briefs/REVIEW-PASS.md`, subject `rev-gates`: do `selftest`,
`reds`, `check_sizes`, `static_delta`, `quick`, `ops` prove what their names claim, and what can they not
see? Review only, no fixes. Subject: `origin/land/batch2` @ `771f3ffac` in `/tmp/wt-revg`
(`git coworktree add /tmp/wt-revg -b lane/rev-gates origin/land/batch2`; the newest pushed head was
`771f3ffac`, the same sha the brief names).

**Deliverables.** `evidence/reviews/GATES.md` (7 709 B page) · 6 rows in `evidence/reviews.jsonl`
(`grid: "gates"`, `subject_sha: 771f3ffac`, `expires: 2026-12-29`) · 11 rows in `evidence/reds.jsonl`
(`accepted`, owner + expiry, one per finding) · this log.

## What I did, in order

1. Read the brief, `docs/harness/HEAD.md` @ `771f3ffac`, `docs/harness/REVIEW.md` @ `lane/one-home`, then
   the six gates' sources: `harness/core/selftest.py` (594 L), `scripts/reds.py` (440), `check_sizes.py`
   (497), `static_delta.py` (362), `ops.py` (676) + `ops_page.py`.
2. Ran each gate under `perl -e 'alarm 300; exec @ARGV'`, recorded exit code and wall time.
3. Probed each with one deliberate lie: an absent binary, a `null`/missing field, an empty result, a
   malformed ref, a foreign JUnit.
4. Ran the gates' own tests (`scripts/tests/test_{reds,check_sizes,check_sizes_delta,static_delta}.py`
   + `harness/tests/test_{selftest,ops}.py`: 114 tests) and then the same selftest tests in a second
   clean worktree to separate a code red from a tree red.
5. Compared `static_delta` between two worktrees of one clone to test the named cross-worktree defect.
6. Wrote the six rows and the eleven findings, then verified them with `make reviews --check` (exit 0).

## Problems hit, and what they cost

- **`rg` lives only on the agent's PATH** (`~/.pi/agent/bin/rg`). Every gate that shells out to it
  therefore behaves differently in a `bg_run` job than in the shell: the first run of the selftest tests
  failed 2 of 27 with `FileNotFoundError: 'rg'`, and re-running in a clean worktree from the shell gave
  27/27. That accident is the strongest evidence in the review — it turned the absent-binary probe from
  a fixture into a measurement, twice, independently.
- **The tree must be clean for `reds`/`selftest` to say anything**, and `make ops` dirties it. So the
  order matters: every clean-tree gate was run before `make ops`, and `reds` after that is only
  observable as its refusal (`exit 2 — this tree has uncommitted work`). That is itself the finding
  (`ops-dirties-own-tree`).
- **`make reds` was not run end to end** (301 s > the 300 s cap, and it runs a full `harness/tests`).
  Its refusals and the `--from` path were measured instead; `reds-cost-four-numbers` records the four
  different values the tree carries for that one cost.
- **`make quick` does not exist on the subject sha.** `scripts/quick.py` is on `lane/quick-gate`
  (`8f8077b1d`) only. The row is a pointer with its absence proved, not a verdict — which is what the
  brief's "unlanded: check" asked for.
- **Two probes touched the tree and were removed**: `harness/probe_gate.py` (depth 1) and
  `harness/probe/gate.py` (depth 2), each alive for one command. Depth 2 turned the ruler red so the
  halt could be observed; depth 1 proved the scan cannot see it. `git status` after: only evidence.
- **`make ops` regenerated `harness/report/*` and `harness/scorecard/*`** as its job. Those were
  restored with `git checkout --` after the first run; the later runs rewrote them again, so the diff
  on this branch carries the pages `make ops` itself produced at `771f3ffac`. Not product code.

## What would refute this review

- A `discover_entry_points` call that returns a `scripts/` path (it globs under `ROOT/"harness"` only).
- `selftest` refusing `FileNotFoundError` (it does not — `_grep` has no `except`).
- `reds --from` exiting non-zero on a JUnit with 0 testcases (measured exit 0).
- Two worktrees disagreeing on `static_delta --only pyrefly --base 1084f1eaa` (they agreed to the
  finding on both checks and on the full run).
