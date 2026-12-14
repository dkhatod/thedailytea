# STATE — lane/no-compat

**Branch:** `lane/no-compat` off `land/queue` @ `3796715ab` (44 commits ahead of
`feat/postgres-slices-a-f` @ `27c2b20dc`, so land/queue is the base).

**Next command:**
`cd /tmp/wt-nocompat && uv run python scripts/harness_docs.py`

## What actually worked (recon that paid)

- `git coworktree add /tmp/wt-nocompat -b lane/no-compat land/queue` — picks up `harness-local/`
  (gitignored, `.worktreeinclude`) so the guard has something to read.
- The guard on the *landed* tree is **red, 58 findings, exit 1**: the 18 promoted names are not
  pointers at all on `land/queue`, they are **full duplicate copies**
  (`harness-local/agent-workflow/MANAGER.md` is 270 lines of prose). `lane/harness-docs` wrote its
  pointers into its own worktree; `harness-local/` is `.gitignore:12`, so they never propagated.

## Open question

Does sweep 2 exist on this base? `harness/session/` is absent on `land/queue`, and
`lake_receipts.py` contains no `schema` token. The legacy row shapes may be unlanded.

## The last thing that worked

`grep -rln schema harness/bin/tdt_test_visibility/` → `schema.py` exists and is the live schema
owner; receipts may already be schema-strict.
