# harness-audit — the work log (path, not result)

**Lane:** `lane/harness-audit` · worktree `/tmp/wt-audit` · base `1084f1eaa` · tip at report time: the
three commits named in the handoff.

## Where I started

Census at base: **59 make targets · 23 gates with an entry · 1 alias · 35 declared non-gate · 0
unclassified.** `make explain`'s last line is the drift counter; `scripts/explain_targets.py` owns the
table and `scripts/makefile_census.py` the parser. The bar is in `MANAGER.md` §"The bar every harness
part must clear". Three brief premises were wrong on this tree and correcting them was most of the
first hour:

1. `make evidence REL=…` **does not exist here** (`git grep -n "^evidence:" Makefile` → nothing). The
   work log is a file at `evidence/worklogs/lanes/<lane>.md`; I wrote it directly.
2. `reds` and `scorecard` — two of the brief's three "confirmed FIX" rows — **are not targets in this
   tree**: neither is in the Makefile at `27c2b20dc`. They live on `lane/green-base` (wt-green3,
   `75b570e3d`) and `lane/scorecard` (wt-review, `cbf33e60f`). Their fix belongs to those lanes; what
   this lane could do instead was mechanise the defect family (see below).
3. The brief's "use `--supersedes` bookkeeping in the census diff" names a flag that does not exist
   in `scripts/makefile_census.py`. The bookkeeping done instead: the commit message names what each
   new target supersedes, and the census line in `make explain` is the number that must go down.

## The recon that paid, and the one that did not

**Paid (30 s each):** `make explain | grep "census of this catalogue"` — the only honest count of the
surface; and the shared clone's `.cache/tdt-visibility/runs/receipts.jsonl` (85 rows) as the *usage*
ledger: "which targets has anything actually run". That column is why `who` went: zero receipts, ever.

**Did not pay (~12 min):** a tree-wide `grep -rn` over `.` for target names — it walked `node_modules`
and timed out at the 600 s tool cap; `git grep` answers the same question in 0.1 s and respects
`.gitignore`. I lost that time and one earlier `sed` read because the output cut at ~5 KB: read with a
line range or `ctx_execute`, never assume the cut is EOF.

## Each dead end with its price

- **The invoker re-derivation cost 35 minutes and ended narrower than planned.** A test that parses
  recipes for `$(MAKE) x` found false invokers (`scripts/concepts.py` is a *path*, not a call), and a
  test that demanded literal `make verify-fast` in CI would have called the tree's strongest gate
  uninvoked, because `verify.yml:145` spells its halves out ("the list must stay identical to
  verify-fast"). The shipped test is one-directional and true: no `manual` row may be contradicted by
  a literal `make x` in a workflow, and every `ci:<workflow>` names a real file. `readers` stays
  declared — a mechanical count would count prose.
- **`make instruments` cost 20 minutes of wiring, not of scripting.** The module was 40 minutes; the
  rest was the census: a new target must be a gate (its exit code is the answer), a gate needs an
  entry in `scripts/explain_gates.py`, which is at its recorded budget (948/948, 282 lines over the
  700 ceiling), and a CI step needs a `STEP_RULES` entry in `scripts/explain_shapes.py`, which is also
  at its ceiling (186/186). The legal way out was structural: `Gate`/`Retire` moved to
  `scripts/explain_gate_shape.py`, the audit's entry to `scripts/explain_gate_audit.py`
  (`explain_gates.py` 948 → 913, its first decrease), and the nightly step shares `flake-test`'s step
  so no step-rule line was added. A layer of hand-wringing went into not raising a ceiling, which is
  the point of the ceiling.

## What I could not find

- **Any reader for `capacity-report`.** Its docstring promises `--json` "for the queue"; nothing
  imports or shells to it (`git grep capacity_report` finds one re-export and its own tests). It
  therefore sits on the deletion queue the moment the queue exists, which is the honest outcome for a
  brand-new target: it computes a percentile floor bash cannot and refuses now, so it survives on
  substance while its missing consumer is printed.
- **Evidence for the brief's DELETE list.** `sabotage` is run by `.github/workflows/nightly.yml:701`
  and `concepts` is read by the staleness test in `scripts/tests/test_concepts.py`. Both KEEP. The
  brief said "unless the evidence disagrees"; it did, for two of four.

## Where I waited

Twice on `scripts/tests` (266 s and 143 s) — necessary both times, because the deletions orphan doc
pages and only that suite runs `check_doc_freshness` and the concepts staleness guard. Both caught
real orphans (`docs/README.md` governed `scripts/who.py`; `docs/concepts.md` listed it).

## The one deletion I believe in

`who`. 520 lines of module, 519 of test, a "start by task" row in `docs/README.md`, and — measured —
nothing invokes it, nothing consumes it, no receipt ever recorded a run. The replacement is one line
(`git grep -n '<fact>'` plus `make find TERM=`), and the doc row now says so. `mem-map` is the easy
one: the module stays because `scripts/cost.py` imports it; only the wrapper went.

## Three lines for the next lane

1. **A file at its ceiling cannot admit a gate.** Before adding a target, check
   `uv run python scripts/check_sizes.py --changed <base>`; four files sit exactly on their budget and
   the answer is a split, never a raise.
2. **`make instruments` is a tuple in `scripts/instruments.py`.** Declaring the next instrument is one
   `Probe`, and the probe's phrase is its contract — a tool that refuses for the wrong reason must not
   pass.
3. **Deleting a target orphans docs in three places** a grep will not show you: `governs:` front
   matter (`check_doc_freshness`), the concepts ledger (`make concepts ARGS=--write`, then commit, then
   re-check), and fenced examples (`check_examples --no-run`).

## Estimates, tagged

- The audit table (58 rows) from `PROVENANCE` + receipts: **20 min** (evidenced — that is what the run
  took).
- The two mechanisms: **90 min** (evidenced; 40 scripting, 50 census wiring).
- The three deletions would have cost **10 min each** after `mem-map`'s first (unevidenced — I had the
  budget for two).
- `reds`/`scorecard` FIX at their carrier branches: **15 min each** (unevidenced; not attempted —
  another lane's worktree).
