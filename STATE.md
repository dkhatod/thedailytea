# STATE — lane/test-value-queue

**Base:** `ec681a919b` (`origin/land/final5`, 12 commits ahead of the cut base `5b03b700fd`;
rebased 16 Dec). **HEAD:** see `git log -1`. **Unpushed.**

**Next:** land-gate/merge by the owner. Verified at the rebased tip (all below exit 0):

    uv run pytest scripts/tests/test_value_report.py scripts/tests/test_taxonomy*.py \
        scripts/tests/test_test_value*.py scripts/tests/test_projection_census.py -q   # 61 + census
    make tip-audit ARGS=--require-tip    # 60/60, 0 stale
    uv run ruff check . ; ruff format --check . ; uv run pyrefly check   # 0 / 0 / 0
    uv run python scripts/check_sizes.py --changed land/final5   # 6 files, 0 over budget

`make test-taxonomy ARGS=--queue` has run: committed queue count 416, pinned 416 (redundant 148,
unproven 268); `--check` exits 0 and the owning tests pass (184 passed).

**What changed.**

- `scripts/test_value.py --deletion-queue` (parsed in `test_value.py`, rendered by
  `value_report.render_deletion_queue`) prints only `redundant` and `unproven` rows with rule,
  evidence and the named replacement candidate (or `none named`); load-bearing/declared/unmeasured
  are never queued. Nothing is deleted by it.
- One genuinely redundant test deleted from `backend/tests/test_layout_height.py` (the legacy
  height test) as a body-identical duplicate of `test_the_default_preset_is_valid` in
  `backend/tests/test_layout_service.py`
  (both `validate_layout(DEFAULT_LAYOUT)`; a third copy remains in `test_layout_look_width.py`).
  Its `KNOWN_UNASSERTED` census entry was removed. `PINNED` in `scripts/test_taxonomy.py` fell
  `417 -> 416`; the committed queue must match.
- Docs updated: `docs/test-value.md` (queue mode), `docs/test-taxonomy.md` (first pin fall);
  after the rebase `evidence/projection/census.json` and `docs/projection-layer-design.md`
  re-derived (value_report.py 311 lines, `render_deletion_queue` 33, census test 10 passed).

**Queue regenerated.** `harness/report/test-taxonomy-queue.json` now carries count 416, pinned 416,
redundant 148, unproven 268 (`weak_evidence` 201, cuts 416/215/83/19). Re-collection read 9111
nodeids, so the denominator's `judged_tests` moved 8885 -> 9111 independently of the deletion; the
queue count moved only by the deleted row.
