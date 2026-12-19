# rev-code — work log

**Lane** `lane/rev-code` · **worktree** `/tmp/wt-revc` (coworktree off `origin/land/batch2` @ `771f3ffac`)
**Subject** the newest merged code: `capacity_profile.py`, `reap.py`, `quick.py`, `ops*.py`, `facts.py`,
`life_sources.py`. Review-only: no product file changed, no fix landed.

## Where I started

`git coworktree add /tmp/wt-revc -b lane/rev-code origin/land/batch2` → `771f3ffac`, the sha the brief named.
Claimed `evidence/reviews/rev-code.md` + `evidence/reviews.jsonl` as lane `rev-code` (90 min TTL). Committed
`STATE.md` at ~2 min, before reading a single subject.

**The first finding was the brief.** Three of its six named subjects are not on the base:
`git cat-file -e 771f3ffac:{harness/core/capacity_profile.py,scripts/reap.py,scripts/quick.py}` all fail and
`git ls-tree -r --name-only 771f3ffac | grep -Ei 'capacity_profile|reap|quick'` prints nothing. I proved absence
against the sha (`git show <sha>:path`), never against the worktree — LAW-QUEUE 38, which exists because a lane
reported `make life` absent from inside its own worktree. The three live at `fcf6fdd28` / `f55025664` /
`c8d2b572c` on no remote branch. So I reviewed them as **bytes at their own shas** and labelled them UNMERGED,
and the row verdict says a verdict about a branch is not a verdict about the head.

## Recon that paid

- **`git cat-file -e <sha>:<path>` before `ls`.** The worktree `ls` *was* the misleading first answer; the sha
  check turned "the brief is wrong" into a finding with a command in one call.
- **Reading the consumer, not the module.** `facts --check` looked like §52a's offender in the docstring and in
  the law; `main()` dispatching `--check` → `check()` and returning before `write(rows)` refuted it in one read.
  **The documented defect was already fixed; the law is what is stale.** Same method refuted two more
  suspicions (below).
- **xdist's source, not the hook's docstring.** The clamp's backstop *looked* broken by my first read of
  `_clamp_xdist` — it set `numprocesses`/`maxprocesses` and I stopped at line 181. Running the real function on
  a fabricated config showed `len(tx) == 2`; the next line rewrites `config.option.tx`, which is the only thing
  `NodeManager` reads. **I would have filed a false positive on the strongest module in the set.** The rule I
  keep: *a review finding about behaviour must be produced by running the code, not by reading six more lines.*
- **`scripts/reds.py` on a dirty tree costs 0.1 s, not 301 s.** The dirty guard is the first thing in `main`,
  so the §58 ordering finding was provable in a tenth of a second. `make reds` was never run.

## Dead ends, with their price

- **`setsid` does not exist on macOS** (~2 min). The first plant failed; `nohup … & disown` left the parent
  alive (ppid 53220). Killing the wrapper reparented the child to **ppid 1** in one `kill`.
- **A copied `/bin/sleep` named `pytest` was `Killed: 9` by the OS** (~2 min) — renaming invalidates the code
  signature. A `python3 -c 'time.sleep(150)'` matches `is_runner` (program startswith `python`) and survives.
- **Two parallel tool calls that shared a file.** I ran two `bash` calls in one block; one corrupted
  `harness.toml` while the other read it, and a second pair raced on `evidence/facts.jsonl` (the "empty ledger"
  lie read 42 rows). Both cost a re-run. **Dependent commands never go in one block** — that is the whole
  reason, and I paid it twice.
- **The dirty-tree guard masks the crash** (~5 min to notice). `facts --check` refuses a modified
  `evidence/facts.jsonl` (correctly, exit 2) *before* it reaches the `null` row — so the shape lie is
  unmeasurable unless the modification is hidden. `git update-index --assume-unchanged` opened the door, and
  then the traceback appeared. This is LAW-QUEUE 41 with a receipt: **a correct refusal hid a crash**, and the
  same guard is why the head's own crash has never been seen by anyone.

## What I could not find

- **No test in this repo removes a binary from `PATH`.** `grep -rn 'PATH=/usr/bin\|setenv("PATH"'` over the
  relevant test files finds nothing, so LAW-QUEUE 47's contract ("an instrument that shells out must be tested
  with the tool removed") is unproven for `facts`, `life_sources` and `reap`. `ops.py` has the code
  (`ran.missing → NOT MEASURED`) and no test driving it.
- **No test drives `facts.check()`.** Ten tests, none on the `--check` path. The revert test is `none`.

## Where I waited

Nowhere long: longest command 0.5 s (`facts --check`, 42 rows), then 0.1 s (`reds` refusal). Everything else was
sub-second or a source read. Total wall time went to reading xdist's source and to the two self-inflicted races,
not to any run.

## The one deletion I believe in

**Delete the claim in LAW-QUEUE 62 that the capacity guard is landed, until `fcf6fdd28` is on the integration
branch.** The code is good — the clamp clamps at creation and the reaper keeps live claims — and that is exactly
why the sentence is dangerous: it tells the next lane the machine is protected. A guard that is not on the head
is a guard that is not running, and the law is the only place most lanes will look.

*(I cannot perform it: review-only, and `LAW-QUEUE.md` is untracked `harness-local/`, owned by whoever lands law.)*

## Three lines for the next lane

1. **Start with `git cat-file -e <base-sha>:<path>` for every path the brief names.** Three of six were absent
   here; the check is one call and it would have saved the whole first hour of framing.
2. **Run the function before you write the finding.** My nearest miss was calling a correct clamp broken from a
   partial read; the same method that caught it (`real function + fabricated config`) is why the refutations are
   worth reading.
3. **`git update-index --assume-unchanged <file>` is how you test a `--check` that refuses a dirty tree.**
   Without it the refusal masks the behaviour under test — and the masking is itself a finding.

## Estimates

- *evidenced*: 12 of the 13 reds rows carry a command that reproduces them; the shape/syntax/absent-tool rows
  were each re-run from a clean tree.
- *evidenced*: the clamp findings are from the real `_clamp_xdist`/`clamp_workers`/`load_profile` against the
  real `harness.toml` (laptop-shared, `max_njobs 2`), not from a reimplementation.
- *unevidenced*: that a null claim row **will** reach `reap.live_checkouts` in production — I read the missing
  guard but did not plant the ledger row; recorded as the one finding without a command.
- *unevidenced*: that `reds` is NOT MEASURED every night rather than most nights — it depends on whether a
  page's content actually changed that night. The structural claim (writers precede a dirty-refusing gate) is
  measured; the frequency is not.
