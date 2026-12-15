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
