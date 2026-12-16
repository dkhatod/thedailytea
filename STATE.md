# STATE — lane/pin-collapse (continuation)

**Base:** `land/final5` = `bca8fb2f4` (rebased from `b248a46ac`). **HEAD:** see `git log -1`. **Unpushed.**
**Tip at handoff:** `7de5457fd` + this STATE commit.

**Next command:** nothing owed on the code; one command if the tree moves again:

    uv run python scripts/rederive.py   # then commit + run again on the clean tree

**What changed.**
- `scripts/check_sizes_base.py` (new, `lines_at_ref` split out of `scripts/check_sizes.py`): uses
  `harness.core.proc.run`, no raw `subprocess`. `scripts/check_sizes.py` budget lowered 476 -> 446.
- New `("evidence", ".py", 700)` scope in `scripts/check_sizes.py`: `evidence/projection/census.py`
  and `evidence/tier/counts.py` are now measured instead of refused. `census.py` has a NEW budget row
  `929` at its current 929 lines (over the 700 ceiling = named debt, not growth; no ceiling was raised).
  `scripts/size_budgets.json` dropped the stale `<50`-line row for `check_sizes_base.py` and holds
  `rederive.py`: 214, `test_rederive.py`: 121.
- `scripts/rederive.py` (new): census, `EXPECTED`, reachable counts, report page, stamps in order;
  refuses rather than invents; the clean read happens before each commit-pinned step so a pin this
  run wrote skips the page/stamps honestly (commit, then run again).
- Pins after the rebase: `EXPECTED = 166`, reachable `live 287`, `census.py` 929 lines, doc table
  38 consumers / 235 mentions, report page re-rendered clean, wall stamps refreshed at `dc620cffc`.
- Base reds fixed here (both reproduced at `bca8fb2f4`): raw `subprocess` in
  `scripts/tests/suppression_ratchet.py`; two `# type: ignore` in `scripts/tests/test_view.py`
  (replaced by a `cast`); `PINNED_WRITTEN_50` in `test_check_sizes_write.py` follows the merged tree.

**Open questions for the owner.**
1. `evidence/projection/census.py` is at 929/929 budget: the next line there reddens `check_sizes`;
   it wants a split, named here not done (scope).
2. `evidence/tier/counts.py` (85 lines) is in the new `evidence` scope but has no budget row — under
   its 700 ceiling, so fine until it grows past 700.
3. The brief named `make rederive`; no such target exists. The script is the entry point
   (`docs/harness/HOWTO-tooling.md`); adding a make target would move the target census, report and
   reachable pins, so it was not added.

**Last thing that worked:** `uv run python scripts/rederive.py` twice on the clean tip — rc 0 both
times, 0 bytes changed, `walls-refresh: 0 of 4 wall(s) to re-read`; the audit verb 60/60 at the tip.
