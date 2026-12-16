# STATE — lane land-q53

**Landed:** `lane/prune-2` @ `eb713b3e9` (two body-identical test duplicates deleted, pin 416 → 414)
**Base:** `origin/land/final5` = `7d95332c6` (the brief named `b2830ef7c`; moved by land queues 51/52)
**Worktree:** `/tmp/wt-lq53` · **Branch:** `lane/land-q53` (tracks `origin/land/final5`).

**Next command:** `git push origin HEAD:refs/heads/land/final5`, then
`git ls-remote origin land/final5` must equal the merge sha.

## What exists

- `lane/prune-2` rebased onto `7d95332c6` (3 lane commits; the lane's stamps commit went empty
  against the base's renamed `parameter-proofs` stamp and was dropped).
- Conflicts resolved by re-deriving, not by picking a side: census `orphan_lines` 38498 at the
  rebased tree; `docs/projection-layer-design.md` §6 consumer rows read from the census.
- **The red the lane could not see:** `make sabotage` at the rebased tip was **42/43, 1 BASELINE
  RED, exit 2** — `doc-citation-symbol`'s gate `check_doc_citations.py` was red before any
  mutation on four citations in prune-2's new `docs/test-taxonomy.md` paragraph (a deleted
  test cited in the `file::symbol` form, and three mutation keys written as `module::mutator`). The
  `sabotage` wall declares only `scripts/sabotage*.py` + `harness/selftest.toml` as inputs, so a
  doc edit never moves its digest: `tip-audit` said `ok, green read`, `walls-refresh` had nothing
  to re-read. **Finding reported, not redesigned here.** Fixed the doc honestly (prose names the
  deleted test; mutants written as mutants) — no `HISTORICAL` license, no assertion weakened.
- `harness/report/test-taxonomy-queue.json` regenerated at the merged tree with the shared lake
  **read-only**: 414 rows = 146 redundant + 268 unproven · weak_evidence 200 · cuts 414/214/83/19 ·
  cost present (143 612 lake rows, 4 411 tests) · 233/414 priced · collection 9 222 nodeids.
  Diffed against the base's 416-row queue: the two deleted nodeids are the only removals; 119
  surviving rows differ in `seconds` only.
- Walls re-read at the rebased tip (parameter-proofs 17/17, scenarios 49 cases; parity and
  sabotage kept at their own shas) — **no red reading signed**; `sabotage` re-run 43/43 exit 0.
- `evidence/worklogs/lanes/land-q53.md`, and prune-2's worklog scrubbed of its home path.

## Verified at the pre-merge tip

- `test_taxonomy.py --check` green · `rederive.py` every pin matches · `check_sizes --changed
  7d95332c6` 0 over budget/ceiling · ruff 0 · format 0 (2 368 files) · pyrefly 0 errors
- `pytest scripts/tests/test_taxonomy*.py test_test_value*.py test_projection_census.py
  test_static_argv_parity.py -q` 89 passed · parity trio 76 · owning backend 5 files 125 passed
- `check_doc_citations.py` exit 0 · `make sabotage` 43/43 exit 0 · `make tip-audit
  ARGS=--require-tip` 65/65 · 0 red · 0 of 4 STALE · exit 0
- `reachable.py --check` live 295/9/1/2 as pinned · `report.py --check` matches this tree
- `make verify-docs BASE=7d95332c6`: no seams; `harness.py scrub` reds on 4 **pre-existing** home
  paths in files this merge does not touch (the fifth, prune-2's worklog, is fixed in its own
  commit)

## Lane quick-clean-tree-sizes — state

**Branch:** `lane/quick-clean-tree-sizes` off `origin/land/final5` = `b88af8a04` · **Worktree:** `/tmp/wt-qcs`.
**Next command:** merge into the land branch; the lane is done and its checks are in
`evidence/worklogs/lanes/quick-clean-tree-sizes.md`.
**What moved:** `scripts/check_sizes.py` now refuses only the working-tree form (`--changed` /
`--changed HEAD`); `--changed <named base>` on a clean tree is `green (vacuous: nothing changed,
so nothing was checked)` and exits 0, and `scripts/quick.py` prints that line in the `sizes` row.
**Open question:** none. Two shape reds (`page-currency` on `docs/art-direction.md`, `ledger` on
`test_concepts.py::test_the_committed_ledger_is_not_stale`) and
`test_check_sizes_write_tree.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget`
(two prune-2 rows: `backend/tests/test_layout_look_width.py` 337→332, `test_picture_facts_10.py`
159→131) are pre-existing at `b88af8a04` and are not this lane's.
