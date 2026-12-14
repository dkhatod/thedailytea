# tables-split — STATE

**Tip:** `f62359d3b` · **branch** `lane/tables-split` · **base** `1084f1eaa` · **off** `lane/tables-port`
**Status:** the split is DONE and proven; ONE gate stays red, and it is the one the owner asked to be
told about rather than written away.

## Next command

    cd /tmp/wt-tsplit && uv run python scripts/static_delta.py --base 1084f1eaa

Expect exactly one introduced failure: `sizes: backend/app/plugins/blocks.py` (457 vs budget 389).
`ruff 0`, `format 0`, `pyrefly 0`.

## The open question (owner's call, not a lane's)

`plugins/blocks.py` **786 → 457**. The table is 341 of the port's 397; the other 68 lines were never
the table's, so the split cannot reach 389:

| residue | lines | owner |
| --- | --- | --- |
| `block_word_texts` / `_texts_under` / `_WORD_KEYS` | 29 | the block set (read side); 3 consumers |
| `_close_list_now` | 14 | a list's close, shared with a table's open |
| docstrings (block set, class) | 8 | the set |
| delegation + import + `_reset_tables()` | 8 | the split's own cost |
| anchor-record routing in `_close_anchor` | 4 | anchors (ADR-0010 amend. 01) |
| `Iterator` import + unclosed-table tail | 3 | the set / the walk |

Two shapes, both measured (`grep -n '^    def _'`, `wc -l`):
- **A (this branch):** keep 457. Nothing unrelated moves; `static_delta` keeps one red.
- **B:** also take `_close_anchor`/`_anchor`/`_linked` (64 lines, ADR-0010 amendment 01) to a
  `plugins/links.py` mixin and the word traversal (29) to its own module → **457 − 93 + 4 ≈ 368**,
  under 389, and `links.py` would be a second kind-agnostic seam whose second user is `_flush`.

Do not `--write` blocks.py: it would hide the question (§"Never `--write` a ceiling above a file the
split can fix").

## Last thing that worked

    uv run pytest backend/tests/test_tables_{parse,pipeline,draw}.py -q   → 35 passed in 0.67s
    uv run python /tmp/measure_tables.py backend/tests/fixtures/tables /tmp/wt-tsplit
    → 1 table block · 883 px · 17 ruled parts {1,2} px · a4 646 px and phone 330 px
    (on /tmp/wt-base the same fixture is 68 blocks: 33 paragraph + 35 heading)

## Facts a successor must not re-derive

- `check_sizes --changed 1084f1eaa` reports **0 over budget for "yours"** if you claim the paths
  *after* the branch grew: the claim timestamp becomes the attribution base. Read the `branch:` line.
- The "90 % of its budget" rule cannot be read literally (every ratcheted file is at exactly 100 %).
  Read it as 90 % of the 700-line ceiling: exceptions were `body.py` 1007, `feedparse.py` 738,
  `page_plan.py` 714, `pieces.py` 701 — each justified in its own commit subject, none split.
- The port's "pyrefly 6" were 3 copies of `int(dict[str, object].get(…))`; now one `_span_count`.
- Read `plugins/blocks.py` with `ctx_execute` + a line range: `sed`-through-the-tool returned
  `Cut, 5976 B` twice and looks like EOF.
- Work log: `harness-local/agent-workflow/evidence/worklogs/lanes/tables-split.md`.
