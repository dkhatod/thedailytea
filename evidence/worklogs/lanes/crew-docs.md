NEXT: read `docs/harness/README.md` sec "One owner each" — it is now the single
statement of what is tracked law and what is manager-owned protocol, and
`.worktreeinclude` proves a worktree arrives with both.

# crew-docs — the protocol's missing door, and four reports that were one defect

lane: `lane/crew-docs` from `land/final5` (`803bbdcfb`). Budget 40 min.

## LOG

```jsonl
{"t": "2026-12-15T14:28:58-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-15T14:35:07-05:00", "stamp": "observed", "cmd": "git commit -F", "exit": 0, "why": "3 tracked files: .worktreeinclude, AGENTS.md, docs/harness/README.md"}
{"t": "2026-12-15T14:35:34-05:00", "stamp": "observed", "cmd": "git coworktree add --detach /tmp/wt-cd-proof", "exit": 0, "why": "55210 files under harness-local/, door present"}
{"t": "2026-12-15T14:40:00-05:00", "stamp": "observed", "cmd": "ruff check .", "exit": 0, "why": "All checks passed"}
```

**Wall clock:** 14:28 → 14:41 (13 min, incl. two guard re-runs and the throwaway's removal)   **Commands:** ~38   **Guarded seconds:** ~0 (every command under 2 s)
**Tip at start:** `803bbdcfb`   **Tip at end:** `09341f73c` + this log   **Files touched:** 4 (3 tracked, 1 ignored)

## 1. Where I started, and why there

Three commands, because half the brief was checkable before any edit: `git ls-tree` for the ignored
tree, `git show land/final5:.worktreeinclude`, and a throwaway `git coworktree add`. **Two of the
brief's four premises were false**, and saying so first is cheaper than building on them:

- "`harness-local/AGENTS.md` does not exist and never has" — false on disk: 1236 B, mtime 14 Dec
  10:33, whose own text records that three lanes lost cycles to its absence on 13 Dec. It exists and
  is **invisible**: not tracked (`git cat-file -e land/final5:harness-local/AGENTS.md` → fatal) and not
  in `.worktreeinclude`, so no worktree has ever had it. That is the defect, one word shifted.
- "`.worktreeinclude` should list `harness-local/agent-workflow`" — it already did (last line of the
  file at `803bbdcfb`), and it works: a worktree created from the shared checkout arrived with
  55 209 files and 32 GB of `harness-local/` in **1.18 s** (APFS reflink). The missing entry was the
  door, not the protocol.

## 2. The recon that paid, and the recon that did not

Paid: reading `~/.local/share/git-coworktree/include.go` (the binary's source) — 20 s to learn that
`.worktreeinclude` is **gitignore syntax matched by `git ls-files --exclude-from`** (`include.go:290-297`),
which is what made a one-line entry trustworthy without a manual. Paid: `git show land/final5:AGENTS.md`
next to `docs/harness/README.md` — the two sentences that contradict ("paths are pointers" vs "gone,
not pointers") sit 30 lines apart in the tracked tree. Paid: the throwaway worktree *before* editing
(1.09 s) — it converted "the include is broken" into "one line is missing", which is the whole fix.
Bought nothing (~10 s): reading `scripts/harness_docs.py` in full to consider adding a mechanical
check; the promoted set (`PROMOTED`) deliberately excludes `agent-protocol.md`, so the check would
have argued with an owner ruling instead of proving my line.

## 3. Decisions, and what decided them

- **Pointer, not a check.** The brief offers "a pointer or a copy-with-a-check". A check in
  `harness_docs.py` runs in CI, where `harness-local/` does not exist (`.gitignore:12`), so it would
  be green by absence — the failure this repo keeps paying for. Cost to reverse: one file.
- **One statement of ownership, in `docs/harness/README.md`** (four lines), not in `AGENTS.md` and
  not in `HEAD.md`: `AGENTS.md` is the invariants page, `HEAD.md` is the brief block, and a fact in
  two of them is the fork this brief exists to kill. `AGENTS.md` got only the two one-word/one-clause
  corrections it needed to stop contradicting.
- **Kill the line-number table in the door.** `harness-local/AGENTS.md` mapped `agent-protocol.md`
  with `sed -n '44,164p'` ranges that were already wrong (`## Behaviour` is at 44–173, the roster at
  174, not 165). A map of line numbers for a 302-line file changes whenever the file does; the
  replacement is `grep -n '^## '`, which cannot go stale. A defect seen twice is a missing foundation.
- **`evidence/worklogs/lanes/` is the exception, stated where the rule lives.** 33 tracked files
  against "Never commit work notes" — the rule was the wrong half, because `WORKLOG.md:3` and
  `HEAD.md` both *require* the log. `AGENTS.md` now names the path and its shape; nothing was
  untracked and no evidence was deleted.

## 4. Dead ends, with their price

- Read `index.go` (300 lines) looking for include parsing; it is the git index patcher. ~15 s, and
  the `grep -l` on `include` would have found `include.go` in one. Lesson: grep for the concept, then open.
- Assumed the copy would be slow (32 GB!) and planned a "measure first, maybe narrow the include"
  branch. Measured: 1.18 s / 55 209 files. The plan was worth nothing; the measurement cost 1 s.
- `make verify-docs` died at `harness.py scrub` (2 e-mail findings in test files I never touched)
  and never reached the doc guards. Recovered by running the four guards directly, then proving both
  reds identical at base. ~2 min, most of it the `uv run` first-build.

## 5. What I could not find

Whether `.worktreeinclude` should stop copying 14 GB of `harness-local/agent-workflow/evidence/`
(38 462 of the 39 786 files) into every worktree. Reflink makes it 1.18 s and ~0 bytes on APFS, so
there is no cost I can measure — but it is why 170 registered worktrees exist on a laptop with 85 GB
free, and no tool in the tree reports the count. A one-line `git worktree list | wc -l` in `make life`
would have told me whether that is a problem or a habit.

## 6. Where I waited

Nothing ≥ 30 s. The two `uv run` environment builds were 0.14 s and 1.4 s (warm wheel cache).

## 7. What I would delete, and what I would keep

Keep: the four lines in `README.md` — they are the only page a lane reads that now says who owns what.
Delete: the nine-line `sed -n` map in `harness-local/AGENTS.md`, replaced by one `grep -n '^## '` —
a table of line numbers for a file that changes is a defect with a date on it.

## 8. What I would tell the next lane, in three lines

A brief that says "X does not exist" may mean "X is ignored by git" — check `git cat-file -e` and
`git status --ignored` before you create anything. `.worktreeinclude` is gitignore syntax, matched by
git itself (`include.go:290`), so a new entry is provable in one `git coworktree add` (1.1 s here).
`make verify-docs` stops at `scrub`; run `scripts/harness_docs.py` and `check_doc_citations.py`
directly when you need the doc guards and prove the reds at base.

## 9. Honest numbers

- Worktree with the old include: 55 209 files under `harness-local/`, **no** `AGENTS.md`. Same
  worktree tree with the new include: 55 210 files, `AGENTS.md` 1054 B. Delta **+1 file**.
- `git coworktree add` cost: 1.18 s (source checkout) and 1.09 s (lane worktree), both under a 300 s cap.
- Doc guards at `803bbdcfb` vs `09341f73c`: `harness_docs.py` rc 1 with the same single finding
  (`scripts/explain_gate_selfaudit.py:33`), `check_doc_citations.py` rc 1 with the same two
  (`scripts/explain_targets.py:327,584`), `vocab.py` 0 red, `adr_index.py` 231/231 reachable.
  **Nothing introduced, nothing fixed** — all three are pre-existing and named in the report.
- `ruff check .` → `All checks passed!` rc 0, 0.43 s (one pre-existing invalid-`noqa` warning at
  `scripts/evidence.py:137`).
- Guard re-run at the final tip `d3b0cc152` (work log added): same one `harness_docs.py` finding and
  same two `check_doc_citations.py` findings, rc 1 both — a work log under `evidence/` is outside
  their `LIVE_ROOTS`, so it adds nothing to measure.
- Throwaway worktree removed with `git worktree remove --force /tmp/wt-cd-proof` (never `prune`):
  `git worktree list` 170 → 169 lines, `/tmp/wt-cd-proof` gone.
- `check_sizes.py --changed --base 803bbdcfb` → green, **vacuous**: 0 Python lines changed.

## 10. Tools I did not use, and why

`make verify-full` / `verify-fast` — the brief forbids a wide gate in a lane and others are in flight.
`harness task` — not a lane's tool. `memguard.sh` — no command here exceeded 2 s; nothing to guard.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
