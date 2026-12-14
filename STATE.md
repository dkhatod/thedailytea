# lane/instrument-review — STATE

**Lane:** independent adversarial review of tonight's instruments. I built none of them.
**Deliverable:** `evidence/reviews/INSTRUMENTS.md` (6–8 KB, TL;DR first) + worklog
`evidence/worklogs/lanes/instrument-review.md`.
**Rule:** do not fix anything.

## Next command

The review is written and measured: `evidence/reviews/INSTRUMENTS.md` (8 verdicts, 3
NOT PRESENT, one lie pasted end to end, seconds per command, top-3 fixes ranked by blast
radius). Next: `make lanes ARGS='--release --lane instrument-review'`, and hand the report
to the director. **No instrument was fixed** — that is the lane's rule.

## The finding that reshaped the task (premise correction)

The brief says "subjects on disk now". On the integration checkout `feat/postgres-slices-a-f`
(HEAD `27c2b20dc`) **most subjects are not on disk**: `harness/scorecard/`, `harness/reds/`,
`evidence/worklogs/`, `evidence/context/`, `evidence/lean/` are all absent. They live on
unmerged lane branches. So each subject is reviewed **at the tip SHA of the branch that
carries it**, and every verdict names that SHA. `reds` was not landed as a branch named
`lane/reds`; a `scripts/reds.py` exists on a later branch.

## Open questions

- Does `make scorecard`'s `--check` ever return 2 (dirty) in practice, or is 2 dead code?
- Is the scorecard's second reader a real consumer or decorative?
- How does each instrument behave on a malformed/empty/null row (the deliberate-lie test)?

## Last thing that worked

`uv run python -m harness.scorecard --md` reproduced the `null` crash (`AttributeError`,
exit 1) and the empty-list refusal (exit 2, "lists no study") from a **copy** in this
worktree, `/tmp/studies.bak` restoring the fixture; no other lane's tree was touched.
`uv run python scripts/harness_docs.py` reproduced the finding-then-green-summary defect,
19.1 s, exit 1.

## What a successor inherits

- Every verdict is pinned to a branch SHA; re-run after a rebase by re-reading the SHA.
- The three absent subjects are absent on all 20+ branches, so they are not "missing from
  my checkout" — a successor can skip re-searching them.
