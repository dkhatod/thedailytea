# STATE — lane legacy-composer-s2-backend (pass 2)

**Branch:** `lane/legacy-composer-s2-backend-pass2` off `lane/projection-doc-derived-pass2`
(`68bfd26f0`, 19 commits on `origin/land/final5` `9b6d5adb5`). **Worktree:** `/tmp/wt-lc2b`.
The S2 backend work itself is the 25 rebased commits from `lane/legacy-composer-s2-backend`
(`56134b615`, originally off `8c4d8e04f`).

**Next command:** none for pass 2. Landing order: `lane/legacy-composer-s2-frontend` first or
both in the same batch (the frontend still calls `/v1/profiles/{id}/layout` and deletes
`frontend/src/lib/paper/layout.ts`); at the merged tip run `scripts/rederive.py` and
`make walls-refresh`.

**What pass 2 did (review `harness-local/agent-workflow/reviews/legacy-composer-s2-backend.json`):**

- **Blocker 1 — FIXED:** rebased onto `lane/projection-doc-derived-pass2` (the design page
  quotes no census number); `scripts/rederive.py` at the final commit rewrote the stale
  `evidence/projection/census.json`; `scripts/tests/test_projection_census.py` 9 passed.
- **Blocker 2 — FIXED:** removed the 14 stale `KNOWN_UNASSERTED` nodeids of the 6 deleted
  legacy layout test files from `backend/tests/assertions.py` (47 -> 33 rows, census comment
  notes the removal); `backend/tests/test_the_suite_can_fail.py` 9 passed.
- **Followups taken:** `pyproject.toml` `app.rankers` removed from both import-linter
  `forbidden_modules` lists; `ComposeService.plan` docstring now states a `composer='legacy'`
  profile composes curated until migration 0043 (S3) drops the flag, and the stale
  `composer_reasons` comment (no writer of `composer`/`fell-back`) corrected; worklog written
  at `evidence/worklogs/lanes/legacy-composer-s2-backend.md`.
- **Noted only:** the brief's "`test_curated_only_cutover.py` red-first" is unsupported by
  history (feat `859b0e5ae` before test `dcdcc91b5`); `Profile.composer`'s unused select and
  the column drop stay for S3; `frontend/src/lib/paper/layout.ts` stand-in resolves on the
  frontend S2 merge (that branch deletes the file).

**Open question:** `make verify-changed` may fall back to the whole suite (deleted files have
no importers, and `census.py` is a changed subprocess-only file); the static stage and the
owning tests are run directly if it does. The pre-existing reds remain `test_law_check`
(LAW-QUEUE §82), `test_curated_back_page_geometry.py` (~200 s), `test_product_facts.py` (96
pinned vs 95 measured) and the broken `page_air -> app.curated.styles` import-linter
contract.

**Last thing that worked:** after the rebase and the two blocker fixes, both blocker tests are
green (9 passed each) and `scripts/rederive.py` reports every pin matches the tree.
