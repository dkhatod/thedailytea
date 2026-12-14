# STATE — lane/tables-verify

**Where this lane starts:** `6166cc02d` (lane/tables-shape-b), base `1084f1eaa`, 25 commits.
Not a code lane: the code is committed; this lane produces the missing **landing pack**
(`briefs/LANDING.md` shape) because tables-shape-b ended its turn on a `verify-fast` job the
harness stopped (`j319 stopped`).

**Worktree:** `/tmp/wt-tverify -b lane/tables-verify lane/tables-shape-b` (coworktree; `.venv`
absent by design, `uv run` builds it in 211 ms).

## Next command

    cd /tmp/wt-tverify && .venv/bin/python scripts/static_delta.py --base 1084f1eaa
    cd /tmp/wt-tverify && .venv/bin/python scripts/check_sizes.py --changed 1084f1eaa

## Measured so far (this lane, own worktree)

    35 table tests              → 35 passed in 0.90s
    measure_tables.py (a4/phone) → 1 block ["table"], 883 px, 17 ruled parts [1,2] px,
                                   widest 646 (a4) / 330 (phone), 16 rows, table_part PRESENT

## Open question

Which consumer-test count to quote: the shape-b STATE.md says **202 passed, 7 skipped** across
12 files ("the ~176 consumer tests the previous lane named" is the tables-split figure).

## Last thing that worked

    /tmp/tmo 300 git coworktree add /tmp/wt-tverify -b lane/tables-verify lane/tables-shape-b
