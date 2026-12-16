# STATE — lane base-reds-2

**Base:** `origin/land/final5` = `8c4d8e04f`. **Worktree:** `/tmp/wt-br2` · **Branch:** `lane/base-reds-2`.

**Next command:** none — both reds fixed, checks green, `rederive.py` at the final commit says every
pin matches (parameter-proofs and scenarios re-read at the tree because their input moved).

## What exists

- `62fc08369` fix(flow): the imports red — `law_share(style: Style)` requires the validated
  contract; `flow/page_air.py` no longer imports the style loader (ADR-0088 §8). `lint-imports`
  12 kept / 1 broken -> 13 kept / 0 broken; owning tests 14 passed.
- `dbecb75a3` fix(sizes): prune-2's two shrunk budgets re-derived with the scoped owner tool
  (`337->332`, `159->131`), `PINNED_WRITTEN_50` re-derived `905bd073 -> 81d23bb7`. Test 1 failed ->
  1 passed; check_sizes suite 39 passed.
- `4ff46727b` evidence(lane): worklog `evidence/worklogs/lanes/base-reds-2.md`.
- re-derive commit: `scripts/tip_stamps.json` (parameter-proofs 17/17, scenarios 49) at `4ff46727b`.

## Base reds left alone

- `test_law_check.py` §82 pin `9c0ab736f` — `lane/law-log-reds`.
- `make quick` shape: page-currency 4 STALE docs + ledger — `base-reds-fix`.
- `make quick` sizes on a clean tree: `check_sizes.py:264` refusal guard ignores `--changed`.

## Checks

`make verify-changed BASE=8c4d8e04f` green (4 files, 15 passed, 150.9 s) · `lint-imports` 13 kept ·
`check_sizes --changed` 0 over budget/ceiling · `verify-static-delta BASE=8c4d8e04f` PASS 0/0/0 ·
`rederive.py` all pins match · `make tip-audit ARGS=--require-tip` pending final commit.
