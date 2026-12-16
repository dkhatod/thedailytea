# STATE — lane/view-failures

**Base:** `941748db6` (`origin/land/final5`, after `lane/followups-1` and `lane/followups-2`).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** none owed on the lane; the land lane merges this tip into `land/final5` and
re-runs `make tip-audit ARGS=--require-tip` at the merge commit.

**Open question:** none.

**Rebase 4 onto `941748db6` (16 Dec).** All 15 lane commits replayed onto `941748db6`; the
`STATE.md`, `docs/projection-layer-design.md` and `evidence/projection/census.json` conflicts were
reconciled on the merged tree:

- `docs/projection-layer-design.md`: `tip-audit` consumer row `41 | 24 | 3 | 10 | 4`, sum
  `80 + 74 + 41 + 43 = 238`, matching lines re-measured (`10 test files, 196 matching lines`).
- `evidence/projection/census.json` re-derived with `uv run python scripts/rederive.py`
  (`tip-audit` consumers 41: 24 code / 3 docs / 10 tests / 4 records; `unclassified: 0`).
- `scripts/tests/test_projection_census.py` 10 passed; `check_sizes.py --changed 941748db6`:
  4 changed files, 0 over budget, 1 over ceiling (`evidence/projection/census.py` 929/929,
  named debt).

**Last thing that worked (clean tip `00eb86d39`):** `pytest scripts/tests/test_view.py
scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py
scripts/tests/test_script_cli_imports.py -q` **50 passed**; parity trio **76 passed**;
`cmp` `view failures --full` vs `scripts/escapes.py` **7051 B** byte-identical, `--map` ==
`--full`, brief **161 B**, `--json` **74 rows**; temp-root corrupt-`reds.jsonl` probe: `escapes.py
--root tmp` exit 2 and `view failures` exit 2 in brief/full/json/map; `ruff check .` 0 (one
pre-existing invalid-`# noqa` warning at `scripts/evidence.py:137`); `reachable.py --check`
`live 288 · manual 9 · one-shot 1 · orphan 2 — as pinned`; `report.py --check` matches (7 rows,
4 re-measured live at `00eb86d39`); `make walls-refresh` 0 of 4 to re-read at `00eb86d39`;
`make tip-audit ARGS=--require-tip` **60/60, 0 red, 0 stale, page 409 B** (all four readings
green: sabotage `f2d91820b`, knob-proofs `bcabb5f33`, scenarios/parity `c2263d9b0`); census
`view.py` 316 L, `escapes` targets `escapes,view`.
