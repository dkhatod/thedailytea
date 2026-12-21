# land-protect2 — the machine protection was proven on a branch and absent from the head

**Where this lane started.** `/tmp/wt-prot2`, a `git coworktree` of `tea-pgstack` at `land/batch3 @ 919d27cf8`, branch
`land/protect`. The claim (`make lanes LANE=land-protect2`) was made at `76ba02da5` after the merge, and re-made once: the
first claim named `harness/core/life_sources.py`, which does not exist — the module is `scripts/life_sources.py`. A claim
covers five code paths, so the release+re-claim cost one command. `§55` is right that the claim's sha is the base
`check_sizes --changed` measures.

**The state I found, in three commands.** `git merge-base --is-ancestor 5ea63e14d HEAD` → *not in HEAD*;
`ls scripts/reap.py harness/core/capacity_profile.py` → both absent; `git show 919d27cf8:conftest.py | rg xdist` → a comment,
not a hook. So `§62`'s "the fleet's width is now guarded at the source" described a branch, and `§63` had already written down
that failure without correcting it.

## What I landed

1. `76ba02da5` — `--no-ff` merge of `lane/cap-children` (3 commits: clamp · `reap`+ops+receipt width · the table reads them).
   Clean, no conflicts, 15 files / +1457.
2. `ad122cb60` — the six defects from `evidence/reviews/rev-code.md` (that page lives on `lane/rev-code`, not in the tree
   at the head — a brief that names a missing path is a finding, so I read it with `git show`).
3. `02522764a` — the docs that ship with them (`CAPACITY.md`, `LIFECYCLE.md`, and the two modules' own exit codes).
4. `093261e43` — a **split**, not a compression: two files were at their ceiling (`scripts/ops.py` 731/700,
   `harness/core/proc.py` 131/115).
5. `769cb3873` — the format/import-order findings my own files introduced.

## The recon that paid, and the recon that did not

**Paid.** `git diff --stat 919d27cf8...lane/cap-children` before the merge: it named `scripts/ops.py`, which told me the six
fixes would edit a file the merge had just changed, so the fixes were written against the merged text and not the head's.
Reading `scripts/reap.py`'s `candidates()` (40 lines) paid twice: it explained why a planted `ppid 1` child with a cwd under a
live claim is **kept**, and it showed my first plant was wrong (a lingering subshell meant `ppid` was 58321, not 1).
`git log --oneline -2 -- backend/app/curated/contracts/picture_marks.py` cost 0.2 s and proved the one surviving
`static_delta` finding is **not mine** (`a2b20f35d`, a restore commit that predates this lane; the file's bytes are identical
at `919d27cf8` and at the merge).

**Did not pay.** `rg '^### |^## ' LAW-QUEUE.md` — the file numbers its sections in headings, not `###`; the awk/sed range
spellings I tried first both returned the wrong 3 KB. `Read` on the 109-line `rev-code.md` came back `Cut, 7610 B`; the
`offset`/`limit` page is what worked, and that is `HEAD.md`'s warning earning its place.

## The dead end with a price, and the one deletion I believe in

**~12 minutes and five commands: the cap idiom this queue prescribes does not run anything.** `perl -e 'alarm 300; exec
@ARGV' 300 uv run pytest …` exits **0** with **no output**: `@ARGV` begins at the literal `"300"`, so `exec @ARGV` execs
`300`, fails, and perl reports success. I "proved" the clamp three times before noticing the log was 0 bytes — the third
sighting was a `wc -l` on a file I expected to be a page. The spelling is `alarm shift; exec @ARGV`, which is now in `§59`
with the rule that a capped command's receipt is **non-empty output**. This is the lane's best find: a guard that consumes
its own argument is a green that cannot fail.

**The deletion I believe in:** `harness/tests/test_ops.py`'s `test_a_source_that_cannot_be_measured_is_not_a_failure` read
`(page_dir / "2026-12-14.md")` **after** `ops.main(["--check", …])`. That test was the defect (d) comment test: it asserted
the page was written by the check, so the writer looked correct. It now reads the row's text from the writer and asserts
`--check` leaves the directory uncreated. Deleting the old assertion is the change; keeping it would have kept the bug green.

## What I could not find

- **Who owns `backend/app/curated/contracts/picture_marks.py|E501`.** `static_delta --base 1084f1eaa` reports 1 introduced,
  and it is pre-existing at the head (two lines past 100 columns in an 89-line restore). I did **not** fix it: the commit
  that put it there (`a2b20f35d`) says *"byte-identical to `lane/no-logos-wip`"*, so re-wrapping it would break the one
  property that commit promised. Handoff, not a silent edit.
- **A test that removes a binary from `PATH` for `facts`/`reap`** (LAW-QUEUE 47). I proved `life` (one test, empty `PATH`)
  and left the other two: their absent-tool paths are code, not refusals, and inventing a refusal there is a design choice
  with an owner, not a defect fix.

## Where I waited

Nowhere > 5 min. The longest single command was `make explain` (~35 s) and the slowest pytest file was
`harness/tests/test_capacity.py` (18 s for 40 tests, two workers). Everything else was < 3 s.

## Three lines for the next lane

1. `perl -e 'alarm shift; exec @ARGV' 300 …` — never the `exec @ARGV` spelling, and check the log is non-empty.
2. `scripts/ops.py` is now 597 lines with the queue in `scripts/ops_queue.py`; `harness/core/capacity.py` is **697/700** —
   one edit from red, and the next `max_njobs`-shaped change belongs in `capacity_profile.py`, not there.
3. `make reap` **keeps** anything inside a live claim's checkout, so a proof needs two plants: one under the claim, one
   outside it, and the outside one needs its parent shell killed before `ppid` becomes 1.

## Estimates (tagged)

- *evidenced*: 70-minute budget for merge + six fixes + docs + proofs — actual ~85 min, ~20 of them lost to the broken cap
  idiom and ~12 to two file splits; the six fixes themselves took 22 min (7 red tests, 5 green).
- *unevidenced*: that `ops --check`'s remaining behaviour (it still runs the steps, which write their own pages) is
  acceptable to the owner. I read §52 as "the check must not write **its own** output" and left the loop's steps alone;
  narrowing that would change what `--check` proves.
