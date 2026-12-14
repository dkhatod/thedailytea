# STATE — lane dead-recovery / green-reds leg

**Where:** `/tmp/wt-dgreen` on `lane/dead-green-reds`, base `1084f1eaa`.
**Work:** `evidence/recovery/dirty/green-reds.patch` (+11/−21, 2 files) from the dead
lane `green-reds`, which staged it and died before `git commit`.

## Next command

```sh
# after this commit the leg is done.
uv run pytest scripts/tests/test_verdict_end_to_end.py scripts/tests/test_verify_tally.py -q
```

## The last thing that worked

Both files apply clean and both tests are green: `test_verdict_end_to_end.py`
**10 passed in 4.85 s**, `test_verify_tally.py` **18 passed in 2.21 s**.

**Red-first, same input:** restore only `scripts/verify_tally.py` to `HEAD` and keep the
test → **2 failed, 8 passed** (`assert 0 == 2`); restore both halves → **10 passed**.
So the pair is one change: `root: Path = ROOT` binds at import, and the fixture's
`root=repo` lambdas were the workaround for exactly that.

## Corrected premise (mine)

I expected the staged test to be RED: it asserts
`VERDICT: SAFE TO MERGE   base 1084f1ea (given by --base)` and `Verdict.line()` prints
`VERDICT: SAFE TO MERGE  (<reason>)` with two spaces. Wrong — the first line comes from
`first_line()` (`scripts/verdict_answer.py:354`), which already appends
`   base <sha8> (<why>)`. Running the test cost 5 s; the read would have cost a wrong
report.

## Open question

`scripts/tests/test_verify_tally.py` has **no** test for the trap itself — that a
`root=` default bound at import silently answers about the checkout. The docstring says
it; nothing fails if someone re-binds it. One line: a test that patches `verify_tally.
ROOT` and asserts `tests_for(...)` selects the scratch tree.

## Sizes
`check_sizes --write` recorded scripts/verify_tally.py 568 -> 572 (check_sizes.py rule 2).
