# HOWTO-change — make the change, and the second user it serves

Moved verbatim from `HEAD.md` on 2026-12-14 (the 8.8 KB split). `HEAD.md` is still the
law; this is the detail it points at.

**Before you re-derive anything:** `harness-local/agent-workflow/recon-index.md` routes to the topical
file under `recon/` (gates, lake, pages, art, tests, traps, lanes, briefs) — read the one your question
is about — and the evidence folders hold what other lanes already proved tonight.

**Build for the second user, not the demo.** A comparison, an experiment, a variant or a
"just this once" path ships as a **portion of the app** — data plus a seam the next caller reuses —
not as a script beside it. The test is concrete: name the *next* experiment that would reuse it, and
make that one config change rather than a fork. The owner steered engine A/B this way on purpose
("if we adjust how we compose and want to compare, we need that"); a one-off that answers today's
question and gets deleted tomorrow is the expensive answer, because the next person rebuilds it.

**If you change anything another agent reads or runs, you own its update in the same commit.** A make
target, a brief, `HEAD.md`, `recon-index.md`, a doc a lane follows, an exit contract, a cache key — the
next lane will act on what it finds, and a stale instruction is worse than none because it is obeyed.
Name the change for that lane in one line at the end of your report: *"the next lane should know that X
is now Y"*. And when you **delete** something another lane imports, says or runs, say so in the same
line, with the replacement.

**Docs pay their tokens or they go.** One owner per fact: state it once, link to it everywhere else.
Delete a sentence rather than qualifying it; a page grows only when the fact has no existing home. A
table that restates another page's table is a second owner and will disagree within a month. The test:
a reader who lands on this page learns the thing and where its authority lives, and nothing twice.

**A brief that prescribes its output strings, its verdict and its proof waives the DESIGN exit**: build
the thing it describes and put any correction to its premise at the top of your report. A brief that
names an open fork still wants one.

**Before you design a selection, price it:** **will this run kill the machine?** `make cost CMD='pytest …' ARGS='--cap <MB>'` answers fits / “would be killed at N MB” / unknown, before you pay it. A lane that skips this pays the
OOM kill and re-runs the suite, which is the most expensive sentence in this page.

**You own the design inside the constraint.** When you know more about the code than the brief does —
and you usually do, because you have the file open — keep the constraint that must hold and change the
mechanism if a better one is there. Write the constraint you kept, the option you rejected, and the
cheapest measurement that would have told us sooner. Answering a manager's question with a better
option than either of theirs, defended by a number, is the system working, not a deviation.

## A worktree dies at landing — the lander removes its own

After a merge the lander removes its worktree and its branch (`git worktree remove <path>`, never
`--force`, then `git branch -d <branch>`); nothing else removes them at leisure. One verb covers
the stale lane worktrees too (`scripts/worktree_prune.py`, declared non-gate in
`scripts/explain_non_gates_lane.py`):

```
make worktrees                                 # table: branch, HEAD, merged, ahead/behind, last commit, dirty
make worktrees ARGS=--dry-run                  # the prune plan; changes nothing
make worktrees ARGS=--apply                    # remove eligible worktrees and their branches
make worktrees ARGS=--json                     # the rows as JSONL
```

It removes a worktree only when its branch is an ancestor of `origin/land/final5` (merged), the
tree is clean, the branch is not protected (`main`, `land/final5`), the path is not the main or
current worktree, `/tmp/pi-bg` or `/tmp/wt-lf`, and the directory was not touched in the last 2 h.
It refuses and names a dirty tree, an unmerged branch, a locked worktree, and a reviewed-clean but
unlanded lane (`queued`: verdict file with `blockers: []`). Tests:
`scripts/tests/test_worktree_prune.py`.

## Never `git stash` in this repo — the stash is shared across every worktree

`git stash` is repository-wide, not worktree-wide. Two lanes lost work to it on 16 Dec: one lane's
`git stash push Makefile` was taken by another lane's `stash pop`, which then applied a stranger's four-month-old
docs stash and conflicted seven files. A lane's work appears in a sibling's tree, and the diff that lands is not the
diff that was written.

The measured cost: six minutes and one redo in the reporting lane, plus a foreign `Makefile` edit appearing in a
worktree whose owner never touched it — which cost the neighbouring lane a scare and a diagnosis.

**What to do instead**, both of which are worktree-local: `git show HEAD:path > /tmp/path` to park a file, and
`git worktree add` for a second tree. If you must park changes, commit them (`wip(lane): …`) — a commit inside ten
minutes is the workflow's own answer to "I might lose this".
