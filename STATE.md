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

**Next command.** Nothing blocked on this lane's fix. Second, separate defect found and **not**
fixed (see below): `test_curated_variety.py`'s fixture pins are stale at base.

## 2. The variety red is a real pre-existing red, hidden by the file's own fixture

With the cap raised (`TDT_TEST_TIMEOUT_SECONDS=1200`) the test does not time out — it **fails**:
`test_curated_variety.py:528`, `_measured(FIXTURES, readings) == pinned[:4]`:

```
material-weekend   measured 10 pages            pinned 12
days-reading       measured 13 pages            pinned 11
days-nopix         measured  9, ('cover-lead-type', 'cover:opening', 'cover:cast')
                                               pinned 10, ('cover-lead-type-opening-big', ...)
days-quiet-rundown measured  3, lead 'title'    pinned (other)
```

The fixture half is fully determined by **tracked** files (`dev/fixture_inputs.py:15` →
`backend/tests/curated_fixture`, all in git), and the fixture path has no memo (`flow/compose.py`:
none), so it is reproducible and cheap: **all 8 fixture editions compose in 1.1 s** in-process.
In-lane A/B, full recompute, with the role row and with it stashed: **identical for all 8** — the
row does not move composition, and the pins are stale at base 1084f1eaa without it.

Why nobody saw it: the session fixture composes the private real days as well (430-520 s,
`backend/tests/compose_cache.py:4-6`), so `conftest.py`'s 300 s SIGALRM errors all six tests before
any assertion runs. pytest's `--timeout` cannot lift that cap; `TDT_TEST_TIMEOUT_SECONDS` can, and
`conftest.py:29` calls it "an internal probe override, not a reader setting".

**Not fixed here, deliberately.** Re-pinning is moving a baseline to hide a failure (AGENTS,
"Prove and maintain"), and the drift (12→10, 11→13 pages and a different cover descent) is a
composition behaviour change whose owner is not this lane. Handoff: last re-measure was
`0180e4030` ("gate 21: the variety baseline re-measured"), so bisect `0180e4030..1084f1eaa`, using
the 1.1 s fixture-only probe (`/tmp/probe_variety_one.py`) rather than the 300 s file.

**Second path, same number (j339).** The same node on a separate clean base worktree
(`/tmp/wt-base`, at `1084f1eaa`, 0 dirty files): `1 failed in 366 s`, and the same pins —
`material-weekend` 10 vs 12, `days-reading` 13 vs 11, `days-quiet-rundown` lead `title` vs
`heading`. Pre-existing at base by two independent routes.

## 3. Does the row move a live paper? No — measured (j340)

Four real days composed in-process with the row and with it reverted
(`git checkout 1084f1eaa -- blocks.py` … `git checkout HEAD -- blocks.py`):

```
fullstory-2026-11-16   pages=38  ('cover-lead-type', 'cover:opening', 'cover:cast')   both
heavy-2026-11-14       pages=14  ('cover-lead', 'cover:cast')                         both
live-2026-11-16        pages=42  ('cover-lead-type', 'cover:opening', 'cover:cast')   both
live-2026-11-28-events pages=29  ('cover-lead-type', 'cover:opening', 'cover:cast')   both
```

Identical page counts and cover blocks either way, and three of the four print through
`cover-lead-type` — the block this row fixes. So the change moves no page and no block: it
changes the role recorded on that standfirst part (`body` → `deck`), which the page signature,
the fill and contrast critics read. Stored editions keep the old role (append-only).

## 4. Incident: `git stash` is repository-wide, and this lane paid for it

A background run did `git stash push backend/.../blocks.py`, composed for 350 s, then
`git stash pop`. Another lane pushed a stash in that window, so the pop applied **their** stash:
six unmerged docs files (`AGENTS.md`, `CONTRIBUTING.md`, `docs/*`) in this worktree. Repaired with
`git reset --hard HEAD` (nothing of mine was uncommitted: my work is committed); the foreign
stash entry was left in place for its owner. Red/green was then re-proved without stash
(`git checkout <ref> -- <file>` / `git checkout HEAD -- <file>`): 4 offenders → 34 passed.
Filed as friction.
