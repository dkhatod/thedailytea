# STATE — `lane/cap-derive`, the 300 s cap derived from measurement

Worktree `/tmp/wt-cap` (`git coworktree add`, branch `lane/cap-derive`) from
**`origin/land/queue3` @ `8eae9a4f1`**, not the briefed `origin/land/queue2` @
`39f532723`: `git merge-base --is-ancestor 39f532723 8eae9a4f1` succeeds, so
queue3 is strictly ahead of the named base and nothing was dropped.

## The node, and the number that decides it

`backend/tests/test_curated_opener.py::test_no_desk_page_prints_ink_past_the_content_foot[phone]`
died at 300.0 s in one run and passed in 5.4 s in another, on one blob.

Measured here, same tree, minutes apart:

| read of `_desk_days()` | wall | what it is |
|---|---|---|
| warm (`harness-local/cache/compose/` populated) | **4.2 s** | 12 dirs of `*-a4.json`/`*-phone.json` |
| cold (no compose cache) | **353 s** | 12 unique desk days, mean 29.4 s, max 71.0 s |

So the node is **not hung and not load-bound**: it composes twelve desk days
whenever the checkout has no compose cache, and the compose cache is untracked
and per-checkout. A fresh worktree pays 353 s; a warm one pays 4 s. `300 s` is
`conftest.DEFAULT_TIMEOUT_S`, i.e. *below the cold cost* — the cap asserted
nothing and fired on a cache-state accident. Same command, back to back in this
worktree: 308 s killed, then 4.47 s passed. That is the flake, reproduced.

## The fix

Declare the node's measured cost instead of inheriting a cap it cannot meet:

- `@pytest.mark.slow` — `verify-fast` runs `-m 'not slow'`, so the fast path
  never pays 4 s or 353 s at random.
- `@pytest.mark.timeout(DESK_READ_BUDGET_S)` = `2 × 353 s` = 706 s — `slow`
  exempts only the SIGALRM; pytest-timeout's 300 s body deadline still applied,
  so `slow` alone would still have been a red on a cold cache.
- `conftest.py` prints the guard line honestly: a node that declares its own
  deadline is no longer reported as covered by the 300 s default.

## The next command

Prove it cold: clear the twelve desk-day bundle dirs and run the node under the
new budget; then `pytest backend/tests -k "curated_opener or curated_spine"`.
