# STATE — lane/test-value-queue

**Base:** `5b03b700fd` (`land/final5` when the worktree was cut). **HEAD:** see `git log -1`.
**Unpushed.**

**Next command:** regenerate the committed queue and run the checks once the nodeid collection exists:

    make test-taxonomy ARGS=--queue        # expects .cache/tdt-visibility/test-value/collected.json
    make test-taxonomy ARGS=--check
    make check-sizes-changed BASE=land/final5
    git commit && make walls-refresh && git commit -am "chore(walls): refresh ..."
    make tip-audit ARGS=--require-tip

**What changed.**

- `scripts/test_value.py --deletion-queue` (parsed in `test_value.py`, rendered by
  `value_report.render_deletion_queue`) prints only `redundant` and `unproven` rows with rule,
  evidence and the named replacement candidate (or `none named`); load-bearing/declared/unmeasured
  are never queued. Nothing is deleted by it.
- One genuinely redundant test deleted: `backend/tests/test_layout_height.py::test_a_legacy_block_without_a_height_still_saves`
  was a body-identical duplicate of `test_layout_service.py::test_the_default_preset_is_valid`
  (both `validate_layout(DEFAULT_LAYOUT)`; a third copy remains in `test_layout_look_width.py`).
  Its `KNOWN_UNASSERTED` census entry was removed. `PINNED` in `scripts/test_taxonomy.py` fell
  `417 -> 416`; the committed queue must match.
- Docs updated: `docs/test-value.md` (queue mode), `docs/test-taxonomy.md` (first pin fall).

**Open question.** The committed queue `harness/report/test-taxonomy-queue.json` is still at 417
until `make test-taxonomy ARGS=--queue` runs after collection; that is the next command.
