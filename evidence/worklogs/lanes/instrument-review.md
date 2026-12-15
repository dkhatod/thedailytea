# lane/instrument-review — worklog

## Where I started

`/Users/dkat/Documents/cs/tea-pgstack` at `27c2b20dc` on `feat/postgres-slices-a-f`. The brief listed nine
subjects "on disk now". At that tip, five of the nine paths did not exist. Nothing was wrong with the disk: the
instruments sit on **unmerged lane branches**, and the brief was written from the set of lanes that had
reported rather than from the tree.

## The recon that paid

- `git log --all --oneline -1 -- <path>` — one command, names the branch and the SHA carrying each subject.
  Cheaper than asking each lane, and it survives their worktrees being deleted.
- `git branch -a --sort=-committerdate --format='%(refname:short) …'` — 20+ lane branches, so "on disk" had to
  mean "on some branch". The most useful single command of the lane.
- `git worktree list` — the authors' worktrees were still mounted under `/tmp/wt-*`, so most instruments ran
  **in place**, at the exact tree the author measured, with nothing copied and nothing mutated.
- `git check-ignore -v evidence/...` — proved the deliverable is not gitignored before writing into it.

## The recon that did not pay

- Grepping the integration `Makefile` for `reds` / `harness-docs` / `lanes-audit` targets cost a command and
  told me only that the branch map was the right instrument, not the Makefile.
- Three passes of word-tightening on my own report shrank it 11206 → 10431 → 10297 B: **800 B for ~15
  minutes**. Replacing whole blocks shrank it 1998 B for 2 minutes. The lesson is ordering, not style.

## Dead ends, with their price

- `make reds` in the author's worktree exits 2 because that tree is dirty. **~4 minutes** spent before noticing
  the refusal was correct and my test bed was wrong; the fix was a clean `coworktree add --detach` (1 command).
- `find /tmp -maxdepth 3` found nothing: macOS `/tmp` is `/private/tmp` and my depth was one short.
  **~2 minutes**, and the page that would have said so is `git worktree list`.
- Timing `harness-docs` cold (19.98 s incl. venv build) then warm (19.05 s, 19.1 s): the venv was **not** the
  cost. **~1 minute** — cheap, and it stopped me publishing a wrong attribution.

## What I could not find

- `evidence/worklogs/blockers.jsonl` — on no branch (`git log --all -- '*blockers*'` → empty).
- `evidence/context/ETUDE.md` — on no disk path and on no branch; `lane/doc-etude` has no `evidence/` at all.
- `scripts/lanes_audit.py` / a closure instrument — on no branch.
- Whether `sweep_worktrees.py` refuses safely — **not tested**: running it removes worktrees, and a reviewer
  does not run a destructive command to grade it.

## Where I waited

Nowhere on the CPU: the longest command was `harness-docs` at 19.1 s, and every suite-shaped path
(`make reds`) ran once. The wait was in **byte-shaving my own page** — see above.

## The one deletion I believe in

In the "Per subject" section, the verdict and clause **restated the grid**. Deleting them (headers became
`**1 · `make scorecard`.**`) lost no decision and bought the room to paste a second refused lie. A report that
repeats its own table is charging the reader twice for one fact.

## Three lines for the next lane

1. Do not trust a brief's "on disk now" — run `git log --all --oneline -1 -- <path>` for every subject first;
   it took 20 seconds and changed the shape of this whole review.
2. `make scorecard ARGS=--check` and `make reds` are both **dirty-tree guards**: to measure them, make a clean
   `coworktree` at the tip SHA, or you will grade your own scratch files.
3. The instruments' own receipts live in `.cache/tdt-visibility/runs/`, which no coworktree carries — that one
   fact is why the scorecard reads `NOT MEASURED` on 11 of its 17 rows and is fix #1 by blast radius.

## Estimates

- **evidenced:** 6 of the 9 subjects needed no fix to be read (verdicts `trustworthy` ×2, `trustworthy with the
  stated gap` ×3, plus capacity's single defective column); the three absent ones are absent on every branch.
- **evidenced:** the whole review is reproducible from 26 commands (see the `LOG` block in the lane report).
- **unevidenced:** "a wrong instrument costs a lane an hour" (fix #3) — quoted from the HEAD standard, not
  measured here; I did not watch a lane lose an hour.
- **unevidenced:** that moving the receipts under `.worktreeinclude` costs "one line" — I did not implement it,
  and a `--receipts` default may be the cheaper seam.
