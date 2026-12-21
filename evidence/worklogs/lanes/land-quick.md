# land-quick — work log

**Wall clock:** 2026-12-14T23:25:36-05:00 → 2026-12-15T00:00 (about 35 min of it spent building)
**Worktree:** `/tmp/wt-lq` (`git coworktree add`, branch `land/final4` off `4db88d4aa`)
**Merge sha:** `9304307f9` · **fix commits:** `e7363df95`, `34b370991`
**Base for every scoped gate:** `1084f1eaa` (never `origin/main` — §54/§55)

## LOG

```jsonl
{"t": "2026-12-14T23:25:36-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-14T23:27:00-05:00", "stamp": "observed", "why": "pre-flight merge-tree rc 1, numstat 9 files +1190 -1, merge 9304307f9"}
{"t": "2026-12-14T23:29:24-05:00", "stamp": "observed", "why": "make quick died in 0.14 s: ModuleNotFoundError harness; fix e7363df95"}
{"t": "2026-12-14T23:52:00-05:00", "stamp": "observed", "why": "three unnamed reds fixed, 34b370991, 24 tests"}
{"t": "2026-12-14T23:58:00-05:00", "stamp": "observed", "why": "both planted reds caught by name with sha256 before/after"}
```

## 1. Where I started, and why there

`origin/land/final3 @ 4db88d4aa`, worktree `/tmp/wt-lq`, and `make lane-start LANE=land-quick`
as the first command (the instrument landed in final3): rc 0, 878 B, work log + sidecar created
with `"stamp": "observed"`. It is the only lane-start I ran; a second run is a no-op by design.

## 2. The recon that paid, and the recon that did not

**Paid:** reading `scripts/quick.py`'s own docstring before running it. It states the four stages,
their promises and — in one paragraph — that it cannot see anything under `scripts/` or `harness/`
because `coverage_collect._SOURCE_PREFIXES` excludes them. That single paragraph explains 188 of
the 189 `affected: unknown` lines on this tree and saved an hour of looking for a lake bug.

**Paid:** `git merge-base origin/land/final3 lane/quick-gate` → `330aa53fd`, one commit *before*
final3. The branch was written against a base where `harness/core/proc.py` still defined `Ran`
inline. That is why the merge was textually clean and functionally dead.

**Did not pay:** `git merge-tree --write-tree | head -1` for the §54 pre-flight. The pipeline put
`head` in `$?`, so I read `rc=0` for a merge that returns 1 with one conflict (§66/§70 class, my
own). Re-ran without the pipe: `rc=1`, one `STATE.md` conflict — which is what the real merge did.

## 3. Decisions, and what decided them

- **`STATE.md` conflict: additive, not either-side.** Both bodies are live record — `land/final3`'s
  untracked `## LOG` red (§71 placement) and quick-gate's open questions. The merged page has a
  new header for `land/final4`, then the quick-gate body, then `## Carried unchanged from
  land-instrument`. Nothing deleted.
- **Fixed three defects the merge exposed, each red-first.** Not scope creep: after the merge the
  capability printed three reds that named nothing, which is the one property `make quick` exists
  to have. Each has a test that failed on the same input before the fix (`git checkout --
  scripts/quick_affected.py`, re-run, restore).
- **Did not run `verify-fast`/`verify-full`** (§59, and the standard's "never in a lane"). The
  brief did not ask for one; `verify-static` on the six files the branch owns was rc 0.

## 4. Dead ends, with their price

- **`make quick`'s 9.6 s never reproduced here, and the number it prints is not the branch's.**
  6.5 s with a seeded lake edge, 7.8–8.1 s when stage 4 errors fast, **20.7–21.7 s** when the lake
  really selects 345 nodes and the run is killed at 40. The stage table is honest about the kill
  now; before the fix it printed `RED: affected - ` and nothing after the dash (~12 min to
  reproduce, diagnose, test, fix).
- **The "coverage edge → its owning test runs" proof is not available from this machine's lake.**
  It has 4 `test_coverage` rows: three synthetic `scripts/m0-3.py` rows from a fixture and one
  vitest row. Real pytest coverage on this host is empty, so every `make quick` falls back to the
  manifest. I seeded a throwaway lake at `/tmp/lq-lake` (`VISIBILITY_HOME`, one run + one row for
  `backend/app/curated/contracts/breaks.py`) and got the real thing: `affected 0.4 s … green`,
  `1 node(s) from the lake, measured this content`, `ran 1 selected test(s) — 1 passed`. Deleted
  the lake after. ~6 min, and it is the only way this proof exists on this tree.
- **`check_sizes --changed 1084f1eaa` with no claim is a measurement of *nothing*:** it printed
  `cannot split: no claim was made in this checkout`. §55's rule is the claim, so `make lanes
  LANE=land-quick CLAIM="scripts/quick.py scripts/quick_affected.py scripts/tests/test_quick.py
  Makefile docs/harness/HOWTO-tooling.md"` came first (it refuses >5 code paths). With the claim:
  **0 changed, 0 over budget, 0 over ceiling**; 184 branch-wide; 12 named debt not mine.

## 5. What I could not find

- **A covered path under `backend/app/` in the real lake.** Four rows, sir, and none of them is a
  pytest run of this repo's python. Stage 4 is therefore unexercised by the tree it measures.
- **The `## LOG` red's tracked home** (`worklog_log.py`/`worklog_lint.py` exist only in an
  untracked `tools/`). Carried into the merged `STATE.md` rather than silently dropped.

## 6. Where I waited

`make quick` three times at 20.7–21.7 s (the 345-node selection), once at 6.5 s, and
`make verify-static` on 3–6 files four times while ruff and the line budget converged. Total
waited: about 3 min 40 s, all of it under a `perl -e 'alarm shift; exec @ARGV' N` cap with the
child's rc echoed.

## 7. What I would delete, and what I would keep

**Delete:** `harness/core/ran.py`'s duplicated eight-line `TIMEOUT`/`MISSING` block — it is at
`4db88d4aa` twice (`grep -c 'MISSING = 127'` → 2). Pre-existing on the base, not mine, and it has
no test: it is debt with a name, and it should not survive the next lane that touches that file.
**Keep:** `static_cause`. Three lines of regex bought "a lane never re-runs the node to learn
which scan failed", which is the whole premise of a 10-second gate.

## 8. What I would tell the next lane, in three lines

1. **`merge-tree` through a pipe reports the pipe's rc.** Capture the file, echo the child's rc.
2. **A clean merge of a scoped tool is not a working tool.** Run the tool at the merged head
   before believing any test count from the branch.
3. **`make quick` does not attribute.** Every red it names may be on the base: 12 over-ceiling
   files and two raw runners are, and the brief's "three of five known base defects" is four of
   five on this head.

## Estimates (tagged)

- Merge + pre-flight: 3 min **evidenced** (timestamps in `## LOG`).
- The three fixes with red-first proofs: 23 min **evidenced** (failing runs kept in `/tmp/lq-red*.log`).
- Proofs (planted reds, edge, explain, ruff, sizes, static_delta, law flip): 10 min **evidenced**.
- A lane that skips the red-first step would take ~8 min and ship three unnamed reds — **unevidenced**
  (no counterfactual run).

## 10. Tools I did not use, and why

Recorded in the page's bullet shape: the parser reads a row that begins with a backticked verb.

- `make find TERM=…` — `not_needed`: the target named itself (`Makefile:783` → `quick:`), so there was nothing to discover
- `make explain` — `not_used`: it ran once for the routed row, and the numbers I needed came from its bare form's tail line (`35 gates catalogued … 0 unclassified`), not from a per-gate answer
- `make cost CMD=…` — `not_needed`: every child ran under `perl -e 'alarm shift; exec @ARGV' N`, so the cap answered the cost question by construction
- `make verdict` — `not_needed`: the green-base ruling retired "is this red mine"; attribution here came from re-running the same input at `4db88d4aa`
- `make lanes CLAIM=…` — `used`: the claim `check_sizes --changed` needs (it refuses more than 5 code paths)
- `make lanes` — `not_used`: the claim was taken through the ledger, and the sheet it prints answered no question this lane had
