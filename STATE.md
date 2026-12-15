# STATE — `land/final2`

**Branch:** `land/final2`, cut from **`origin/land/ready` @ `71781af91`** (verified with
`git rev-parse --short origin/land/ready` → `71781af91`). Worktree `/tmp/wt-final`.
**Deviation the brief did not expect:** `land/final2` already existed at `330aa53fd`, and
`git merge-base --is-ancestor land/final2 origin/land/ready` is **true** — it is **107 commits
behind** the base with **0 commits of its own** (`git rev-list --count land/final2 ^origin/land/ready`
→ `0`). The brief's `git coworktree add /tmp/wt-final -b land/final2 71781af91` would have failed on
the existing branch. The stale branch is preserved as `land/final2-stale-330aa53fd` (nothing unique
on it); `land/final2` is recreated at the base. Push is additive: `origin/land/final2` did not exist.

**Landed (1):** `lane/reds-close` `ee19cd14c` → merge `5e87ac64c`, `--no-ff`.

**What the pass did NOT do, and this head had to:** its two `fixed` rows (`report-page-stale`,
`concepts-ledger-stale-at-the-integration-head`) are `STILL RED` if its regenerated pages are taken
as content, because a generated page's truth is the tree it was rendered on. Re-derived here:
`make report` → exit 0, measured at `45d9f8570`; `concepts.py --write` → `1160 shared concepts from
2525`. Three staleness tests `3 failed / 77 passed` → `1 failed / 79 passed`; the one left is
`review-rows-quote-no-finding`, `accepted` with an owner and an expiry (`2026-12-29`), and
`git diff 71781af91 HEAD -- evidence/reviews.jsonl` is empty, so it is base-owned.
**Not landed, and that is the §54 finding:** `lane/law-gate` `8dba4c0ae`. Its **merge changes 0
files** against the base (`merge-tree` tree vs `land/final2` → `FILES_CHANGED=0`): `scripts/law_check.py`,
`scripts/tests/test_law_check.py` and the `Makefile` `law-check` target are **already on
`origin/land/ready`**. The branch's 21 commits are history, not content; merging it would be a
no-op commit pretending to be work.

**The finding this pass owns (a second sighting of §54, so it is now a measurement, not a hunch):**
`git diff 71781af91...lane/reds-close` reports **86 files**; the **merge** changes **4** —
`docs/concepts.md` 7/5 (regenerated concept counts, 1157→1159 shared, 2520→2522), `evidence/reds.jsonl`
10/1 (nine decided rows + `report-page-stale`'s fabricated sha `static delta: committed 50 … live 0`
replaced with the real `at 7735a8e5b it said …`), `harness/report/report.{md,html}` 4/4 (regenerated).
82 of the 86 are **supersession**: the same content is on the head under other shas.

**Next:** `make reds` with the **full** suite pair is `NOT MEASURED` — SIGALRM at 295 s, rc 142,
226-byte log (§59 caps a command at 300 s; the run is 280–314 s). The narrow cut
`make reds ARGS='--suites scripts/tests'` (250 s cap, 6511 B) says `STILL RED` 0 · `UNTRACKED` 0,
13 `open` rows that are all `static::review code-2` and all another lane's. A supervisor should run
the pair with its own cap. Also unfixed and named, not patched: `scripts/check_sizes.py:470` prints an
out-of-scope path one character at a time (`', '.join(names_of(...))` double-joins a string).

_Also inherited, unchanged by this merge: everything in the `land/batch2` notebook that used to live
here — `git show 330aa53fd:STATE.md` (that branch had `819eab` behind it, 3 landings and 3 reverts)
and `git show lane/reds-close:STATE.md` (byte-identical to the base's). A lane notebook has one live
"Next:"; the prior ones are one `git show` away._
