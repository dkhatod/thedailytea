# lane/instrument-review — STATE

**Lane:** independent adversarial review of tonight's instruments. I built none of them.
**Deliverable:** `evidence/reviews/INSTRUMENTS.md` (6–8 KB, TL;DR first) + worklog
`evidence/worklogs/lanes/instrument-review.md`.
**Rule:** do not fix anything.

## Next command

Build a per-subject map (branch + SHA + path) via `git log --all --oneline -1 -- <path>`,
then time each instrument with `/usr/bin/time -p` and cross-check its numbers with an
independent command (raw file, not the instrument's output).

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

`git coworktree add /tmp/wt-review -b lane/instrument-review` at `27c2b20dc`, exit 0.
`git check-ignore evidence/...` → not ignored, so the review file commits normally.
