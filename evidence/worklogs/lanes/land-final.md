# land-final — the ledger pass lands, but its *fix* does not travel

Lane `land-final`, worktree `/tmp/wt-final`, head `origin/land/final2`.
Base `origin/land/ready @ 71781af91`. Landed `lane/reds-close` (`ee19cd14c`). Started 20 Dec, ~80 min
wall (50 budgeted — the overrun is the second finding, priced below).

## The recon that paid, and the two minutes that saved an hour

**§54 pre-flight first, before the merge.** Two `merge-tree` calls and two `numstat`s: `lane/reds-close`'s
**merge changes 4 files**, not the **86** that `git diff 71781af91...lane/reds-close` reports — 82 are
supersession (the same content already on the head under other shas). `lane/law-gate`'s merge changes
**0 files**: `scripts/law_check.py`, its 416-line test and the `make law-check` target are already on
`land/ready`. So law-gate is not merged, and that is not a decision I made — it is what the merge said.

**The branch named in the brief was 107 commits behind its own base.** `git rev-list --left-right
--count origin/land/ready...land/final2` printed `107  0`: I read it the wrong way round first
(`107 ahead`), which would have merged onto a March-era head and produced 90 phantom conflicts.
`git rev-list --count land/final2 ^origin/land/ready` → `0` is the number that settles it. The stale
branch is preserved as `land/final2-stale-330aa53fd`.

## The finding: a generated page merged into a newer base is stale by construction

`reds-close`'s pass is correct on its own branch and **wrong on this one**. Two of its rows are
`fixed` with no expiry — `report-page-stale` and `concepts-ledger-stale-at-the-integration-head` — and
their tests are red at the merged head, which `reds.py:125` names **`STILL RED`** ("marked fixed, but
… is red"). The brief's headline (`STILL RED 1 → 0`) is therefore `1 → 0 → 2` if the merge is taken
literally: reds-close fixes the staleness by *regenerating* `harness/report/report.{md,html}` and
`docs/concepts.md`, and a generated page's truth is the tree it was rendered on. Measured:

| | committed page says | this tree measures |
|---|---|---|
| static delta | `5 introduced (ruff 1 …)` | `12 introduced (ruff 0 · pyrefly 11 · sizes 1)` |
| make targets | `73` | `75` |
| concept index | `1159 shared from 2522` | `1160 shared from 2525` |

The fix is the one the test prints: re-derive at the head. `make report` → exit 0, every fact
"measured at 45d9f8570"; `concepts.py --write` → `1160 shared concepts from 2525`, and `make lanes`
had independently printed `2525 concept(s) indexed` before I ran it — two instruments, one number.
Then the three tests go `3 failed / 77 passed` → `1 failed / 79 passed`, and the one left is the
accepted row below. **Which test would fail if this were reverted:** all three, on the same node ids.

## Dead ends, with their price

- **`ruff check .` under the §66 cap: rc 0, 0-byte log, and `ruff` is not on this machine's PATH.**
  `perl -e 'alarm shift; exec @ARGV' 20 ruff check .` → **rc 0, no output, nothing ran**. §66 says a
  capped command's receipt must be non-empty; this is the *same defect one layer out*: the cap hides a
  missing executable and reports success. Cost: one re-run. Fix: `uv run ruff` and echo the rc inside
  the cap. `static_delta` was the instrument that caught it (it reports `ruff check exit 0` from a
  process that really ran).
- **`selftest` dies with `FileNotFoundError: 'rg'` under a sandbox PATH** — not a tree defect; the host
  has `rg` at `~/.pi/agent/bin/rg`. §28/§49's class, and `make law-check` already prints the
  unmerged fallback (`harness/core/search.py … lane/rg-fallback (UNMERGED)`). Cost: two runs, 3 s each.
- **`make reds`, full: SIGALRM at 295 s (rc 142, log **226 B**)** — the brief's own 280–314 s estimate,
  confirmed. `NOT MEASURED` for the full pair of suites, as the brief allows.

## What I could not find

A cap-compliant way to run **both** suites (280–314 s vs §59's 300 s ceiling). The narrow honest cut —
`make reds ARGS='--suites scripts/tests'`, 250 s cap, 6511 B — says **`STILL RED` 0 · `UNTRACKED` 0**,
13 `open` rows that are all `static::review code-2` and all owner-assigned to other lanes, and
`git diff 71781af91 HEAD -- evidence/reviews.jsonl` **empty**, so none of the 13 is mine or new.
Handing that second suite to a supervisor with its own cap is what §59 asks for, and it is the one
proof this lane does not have.

## Where I waited, and the one deletion I believe in

Waited: 295 s on the reds cap, 0 s anywhere else (every other command ≤ 8 s). **Deletion I believe
in:** `harness/report/report.{md,html}` and `docs/concepts.md` should not be merge-*content* at all —
they are generated, and the only correct value at a head is the one rendered there. A landing lane
should take the generator's output, never the branch's copy; the two `fixed`-but-red rows are the
price of doing it the other way. Not filed as an ADR: one sighting, and the brief is "one head".

## Three lines for the next lane

- Read `git rev-list --count <branch> ^<base>` before you believe "ahead": `--left-right` reads left=A-only.
- Two throwaway `merge-tree` calls turn "86 files" into "4 files"; §54 is the cheapest rule in the queue.
- Run a generated page's own `--check` **after** your last commit that adds a file — the file count
  moves the page, and the second commit re-dirties what the first fixed.

**Estimates:** the pre-flight saving (~50 min of conflict resolution) is `evidenced` — 86 → 4 files.
"law-gate would have been a no-op commit" is `evidenced` — `FILES_CHANGED=0`. The report
re-derivation cost (~40 s including the two runs) is `evidenced`. That a landing lane should never
merge a generated page is `unevidenced` beyond this one sighting.

## LOG

No block was written while the lane ran; the log above is prose. The opening row is
stamped derived from the first commit, which is a real anchor and not a remembered clock.

```jsonl
{"t": "2026-12-14T22:48:48-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git rev-list --count land/final2 ^origin/land/ready", "exit": 0, "why": "recon: the branch is 0 ahead of its base, so merging it cannot conflict"}
```
