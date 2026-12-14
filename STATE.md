# STATE — lane/tables-shape-b

**Where this lane starts:** `ade78763a` (lane/tables-split), `branch lane/tables-shape-b`, base `1084f1eaa`.
Everything green there except one red: `sizes: plugins/blocks.py` — budget **389**, size **457**.

**Owner ruling:** shape B — `links.py` + a words module, lane estimate ≈368. Done, and measured.

## Next command

    cd /tmp/wt-shapeb && .venv/bin/python scripts/check_sizes.py --changed 1084f1eaa

Expect `0 over budget` on both labelled lines. Then the two gates below.

## State of the tree right now

| file | lines | budget | note |
| --- | --- | --- | --- |
| `backend/app/plugins/blocks.py` | **361** | 389 | was 457; the walk keeps prose, figure, list, image, `_stated_px` |
| `backend/app/plugins/links.py` | **122** | none (ceiling 700) | `LinkParse`: anchor state, `_link_start`/`_link_end`, `_anchor`/`_linked` |
| `backend/app/plugins/words.py` | **44** | none (under 50: exempt) | `block_word_texts` + `_texts_under` + `_WORD_KEYS` |

## The green numbers (this commit)

    uv run python scripts/static_delta.py --base 1084f1eaa  → PASS, 0 introduced (ruff/format/pyrefly/sizes)
    .venv/bin/python scripts/check_sizes.py --changed 1084f1eaa → 0 over budget (branch line: 18 changed, 0 over)
    pytest test_tables_{parse,draw,pipeline}.py               → 35 passed
    pytest <9 consumer files>                                → 202 passed, 7 skipped (no DB / no clean source)
    measure_tables.py backend/tests/fixtures/tables           → 1 table block · 883 px · 17 ruled parts
                                                                {1,2} px · a4 646 px / phone 330 px

## The shape, and the one thing that decided it

`LinkParse` records an anchor **at flush time**, so it passes through `_flush` — the owner's
constraint is that a third mixin there must re-prove the 35 table tests *and* the 883 px render in
the same commit. Both are in the commit body, not in a later one.

`words.py` is re-exported from `blocks.py` by name, not imported at four sites: `block_word_texts`
is SDK surface (`docs/plugins.md` §2) and `feedparse.py` sits at its recorded 738 budget, so
splitting that import would cost a fifth ceiling write for one line.

## Open question, for whoever wants it

`_stated_px` + `_STATED_PX` (21 lines) and the figure/caption trio (`_close_caption`,
`_close_cite`, `_close_figure`, 29 lines) are the next two coherent blocks in `blocks.py`, both
kind-agnostic and both untouched by the table. Not moved: 361 is under 389 with 28 lines of room,
and a split that pays for room it does not need is the snake eating its tail.

## Last thing that worked

`git coworktree add /tmp/wt-shapeb -b lane/tables-shape-b lane/tables-split` — one command, the
split's 9 commits already in place. Claim held on all four paths since 13:29.
