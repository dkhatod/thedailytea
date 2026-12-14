# STATE — lane/template-leak

**Defect (pre-existing at `1084f1eaa`).** `test_no_editorial_copy_prints_in_the_furniture_colour`
red with 4 offenders: `('cover-lead-type*', 'longread-standfirst', '{item.deck}')`.

**What the evidence says the defect is NOT.** The literal never prints: `flow/blocks.py:383-392`
(`fill`) drops an unfilled slot and records `fit.block_slot_unfilled`
(`fill('{item.deck}', {}, f)` → `''`, `['fit.block_slot_unfilled']`). Render probe (6 renders,
braces=0 everywhere): a deck that is absent is *omitted* (`omit_empty_deck_gap`,
`branch_layout.py:151`): cover-lead-type 4 parts → 3, lead-head 4 → 2.

**What it IS.** `longread-standfirst` had no row in `blocks.ROLE_BY_TYPE`, so the type lead's
deck was typed `body` by `UNKNOWN_ROLE` (`blocks.py:147`) while every other deck is `deck`.
Its ink came from the fallback, not from a stated row: one `UNKNOWN_ROLE` decision from
furniture. The test also quoted the *old* fallback (`... , "label")`), so it reported four
phantom gold offenders and could not see the real condition.

**Fix (2 files, both at their size budget → net 0 lines each).**
- `blocks.py`: `"longread-standfirst": "deck",` + the round-5 comment corrected (it claimed
  "*every* role the style prints states its own row"; 41 of 100 do not).
- test: resolves the role through the owner (`UNKNOWN_ROLE`, `TONE_BY_ROLE`) and fails when an
  editorial slot's ink comes from the fallback or resolves to the accent, naming each offender
  with its reason.

**Proved.** Red → green on the same command with only the role row changed; neighbour probe
(`lead-head`, `article-head`) prints with and without a deck before and after; `static_delta
--base 1084f1eaa` PASS (`sizes: 0 introduced`); `check_sizes --changed 1084f1eaa` 0 over;
ruff check + format clean; `test_curated_style_fixture.py` + `test_curated_compose_page.py`
49 passed; `test_curated_cover_promise.py` 16 passed 1 skipped.

**Next command.** Nothing blocked. Open datum: `test_curated_variety.py`'s 6 composition tests
hit the repo's per-test SIGALRM cap (`conftest.py:142`, 300 s) in this worktree while two other
lanes' suites ran (load 10.3 on 18 cores). pytest's `--timeout` does **not** lift it — the cap is
`TDT_TEST_TIMEOUT_SECONDS`, documented at `conftest.py:29` as an internal probe override, not a
reader setting. Probe running: same test with the cap at 1200 s (`j338`).
