# tables-port — STATE

**Tip:** `ec5b99972` + the evidence commit · **branch** `lane/tables-port` · **base** `1084f1eaa`
**Status:** port COMPLETE and tested. Gates partially red, both reds named and measured.

## Next command

    cd /tmp/wt-tables && make verify-static-delta BASE=origin/main

Expect 16 red: `pyrefly 6`, `sizes 10`. `ruff 0`, `format 0`.

## The open question

Do the ten size budgets get (a) a responsibility split — `plugins/blocks.py` 389→786 is the only
big one, `plugins/tables.py` is the fix — or (b) an argued `write` for the nine small growths
(+2 to +48 lines)? **This is the owner's call, not a lane's.** `check_sizes --write` was
deliberately not run: raising a ceiling to pass is forbidden.

## Last thing that worked

    uv run pytest backend/tests/test_tables_parse.py \
                    backend/tests/test_tables_pipeline.py \
                    backend/tests/test_tables_draw.py -q
    → 35 passed in 0.38s

## Facts a successor must not re-derive

- `origin/main` is **not** an ancestor of `1084f1eaa` (318 commits apart). Attribute with
  `/tmp/wt-base` (clean `1084f1eaa`), where `static_delta --base origin/main` **PASSES**.
- The six source commits are tables-only; 17 paths total; no split was needed.
- One conflict, `fullstory.py`, resolved to **one** import — `address.py`/`wall.py` do not exist here.
- `_half_up` lives in `flow/block_text.py` now, not `flow/blocks.py`.
- No stored plan anywhere contains a `table` block. `make cover` cannot prove tables.
- `page_plan.py` is dirty in `/private/tmp/wt-air` (unclaimed, 3 h ago). Not my conflict to resolve.
- `/tmp/measure_tables.py <fixtures-dir> <tree>` reproduces every render number.
