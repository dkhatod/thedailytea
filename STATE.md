# STATE — lane/quick-gate, `make quick`

Base: **`land/final` @ `330aa53fd`**, worktree `/tmp/wt-quick`, branch `lane/quick-gate`.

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
