# STATE — lane/quick-gate, `make quick`

Picked up at **`land/final` @ `330aa53fd`** in `/tmp/wt-quick`. Base worktree is this one; the
clone's lake is the main checkout's (`.cache/tdt-visibility/visibility.duckdb`, 7 `run_blobs`,
5 `test_coverage`, 3 `coverage_runs`).

## The next command

    cd /tmp/wt-quick && make quick

## The open question

`run_blobs` records a path **only when the worktree differed from HEAD at run start** (ADR-0192),
so `(run, path) ∈ run_blobs` and `blob == HEAD's blob` are mutually exclusive. `scripts/upkeep.py`
`lake_contact` calls a path `fresh` only when both hold, so **`fresh` is unreachable there** —
every covered module reads `unknown` or `stale`. `make quick` must therefore fall back to
`git_snapshots.sha → git ls-tree`, or its edge stage would inherit an always-empty edge. Filed in
the report; not repaired here (`upkeep.py` is not this lane's file).

`coverage_collect._SOURCE_PREFIXES` is `("backend/app/", "frontend/src/")`, so **no `scripts/` or
`harness/` file can ever carry a coverage edge.** Stage 4 is structurally a `backend/app/` +
`frontend/src/` instrument, which is why its manifest fallback is not optional.

## The last thing that worked

Recon only: claim recorded, `check_sizes --changed 1084f1eaa` reads 152 changed files (no claim
base yet), 1 over budget, 11 over ceiling as named debt.
