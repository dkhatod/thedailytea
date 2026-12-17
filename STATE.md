# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Brief + study read.** Projection of the reader wire (drop ledger/findings/critic/judge fields, keep judge view server-side),
per-page split (first sheet ≤ ~5 KB gzip), precompressed bytes + ETag at publish (no per-request gzip-9/brotli-11), identity proof.

**Premise corrections found in recon (to document in the report):**
- `page.refs` IS read by the reader: `frontend/src/lib/reader/memory.ts:62-78` `seenItemIds` (via `state.svelte.ts:740`, page passes). Keeping it.
- `page.blocks` IS read by `frontend/src/lib/reader/frameContinuity.ts:4-8` (`mapFramePage`, called from `state.svelte.ts:884`). Keeping it.
- `continued_from`/`continued_on` are only read by the review inspector; kept conservatively (in `page-plan.ts` `Page`, tiny).

**Next command.** Red tests first: backend `tests/test_reader_page_plan.py` (projection + split + precompress + 304), frontend plan route server test, identity render test.

**Last thing that worked.** `git coworktree add` worktree created; recon files read.
