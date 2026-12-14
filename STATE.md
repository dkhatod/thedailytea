# STATE — lane `claims-gate`

Worktree `/tmp/wt-cgate`, branch `lane/claims-gate`, base `lane/claims` @ `673752b64`
(**not** `land/queue` @ `3796715ab`: the register exists only on `lane/claims` — `git merge-tree`
says the two conflict in one place, the `Makefile`).

## Last thing that worked
`make claims ARGS='--score --lane claims-gate'` → `lane/claims-gate: 2 rows, 2 held, 0 open`.
45 tests green (`harness/tests/test_claims.py` + `scripts/tests/test_briefs_lint.py`),
`static_delta --base 1084f1eaa` PASS, `check_sizes --changed 1084f1eaa` 0 over budget.
The briefs gate is live and red: 72 active briefs in the manager checkout, 72 red on the claims rule.

## Last thing still moving
A fenced example of the shape is not a claim: `lint.py` reads the brief with fenced
blocks removed, so the first brief that explains the gate does not fail it. Test added.

## Last thing still moving (census)
`make explain` reported `1 unclassified` in this worktree and `0` at `27c2b20dc`: the
`claims` make target arrived with the register and was never classified, so
`scripts/tests/test_explain.py` went red on the base branch. A `NonGate` row is added (the bare call
is a table; `--check`/`--expired` are the opt-in verdicts) — 60 targets, 36 declared non-gate,
0 unclassified.

## Next command
`python3 harness-local/agent-workflow/briefs/lint.py | grep your-brief.md` — a new brief must carry a
`## CLAIMS` block of 1–3 rows or the line `Predicts nothing (reason: …)`.

## Open question
Should a lane close require the pasted `lane/<name>:` tally line in its report? Left undone: that is
a report-shape rule, and this lane owns the register.

## Deleted / not done
- 30 pre-existing baseline defects and 72 claims-gate reds are **not** retro-fitted: each brief needs
  one block or one opt-out line, and that is one writer per brief.
- `lane/claims` is unlanded; this branch stacks on it and must land after it.
- `lint.py` is unversioned by design (`.gitignore:12`); the edit was copied to the manager checkout
  and the test lives in the versioned tree (`scripts/tests/test_briefs_lint.py`).
