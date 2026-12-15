# STATE — lane/lake-feed (off `lane/quick-honest` @ `21d9bc448`)

**Base:** claim sha `21d9bc448`, worktree `/tmp/wt-lakefeed`, branch `lane/lake-feed`.
**Goal:** `coverage_collect._SOURCE_PREFIXES` is a *product* horizon (`backend/app/` +
`frontend/src/`), so no change under `scripts/` or `harness/` can ever have a lake edge and
`make quick` answers `covered 0/n` + exit 2 on the repo's own tooling.

**Approach (one paragraph).** Widen the filter to every repository source root *and* make the
second half of its comment mechanical: the evidence run (`git ls-files scripts harness`) says
prefix-widening alone would admit **144 test files** (`harness/tests/**`, `scripts/tests/**`,
`harness/devx/tests/**`), because `harness/` contains its own test tree — the brief's literal
tuple would trade one wrong filter for another. So the roots go in a data module
(`source_roots.SOURCE_ROOTS`) and the noise in a named predicate (`is_test_path`), with a test on
each half, and the collector imports it (307 → 271 lines, under its 290 budget). **Second user:**
the nightly `coverage` job (`.github/workflows/nightly.yml`, `pytest backend/tests`), whose ingest
now carries harness rows. **Refuting command:** `make quick` on a seeded
`harness/bin/tdt_test_visibility/coverage_collect.py` change — before: `affected: from the manifest
(1 of 734), not from the lake (0 covered)`, `partial 0/1 (time)`, exit 2.

**Measured answer: YES, the fast gate now sees a harness change.** Same seeded change, one fed run
(`observe run lake-feed-probe -- pytest harness/tests/test_visibility_coverage.py
harness/tests/test_visibility_source_roots.py`, green, 2.8 s, run `20261215T061654-afc027a359`;
**117 rows / 10 harness source files / 0 test rows**): `affected 2.4 s of 15 s green  full 19/19
ordered: alphabetical`, `coverage_collect.py — 19 node(s) from the lake, measured this content`,
`ran 19 selected test(s) — 19 passed in 1.97s`. The sample fits the 12 s clock with 19 nodes; the
7 changed files cover 2 (`covered 2/7`) because the probe's selection imports only the visibility
package.

**The brief's step 3 cannot run as written.** `TDT_COVERAGE_NIGHTLY=1 make test-visible` → rc 2 in
**255 s**, `18 errors in 233.36s`, `not_run: 6569`: `harness/tests/schemathesis_app.py:91` builds
`Settings`, which refuses unknown `TDT_` vars (`unknown environment variable(s):
TDT_COVERAGE_NIGHTLY`), so every xdist worker dies in collection and `-x` stops the run having
executed nothing. CI never meets it (nightly selection is `backend/tests` only).

**Next command (successor):** `make quick ARGS="--base 21d9bc448"` reproduces the after-row in
`evidence/worklogs/lanes/lake-feed.md` §9; this lane is done and `lane/lake-feed` is pushed.

**Open question (owner):** two gaps the filter cannot close. (1) `scripts/tests` is not in
`make test-visible`'s selection, so a `scripts/` module has an edge only when a fed test imports
it (`covered 0/1` on `scripts/quick.py` here, honestly named). (2) `TDT_COVERAGE_NIGHTLY` is
refused by the product's settings allowlist whenever `harness/tests` is collected, so the env-var
spelling of the brief's own command is impossible on this tree; the allowlist lives in
`backend/app/` and widening it for a harness concern is the owner's call.

---

# STATE — lane/quick-honest (off `land/final5` @ `cdeefdeb0`)

**Base:** `land/final5` @ `cdeefdeb0`, worktree `/tmp/wt-qh`, branch `lane/quick-honest`.
**What changed (LAW-QUEUE §81):** the `affected` row now carries the cut and the order —
`partial 40/346`, `full N/N`, `partial 12/40 (time)`, `ordered: recent-red` — and the sample is
ordered by likelihood of failing (own last red, then the owning file's, then alphabetical) instead
of alphabetically. A sample the lake says the clock cannot finish is **NOT MEASURED**, not red,
and it is not run at all: `harness/core/proc.py:80` returns a killed child with every stream
discarded, so a kill can only ever prove nothing.

**Measured here (`make quick`, 3 runs each):** before `21.0 / 21.7 / 22.1 s`, `affected 15.0 s of
15 s over-promise RED`, `4 red(s)`, exit 1; after `7.1 / 7.2 / 7.3 s`, `affected 1.4 s NOT
MEASURED  partial 0/40 (time)  ordered: recent-red`, `3 red(s)`, exit 2. The three remaining reds
(`raw-runner` on `scripts/claim_kit.py`+`scripts/evidence.py`, pyrefly on a backend contract, and
`12 file(s) over the hard ceiling`) are on the base and are not this lane's.

**Next command:** `make quick` in a tree whose lake has a coverage edge — this checkout's lake has
**5** `test_coverage` rows, so every sample falls back to whole test files and the head costs
106 s, which is why the live row reads `partial 0/40 (time)` and not the brief's `partial 40/345`.

**Open question:** when the head of the likelihood order cannot fit the clock, should the stage
(a) run nothing and say `NOT MEASURED` (today), or (b) skip the expensive head and spend the clock
on the cheaper nodes below it, reporting `partial 12/40 (time)` with the skipped ones named? (b)
answers more often and no longer runs the *likeliest* test. Owner decision.

---

# STATE — land/final5 (landing lane `land-devx`)

**Base:** `land/final4` @ `e9517d8a1`, worktree `/tmp/wt-ldevx`, branch `land/final5`.
**Merged:** `lane/devx-home` (4 commits) — the work-log instrument now has a tracked home
(`harness/devx/`, 35 tests, a dated baseline block, `make log-lint`) and §74's rule: a rule
enforces what `git ls-files` tracks, the private corpus is counted report-only, and an absent
corpus is a printed state rather than an exit code.
**§54 pre-flight:** `merge-tree` tree `db49afd32`; `git diff --numstat e9517d8a1 db49afd32` →
12 files, 11 of them code/target/spec — **not** content-empty, so a merge and not a delete.
**Conflict:** one, `STATE.md` — resolved `--ours` and then rewritten here (a landing lane's page
is the tree it was rendered on, §69); the branch's live open question is kept verbatim below.

**Next command:** `cd /tmp/wt-ldevx && make verify-fast` is **not** a lane's gate — the next command is
`git push origin land/final5`, then the proofs re-run in `/tmp/wt-ldevx-clean` (a plain
`git worktree add --detach`, **no** `harness-local/`) to show the enforced set is the same there.

**Open question:** `harness-local/agent-workflow/LAW-QUEUE.md` is **gitignored** (`.gitignore:12`),
so §42's `LANDED @ 9304307f9` flip and the status headers on §59–§74 exist only in working-tree
copies — `git clone` brings none of them, and `make law-check` on a fresh checkout is **9 reds /
exit 2** where this worktree is **0 reds / exit 0**. Two options, costed in `evidence/worklogs/lanes/land-devx.md` §5:
(A) track it at `docs/harness/LAW-QUEUE.md` and delete the untracked copy; (B) gitignore-proof it by
generating the status block. **Recommendation: (A)** — a law page is the one file whose *history* is
the artefact, and only a tracked file has history. Owner decision.

**Last thing that worked:** `make selftest` → exit 0, `7 instruments · 7 answer · 7 refuse · 35
registered` and **0 `UNREGISTERED`**, after two `[[registered]]` rows (`harness/devx/worklog_lint.py`,
`scripts/quick.py`). `make quick` → **22.3 s of 60 s, 4 reds** (base: 22.7 s, 5 reds). `make explain`
→ `78 make targets · 0 unclassified`.

---

# STATE — land/final4 (landing lane `land-quick`)

**Base:** `land/final3` @ `4db88d4aa`, worktree `/tmp/wt-lq`, branch `land/final4`.
**Merged:** `lane/quick-gate` (5 commits) — `make quick` is now on the head. The §54 pre-flight
was re-run with the child's own rc (`merge-tree` **rc 1**): one conflict, `STATE.md`, resolved
by keeping **both** bodies below; 9 files, **+1190 −1** by `numstat` — additive, so a merge and
not a delete.

**Next command:** `cd /tmp/wt-lq && make quick` — then the two planted reds: a raw
`subprocess.run` and a `STATE.md` with its headings stripped, each `sha256`-stamped before and
after the revert.

**Open question:** `make explain`'s target count moved with this merge (`quick` gained a row);
confirm **0 unclassified** at the merged head instead of quoting the branch's `34 · 0`.

**Last thing that worked:** `make lane-start LANE=land-quick` (the final3 instrument) created
this lane's work log and sidecar with `"stamp": "observed"` — rc 0, 878 B.

---

## From `lane/quick-gate` — the capability this merge lands

## The next command

    cd /tmp/wt-quick && make quick BASE=330aa53fd

Or, from a clone with the lake: `make quick` (its base defaults to `1084f1eaa`).

## What exists now

`make quick`: four stages, **9.4 s** best of 3 (shape 5.4, static 0.9, sizes 0.9, affected 2.1).
`scripts/quick.py` runs them and prints every skip; `scripts/quick_affected.py` owns the lake join.
`scripts/tests/test_quick.py` is 17 tests over both, driving a real seeded lake.

## The open question

**Four tree-shape reds are on the base, not on this lane** — reproduced in a clean detached
worktree at `330aa53fd` (`/tmp/wt-qg-base`):

| candidate | red at base | what it names |
|---|---|---|
| `raw-runner` | yes | `scripts/{facts,upkeep}.py`, `scripts/tests/{test_size_near_budget,test_upkeep}.py` |
| `ledger` | yes | `docs/concepts.md` is stale |
| `unregistered` | yes | `harness/bin/claims.py` has no `[[instrument]]` row |
| `census-drift` | **no — this lane fixed it** | a row for `quick`; `0 unclassified` now |

`test_every_target_has_one_row_and_no_row_is_a_ghost` is red at base too: `crit`, `fact`, `facts`,
`land-gate`, `reviews` have no `PROVENANCE` row. Not repaired here — five rows for other lanes'
targets is not this lane's decision.

`scripts/upkeep.py:lake_contact` calls a path `fresh` only when `run_blobs` has a row **and** its
blob equals HEAD's. `run_blobs` records a path only when the worktree differed from HEAD (ADR-0192),
so those two conditions are mutually exclusive and `fresh` is unreachable. `make quick` uses the
complement (`git_snapshots.sha` -> `git ls-tree`) and works. Filed, not fixed: `upkeep.py` is not
this lane's file.

## The last thing that worked

`make explain ARGS=quick` prints the row; `explain.py` says `34 gates catalogued · 0 unclassified`.

---

## Carried unchanged from `land-instrument` (`land/final3` @ `4db88d4aa`)

Kept, not overwritten: the open reds named there are live at this head, and a STATE page that
deletes a live question is the failure this file exists to prevent.

# STATE — land-instrument (land/final3)

**Next command:** `make lane-start LANE=land-instrument` — done; then the red test for the
writer's `## LOG` detection (`scripts/tests/test_evidence_lane_start.py`).

**Open question:** the `## LOG` red itself is **untracked** — `worklog_log.py` and the split
`worklog_lint.py` exist only in `/tmp/wt-lstart/harness-local/agent-workflow/tools/`, which
`.gitignore:12` excludes. §71 says the tracked home is `harness/devx/`. Landing them there is a
placement decision for the owner, not a landing; the proofs below ran the lane's own modules
copied into the worktree's gitignored `tools/` (sha256 recorded in the log).

**Last thing that worked:** both lane branches merged `--no-ff` on `land/final3` @ `092d9b3c2`
with a clean `merge-tree` each; `make lane-start LANE=probe-l3` created the work log and the
sidecar with `"stamp": "observed"` and changed no byte on a second run.

**Found, not yet fixed:** `scripts/evidence.py::lane_start` decides "the block exists" with a
substring test (`LOG_HEADER in existing`), so a log that only *mentions* `## LOG` in prose is
reported `(kept)` and stays red — the writer shares the trial grep's exact foolability (§72).

---

# STATE — lane/devx-home (merged into `land/final5`; kept verbatim, §54 additive-and-shown)

**Next command:** `make verify-docs BASE=1084f1eaa` for the two doc edits, then push.
**Open question:** should `harness-local/agent-workflow/LAW-QUEUE.md` be tracked? The five status
headers that take `make law-check` from 11 reds to 0 live in a gitignored file, so no other checkout
has them. A tracked law page creates a second home unless the `harness-local/` copy is deleted.
**Last thing that worked:** `make log-lint` in a worktree with **no** `harness-local/` —
`§10: 3 of 14 have a block · corpus: 0 report-only · enforced: 2 tracked, 0 red`,
`LOG: enforced 4 tracked, 1 red (land-final.md)`, exit 1. And `make law-check` → 0 reds, exit 0.
