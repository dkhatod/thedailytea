# lane/instrument-review — worklog

## Where I started

`/Users/dkat/Documents/cs/tea-pgstack` at `27c2b20dc` on `feat/postgres-slices-a-f`. The brief
listed nine subjects "on disk now". Five of the nine paths did not exist on that checkout:
`harness/scorecard/`, `harness/reds/`, `evidence/worklogs/`, `evidence/context/`, `evidence/lean/`.
Nothing was wrong with the disk — the instruments are on **unmerged lane branches**, and the
brief was written from the set of lanes that had reported rather than from the tree.

## The recon that paid

- `git log --all --oneline -1 -- <path>` — one command, and it names the branch and SHA that
  carries each subject. Cheaper than asking each lane and it survives their worktrees being deleted.
- `git branch -a --sort=-committerdate --format='%(refname:short) ...'` — 20+ lane branches, so
  "on disk" had to mean "on some branch". This was the single most useful command of the lane.
- `git worktree list` — the authors' worktrees are still on disk under `/tmp/wt-*`, so several
  instruments could be run **in place**, at the exact tree the author measured, with no copying.

## The recon that did not pay

- Grepping the integration `Makefile` for `reds` / `harness-docs` / `lanes-audit`: the targets are
  not there, so the absence was already known; the grep cost a command and told me only that the
  branch map was the right instrument, not the Makefile.

## What I could not find

_(updated below)_
