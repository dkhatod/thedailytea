# land-devx — work log

> **TL;DR** (this page is 8.7 KB, so it opens with one). `lane/devx-home` merged `--no-ff` on
> `land/final5` after a §54 pre-flight; one conflict, `STATE.md`, resolved additively. The merge
> introduced exactly **one** new red (`UNREGISTERED: harness/devx/worklog_lint.py`) and made one
> generated page stale; both are fixed here, and `make quick` went **23.4 s / 5 reds → 22.3 s /
> 4 reds**. The `LAW-QUEUE.md` question is the report's: 45 rules and 5 status headers live in a
> gitignored file that **no clone carries**, and `make law-check` is 9 reds without them, exit 0 with.

**Wall clock:** 2026-12-14T23:57:18-05:00 → 2026-12-15T00:31   **Commands:** 48   **Guarded seconds:** 0 over 60 s; longest `make quick` 22.3 s, every shell call under `perl -e 'alarm shift; exec @ARGV or die …'`
**Tip at start:** `e9517d8a1`   **Tip at end:** see `git log --oneline -1`   **Files touched:** 14

## LOG

```jsonl
{"t": "2026-12-14T23:57:18-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~23:44", "stamp": "derived", "cmd": "git merge --no-ff lane/devx-home", "exit": 1, "why": "one conflict, STATE.md; 11 of 12 files merged themselves"}
{"t": "~23:47", "stamp": "derived", "cmd": "make law-check (the clone's LAW-QUEUE.md)", "exit": 2, "why": "9 reds: §71-§74 have no status header in the copy a clone carries — the decision this report exists for, measured before it was argued"}
{"t": "~23:49", "stamp": "derived", "cmd": "make law-check (devx-home's LAW-QUEUE.md copied in)", "exit": 0, "why": "45 rule(s) · 0 red(s); git status saw 0 of it"}
{"t": "~23:51", "stamp": "derived", "cmd": "make selftest (detached worktree at e9517d8a1)", "exit": 2, "why": "1 red, scripts/quick.py — the base's, proved instead of assumed"}
{"t": "~23:53", "stamp": "derived", "cmd": "make selftest", "exit": 1, "why": "2 reds: quick.py plus harness/devx/worklog_lint.py — moving the file is what let the scan see it (§71, one step late)"}
{"t": "~23:56", "stamp": "derived", "cmd": "perl -e 'alarm shift; exec @ARGV' 60 ruff check .", "exit": 0, "why": "0-byte log and rc 0 while ruff is ABSENT — §70 reproduced in my own receipt; `or die` gives rc 2 and 67 B"}
{"t": "~00:02", "stamp": "derived", "cmd": "make quick", "exit": 1, "why": "23.4 s of 60 s, 5 reds; the ledger red was mine (§69), the other four are the base's"}
{"t": "~00:03", "stamp": "derived", "cmd": "make concepts ARGS=--write", "exit": 0, "why": "2525 -> 2526, 2 lines; --check compares HEAD's blob, so it needs the commit, not a second write"}
{"t": "~00:04", "stamp": "derived", "cmd": "make quick", "exit": 1, "why": "22.3 s of 60 s, 4 reds — the ledger gone, every remaining red reproduced at e9517d8a1"}
{"t": "~00:05", "stamp": "derived", "cmd": "make check-sizes-changed BASE=1084f1eaa", "exit": 2, "why": "no claim in this checkout: 187 changed, 1 over budget, 12 over ceiling, and the tool says it cannot split them (§55)"}
```

## 1. Where I started, and why there

At the merge, not at the code: `lane/devx-home` already carried the instrument, so this lane's work is
the *pre-flight*, the *conflict*, the six proofs — and whatever the merge breaks. The §54 pre-flight
ran first (`merge-tree` tree `db49afd32`; `numstat` 12 files, 11 with code or target content), which is
how a lane that mostly *moves* files was distinguishable from a content-empty branch.

## 2. The recon that paid, and the recon that did not

**Paid:** `sha256`-ing `LAW-QUEUE.md` in the clone, this worktree and `/tmp/wt-dhome` *before*
`law-check`. Two different files, 6 status headers apart, same branch. Four commands later "the law page
might be a problem" was the number the decision needs (30 vs 36 headers, 35 359 vs 33 934 B).

**Paid:** reading `concepts.py:498-511` when `--write` did not turn `--check` green. The honest reading
(it compares **HEAD's** blob on purpose, so a neighbour's uncommitted render cannot red a clean
revision) took one look; "a bug, work around it" would have cost the hour.

**Did not pay:** `ruff check .` — 0 findings and a **green with a zero-byte log**, because the binary is
not on this PATH. `command -v ruff` first is §70 verbatim, and I ran it second.

## 3. Decisions, and what decided them

1. **STATE.md resolved additively and rewritten for `land/final5`.** A page whose header says
   `land/final4` is about the wrong tree (§69), and the branch's live question is the one this report
   answers — so `--ours`, a new header, then the branch's nine lines kept verbatim. 0 conflict markers.
2. **The two `UNREGISTERED` rows are `[[registered]]`, not `[[instrument]]`.** `run_row` builds the
   child with `shlex.split`, so `args` cannot interpolate the per-row `$VISIBILITY_HOME` that `setup`
   writes, and probing the live tree cannot answer while `land-final.md` is red. The row names the
   probes a judged row needs; the file's own precedent (`scorecard`, `session-report`) says the same.
3. **The ledger is re-derived and committed, not taken from the branch.** The merge's two new modules
   made the committed one stale (2525 → 2526). Two lines.
4. **`land-final.md` is left red.** I wrote and reverted a `## LOG` block for it: the rung wants an
   opening `"stamp": "observed", "why": "lane start"` row and no honest row exists for a lane that
   never ran `lane-start`. `sha256` before and after the revert: `e2f4ffb1…a7b4c`.

## 4. Dead ends, with their price

- **`-X ours` on STATE.md.** It would have silently dropped the branch's open question — the merger's
  whole subject. By hand: 2 min.
- **Fixing `land-final.md`.** 4 min, and it made the red *worse*: `no ## LOG` became `has 1 row(s) and
  no lane start row`. **The instrument's lesson**: a rule demanding a clock reading cannot be
  retro-fitted by a lane that has none, so pre-rule logs are red forever — `worklog_log.py`'s property,
  not this merge's.
- **`make sizes ARGS=…`** — no such target; `check-sizes-changed` / `check-sizes-delta` are the two. 30 s.
- **`make lanes CLAIM='a,b,c'`** — `scripts/lanes.py:121` splits on **whitespace**, so the comma form
  claims one path literally named `a,b,c` and only warns at rc 0. 1 min; the space form works.
- **Claim-then-measure is unachievable in a landing lane.** `check_sizes --changed` records the claim's
  sha at claim time and this lane's work was already committed, so "yours" measured **0 files**.
  Releasing the claim gives the unattributed number, and the tool now says so out loud.

## 5. What I could not find

- **A copy of `LAW-QUEUE.md` any `git clone` reaches.** `.gitignore:12`; `git check-ignore -v` names it
  and `git status --porcelain --ignored=no` reports **0**, so no commit can carry the 45 rules *or* the
  deletion of the old copy. Two options costed in the report.
- **Whether `land-final.md` should be pinned into `worklog_baseline.txt`.** Pinning moves a live red to
  report-only history; "never move a baseline to hide a failure" is why I did not. Owner decision.
- **Why `make quick`'s shape stage said `unregistered` at the base and `ledger` at the merge** at the
  same 5-red count. Both are the base's; the swap is candidate ordering under a fixed red budget.

## 6. Where I waited

Nowhere: 0 commands over 60 s, longest 22.3 s. Every capped call echoed the child's own rc and its
log's `wc -c`; the `or die` clause is §4's finding and is in every receipt here.

## 7. What I would delete, and what I would keep

**Delete:** `harness-local/agent-workflow/tools/worklog_lint.py` in the clone — a second home for a
tracked file since `9ddb7bfe3`. I cannot: it is gitignored. §74 already says a move is not done until
the old copy is gone. **Keep:** the two `[[registered]]` rows — a judged row I cannot make reach its
fixture would be a worse lie than a named gap.

## 8. What I would tell the next lane, in three lines

1. `make selftest` was **2 red after this merge and 1 before it** — moving a file into the tracked tree
   makes it visible to the entry-point scan, so budget one row per moved file.
2. `make log-lint` is still red on **one** log (`land-final.md`), and it is **not** fixable by adding a
   block: the rung wants a `lane start` row only `make lane-start` writes, and the writer is idempotent
   on an existing block (`scripts/evidence.py::lane_start`'s substring test).
3. `make concepts ARGS=--write` cannot turn `--check` green alone — `check()` compares **HEAD's** blob.
   Commit the render; that is the design.

## 10. Tools I did not use, and why

- `make find` — `not_needed`: §71 and §74 named the files and the rule; the recon was three `sha256`s.
- `make explain` — `not_used` to learn a target; its one run is the *proof* that the new target is
  classified: `78 make targets · 26 with an entry · 51 declared non-gate · 0 unclassified`, exit 0.
- `make cost` — `not_needed`: the heaviest command was 22.3 s and every shell call carried `alarm shift`.
- `make verdict` — `not_used`: every red I had to attribute was attributed by **content at the base sha**
  (`selftest` in one detached worktree, `quick` in another) — stronger than a run record.
- `make lanes` — `not_used` to decide anything; used twice as a *receipt*, the claim (`CLAIM="…"` with
  **spaces**) and its release. The comma form is the defect in §4.
