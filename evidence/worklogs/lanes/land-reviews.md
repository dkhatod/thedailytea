# lane/land-reviews — land the review pass, and rebuild the file a reload depends on

**Absolute path of this log:** `/Users/dkat/Documents/cs/tea-pgstack/evidence/worklogs/lanes/land-reviews.md`
(on `land/reviews`, and at `/tmp/wt-lrev/evidence/worklogs/lanes/land-reviews.md` in the worktree).

**Task.** `harness-local/agent-workflow/briefs/land-reviews.md` (18 lines) + the lane instruction: land every
evidence commit of the review pass onto `origin/land/batch3` @ `919d27cf8` with one `--no-ff` each, rebuild
`STATE-OF-PLAY.md` from measured sources, print the top five open reds and the three untested rules.
**Evidence-only:** this lane wrote no product code and ran no full suite. Every command was capped at 300 s
(`perl -e 'alarm 300; exec @ARGV' …`); `timeout(1)` does not exist on this machine.

**Worktree.** `cd /Users/dkat/Documents/cs/tea-pgstack && git coworktree add /tmp/wt-lrev -b land/reviews 919d27cf8`.

**Deliverables.** 5 `--no-ff` landings (`ca288ed3d`, `c688f7558`, `c96851662`, `b27980a72`, `e2cd20312`) ·
`evidence/reds.jsonl` 12 → 39 rows and `evidence/reviews.jsonl` 5 → 20 rows, 0 duplicate ids ·
`harness-local/agent-workflow/STATE-OF-PLAY.md` rebuilt (43 lines by hand → 191 built lines) — **written in place
in the shared checkout**, because `harness-local/` is gitignored and a worktree copy is invisible to every other
lane (`git add` refuses it: *The following paths are ignored … harness-local*) · this log.

## What I did, in order

1. `git for-each-ref` for every evidence branch; `git rev-list --count 919d27cf8..<ref>` per branch.
   **Nine named, seven with commits.** `lane/rev-data` and `lane/rev-law` both point at `771f3ffac` — 0 ahead,
   and `git log --all --grep rev-data --grep rev-law` finds no commit anywhere: the data and law reviews left
   **no evidence** in the object store. Recorded; not invented.
2. Landed in order `rev-gates` → `rev-code` → `rev-process` → `trial` → `tree-reds`, each `git merge --no-ff`.
   `rev-gates`, `trial` and `tree-reds` merged clean; `rev-code` and `rev-process` conflicted in the two shared
   ledgers only.
3. Resolver: `git checkout --ours <ledger>` then a union script (`/tmp/union_jsonl.py`) — keep the current
   header byte-for-byte, keep its row order, append rows it lacks, dedup by `id`, incoming row wins on a
   duplicate id. Nothing dropped: reds 12 → 23 → 36 → 39, reviews 5 → 11 → 18 → 20.
4. **`lane/selftest-truth2` refused.** `harness/core/selftest.py` conflicted (one hunk, lines 33–71, a
   docstring: HEAD's private-`VISIBILITY_HOME` paragraph against the branch's five new sections on what the
   scan calls a command). Product code, so `git merge --abort`; the conflicted file is kept at
   `/tmp/selftest-truth2-conflict.py` and the union is described for a code lane.
5. `STATE.md` resolved to **ours** (`lane/rev-code` replaced `land/batch2`'s landing record with its own
   scratch claim; its substance is already carried by two `code2-*` reds rows). Recorded in the merge message.
6. Rebuilt `STATE-OF-PLAY.md` from measured sources; ran the cheap gates on the merged head.

## The measurements, with their commands

| fact | command | result |
|---|---|---|
census | `make explain` | **exit 0** — `33 gates catalogued; 73 make targets · 24 with an entry · 1 alias · 48 declared non-gate · **0 unclassified**` |
reviews | `make reviews` | **exit 0** — 20 rows · 16 counted (4 quarantined) · 27 findings · 0 due · 0 expired · 0 problems |
instruments | `make selftest` | **exit 0** — 4 instruments · 4 answer · 4 refuse · 2 invoked · 1.2 s; `claims` now invoked via the Makefile (this is `tree-reds`' fix, seen working) |
the landing's own tests | `uv run pytest scripts/tests/test_size_near_budget.py scripts/tests/test_upkeep.py` | **19 passed in 2.58s** |
sizes | `make check-sizes` | **exit 1** — 1 over budget (`backend/app/curated/flow/pieces.py` 701/694, `git show 919d27cf8:… \| wc -l` = 701 → pre-existing) + 31 over ceiling (recorded debt, 1866 files) |
reds ledger | 18 `accepted` rows against `scripts/reds.py:_refusal`'s own rule | 0 refusals, 0 expired |
queue chain | `git merge-base --is-ancestor` per pair | `queue → … → queue5 ⊂ queue6` and `… ⊂ queue7`, but **`queue6 ∉ queue7`**; both ⊂ `batch3` |
ahead-counts | `git rev-list --count 919d27cf8..<ref>` | 92 `lane/*` at 1–39 · 190 contained (0) · 98 foreign (40–823) of 380 |
crash record | `~/.pi/agent/crashes.json` | 5 entries: 2 `terminal_lost` (`write EIO` 12-10, `getWindowSize ENOTTY` 12-14) · 3 `uncaught_exception` (2 stale `ctx`, 1 abort) |

**Not measured, named not hidden:** `make reds`' suite half (measured at 314 s before — 97 % of the battery and
over this lane's cap; the ledger half is validated above), `make verify-fast`/`verify-full` (a full suite is
never a lane's proof, LAW 59), and `make quick` (absent: `git show HEAD:Makefile | grep -c '^quick:'` → 0).

## The two lists

**Top five open reds** (no `severity` field exists, so the ranking is stated: how silently the red answers —
false verdict, then crash-as-verdict, then a check that writes, then cost, then coverage; tie-break: code on
this tree outranks code on a branch, LAW 63):

1. `ops-plan-runs-writers-before-the-dirty-refusing-gate` — `scripts/ops.py` owner
2. `facts-check-tool-absence-reads-as-a-stale-fact` — `scripts/facts.py` owner
3. `facts-check-crashes-on-shape-and-syntax` — `scripts/facts.py` owner
4. `life-reclaims-a-null-claim-into-a-crash` — `scripts/life_sources.py` owner
5. `ops-check-writes-the-page-and-runs-every-writer` — `scripts/ops.py` owner

(`clamp-fails-open-on-a-malformed-rung`, `clamp-absent-module-is-a-quiet-no-clamp`: **S1 if landed**, but
`harness/core/capacity_profile.py` is UNMERGED at `fcf6fdd28`, so they lose the tie-break, not the severity.)

**Three rules with no test** — measured as "is the thing the rule names on this tree?", because no test anywhere
names a rule number (§38–65): **§42** `make quick` / `scripts/quick.py` ABSENT · **§49**
`harness/core/search.py` ABSENT · **§62** `harness/core/capacity_profile.py` and `scripts/reap.py` ABSENT.
Bound: `rev-process` censused §38–62 at 4 backed / 5 partial / **16 prose**.

**A correction found in passing:** §54's "backed" claim points at `merge-tree` work in `scripts/ops.py` — which
is **not** at this head (`rg -c merge-tree scripts/ops.py` → 0; it is on `lane/ops`, 10 ahead). LAW 63's
failure mode, second sighting.

## The six properties

- **performance** — the pass costs **≈4.3 s** of gate time, measured wall (`/usr/bin/time -p`): `make explain`
  0.06 s, `make reviews` 0.06 s, `make selftest` 1.5 s, the two test files 2.6 s — plus 5 merges. The measured
  headline: `make reds` is **314 s = 97 %** of the eleven-gate battery (LAW 52) and was therefore *not* run here;
  `make explain` is the cheap honest census. `make selftest` refuses a **dirty** tree (`exit 2`), so it is
  measured after the commit, never before.
- **efficiency** — peak RSS not measured (no memory term to price in a merge lane). The efficiency that matters
  is **rows per landing**: 5 landings carried 15 review rows, 27 reds rows, 3 review pages and one control arm,
  and cost 0 hand-resolutions of product code.
- **extensibility** — the resolver is one script with one contract (`id` is the key, incoming wins, order is the
  current file's), and it is the second caller of that shape: `reviews.py`, `reds.py` and `facts.py` all read
  the same ledger form. **The second caller I can name today:** the next review-pass landing (any branch that
  appends to `evidence/{reviews,reds}.jsonl`), including the two blank lanes here.
- **flexibility** — what is data: the rows, the heads table, the 92-branch grid, every count. What is procedure:
  the union rule and the severity tie-break. The file states its own rebuild commands on the line under each
  number, so a stale number is a *run* away, not a rewrite.
- **maintainability** — `STATE-OF-PLAY.md` went 43 hand-written lines → ~150 built lines, and the thing it
  replaced was already wrong (it named `land/final` as the converged head; `final` is 68 commits behind
  `batch3` and 0 ahead). Sizes: this lane added no code, so no budget moved (`make check-sizes` = 1 over budget,
  the same `pieces.py` the base carries).
- **future-proofing** — what would force a rewrite: `evidence/reds.jsonl` gaining a `severity` field (the
  ranking above becomes measured instead of stated), and the two blank lanes (`rev-data`, `rev-law`) producing
  the evidence they were briefed for — data and law are the two subjects this pass leaves **unreviewed**.

## Traps

1. **A branch that carries a name is not a branch that carries work.** `lane/rev-data` and `lane/rev-law` are
   two golden pointers at the base sha. `git rev-list --count base..ref` is the only tell.
2. **`git checkout --ours` on a non-conflicted path is a silent no-op** — it took `git checkout <base> -- STATE.md`
   plus `git hash-object` to prove `STATE.md` was `919d27cf8`'s copy and not the lane's scratch.
3. **`grep -c .` counts comment lines.** The ledgers carry a prose header (`12` reds rows, not `15`); count
   `grep -v '^#' | grep -c .` or parse the JSON.
4. **`make check-sizes` exits 1 on this base for a file this lane never touched** — `pieces.py` 701/694; the
   pre-existing red is reproduced at `919d27cf8` before the first landing.

## Leftover

`selftest-truth2`'s docstring union (one hunk) and the two blank lanes are the handoff;
`STATE-OF-PLAY.md`'s "The next five, in order" is the ordered list, and `/tmp/selftest-truth2-conflict.py` holds
the conflicted file.
