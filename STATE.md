# STATE — lane/tables-shape-b

**Where this lane starts:** `ade78763a` (lane/tables-split), `branch lane/tables-shape-b`, base `1084f1eaa`.
Everything green there except one red: `sizes: plugins/blocks.py` — budget **389**, size **457**.

**Where it ends:** the split is done at `b3659eb65`. `blocks.py` **361**, under 389. All four size axes
0 introduced. The 35 table tests and the 883 px render are re-proved *in the split's own commit*,
because `LinkParse` records anchors at flush time and therefore passes through `_flush`.

## Next command

    cd /tmp/wt-shapeb && .venv/bin/python scripts/static_delta.py --base 1084f1eaa   # PASS, 0 introduced
    cd /tmp/wt-shapeb && .venv/bin/python scripts/check_sizes.py --changed 1084f1eaa  # 0 over budget

## State of the tree right now

| file | lines | budget | note |
| --- | --- | --- | --- |
| `backend/app/plugins/blocks.py` | **361** | 389 | was 457; the walk keeps prose, figure, list, image, `_stated_px` |
| `backend/app/plugins/links.py` | **122** | none (new file → ceiling 700) | `LinkParse`: anchor state, `_link_start`/`_link_end`, `_anchor`/`_linked` |
| `backend/app/plugins/words.py` | **44** | none (under 50: exempt) | `block_word_texts` + `_texts_under` + `_WORD_KEYS` |
| `backend/app/plugins/tables.py` | 429 | none (new file → ceiling 700) | docstring only: two claims about the old owners were false |

## The green numbers (commit `b3659eb65`)

    scripts/static_delta.py --base 1084f1eaa   → PASS — 0 introduced on ruff/format/pyrefly/sizes
                                                 (pyrefly also reports 14 fixed vs the base)
    scripts/check_sizes.py --changed 1084f1eaa → 4 changed of yours · 0 over budget · 0 over ceiling
                                                 branch: 18 changed · 0 over budget · 4 over ceiling
                                                 (the 4 are the predecessor's named debt, untouched)
    pytest test_tables_{parse,draw,pipeline}.py                 → 35 passed in 1.18s
    pytest 12 consumer/seam files                              → 202 passed, 7 skipped (87.45s)
    harness.py check --fail-on-seam --base 1084f1eaa            → seam gate passed (plugins)
    measure_tables.py backend/tests/fixtures/tables             → 1 table block · 883 px ·
                                                17 ruled parts {1,2} px · a4 646 / phone 330 · 16 rows
    probe_links.py, /tmp/wt-tsplit@ade78763a vs here            → byte-identical (9 lines, 6 cases)
    scripts/size_budgets.json                                   → NOT touched by this lane

## The shape, and the two things that decided it

`LinkParse` is the third kind-agnostic mixin: `_link_start`/`_link_end` return `bool` and the walk
falls through, exactly like `TableParse`'s three callbacks. It has to record at flush time, which is
the seam the owner said not to take on a unit test alone — so the 35 table tests and the 883 px render
are quoted in the split commit's body, not in a later one.

`words.py` is re-exported from `blocks.py` **by name**, not imported at four sites: `block_word_texts`
is SDK surface (`docs/plugins.md` §2) and `feedparse.py` sits at its recorded 738 budget, so splitting
that one import line would cost a fifth ceiling write to buy a move.

## Open question, for whoever wants it

`_stated_px` + `_STATED_PX` (21 lines) and the figure/caption trio (`_close_caption`, `_close_cite`,
`_close_figure`, 29 lines) are the next two coherent blocks in `blocks.py`, both kind-agnostic and both
untouched by the table. Not moved: 361 is 28 lines under budget, and a split that pays for room it does
not need is the snake eating its tail.

## Last thing that worked

    git coworktree add /tmp/wt-shapeb -b lane/tables-shape-b lane/tables-split
    # one command, the split's 9 commits already in place; claim held on 4 paths since 13:29

Work log: `harness-local/agent-workflow/evidence/worklogs/lanes/tables-shape-b.md`.
