# STATE — lane floor-reds-1 (fix the reds at the floor dc03238a2)

Base = `origin/land/final5` @ `dc03238a2`; worktree `/tmp/wt-fr1`; branch
`lane/floor-reds-1`; worklog `evidence/worklogs/lanes/floor-reds-1.md`. No merge, no push; no
land-suite, verify-full or quick-wide gate was run. OptMem skipped.

## Decisions
- **Read-cut floor growths:** `docs/data-model.md` and `docs/schema.md` each got a truthful
  `**TL;DR:**` signpost (their added content is page-plan-wire's `edition_plan_wire` guarantee /
  schema; kept). Both pages are no longer offenders, their baseline rows are removed and pinned
  fell **83 -> 81**.
- **vulture @60:** the 6 page-plan-wire names `get_edition_plan` / `get_edition_plan_wire`
  (FastAPI `@router.get` callbacks) and `wire_body` / `DROPPED_PAGE_FIELDS` /
  `DROPPED_PLAN_FIELDS` / `DROPPED_PRIMITIVE_FIELDS` (reader-plan test-facing API read through
  the module by `backend/tests/test_reader_plan.py` and `test_edition_plan_wire.py`) are
  whitelisted in `backend/vulture_whitelist.py` with one comment per mechanism; the block is
  appended so a union with pass3's appended block is mechanical.
- **Headings:** `scripts/doc_heading_allows.toml` gained one row for
  `docs/adr/README.md: Everything else (203 ADRs, by number)` (203 -> 204 with ADR-0088 amendment
  39 in page-plan-wire-1-pass3); placed after the existing 199-ADR row, not at the end.

## Proof at the final commit (tree clean)
- **Owning tests:** `pytest scripts/tests/test_check_read_cut.py scripts/tests/test_check_doc_headings.py scripts/tests/test_vulture_ratchet.py scripts/tests/test_docs_dupes.py -q` -> 54 passed.
- **Read-cut:** `check_read_cut.py --check` -> our 2 stale rows gone (pinned 83 -> 81); the 3
  remaining findings are pass3-owned (PERF.md, development-setup.md, testing-and-deployment.md)
  and fixed on its branch. `--write-baseline` refuses at this tip because those 3 are red; the
  lowered baseline is the exact JSON the writer emits for our rows.
- **Vulture:** `vulture_ratchet.py` -> our 6 cleared (16 new -> 10 new, all 10 pass3-owned).
- **Headings:** default (origin/main) green; `--base d07086b32` leaves 5 red, all pass3-allowed
  (STATE.md x4, core/CONTEXT.md); `--base 0ddc4e9c1` leaves 2 red, pass3-allowed
  (projection-layer-design.md x2).
- **Other gates:** `check_doc_citations.py` green; `docs_dupes --check` GREEN at this tip (this
  STATE.md drops the floor's STATE.md:13 restatement; if the lander keeps another lane's STATE.md
  the line is base-reds-3's); `static_delta --base dc03238a2` PASS; `harness.py check
  --fail-on-seam --base dc03238a2` passed; `check_sizes --changed dc03238a2` green (vacuous: the
  only changed Python is the exempt `backend/vulture_whitelist.py`).
- **Union with pass3, simulated in `/tmp/fr1-union`** (our commit + pass3's 3 TL;DR docs, appended
  whitelist block, 7 allow rows, `source_state.STATES` deletion): `check_read_cut
  --write-baseline` pinned **79**, `--check` green; `vulture_ratchet` 0 new;
  `check_doc_headings` green with 0 removed at origin/main, `d07086b32` and `0ddc4e9c1`.
- **`rederive.py` at final commit:** green, every pin matches and 0 of 4 walls stale.
- **`tip-audit --require-tip`:** 81/82 pass, 0 of 4 walls STALE; the 1 red is the suite receipt
  (`evidence/suite_green.json`), which is the lander's `make land-suite` to re-earn.
- **`make log-lint`:** this worklog is not among the red lines; 28 tracked logs are red at the
  floor (PREEXISTING-ISSUES row 3, `log-lint-preexisting-1`).

## Next command
Re-run `scripts/rederive.py` after committing; then `make tip-audit ARGS=--require-tip` and
`make log-lint`; the lander unions with `lane/agent-docs-2-trim-pass3` and re-runs
`check_read_cut --write-baseline` at the union tip (expects pinned 79 and 0 findings).
