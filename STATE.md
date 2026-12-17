# STATE — lane curated-prune-levers-2-pass2

**Lane:** `lane/curated-prune-levers-2-pass2` · **Worktree:** `/tmp/wt-cpl2p2`.
**Merged:** `origin/land/final5` `682f0295c` into `lane/curated-prune-levers-2` `b2e14d5ce`
(merge commit `62f83b718`; derived `69501c320`; 4 derived conflicts resolved `--ours` then re-derived).

**Done (committed):**
- `arrange.py` trimmed 337 -> 334 lines without behaviour change (final5 budget 335; rederived budget
  334; `arrangement_offer` now owns `candidates`, declined expression uses
  `len(arrangement_offers) - len(candidates)`).
- Review followups 1-4: reuse test fixture now stamps `scale_step`, varies cost so `best_at` picks a
  non-first step, sizes the allowance so deleting either credit reds, and asserts the crown step;
  prose denominators/paths and ADR Related updated; template test docstring fixed.
- Mutations proven red: delete declined credit, delete reused credit, `step=0.0`, `step=0.5`,
  restore `best_at`, `candidates` returns all offers. Baseline 3 passed.
- Worklog: `evidence/worklogs/lanes/curated-prune-levers-2-pass2.md`.

**Checks at the final commit:** owning tests + 5-file neighbour row **61 passed, 8 skipped**;
`check_sizes --changed origin/land/final5` 6 files 0 over (arrange 334/334, search 359/359);
`static_delta --base origin/land/final5` PASS; seam gate passed; `rederive.py` every pin matches,
0 of 4 walls stale (sabotage/parameter-proofs/scenarios/parity all green at 69501c320);
`tip-audit --require-tip` **77/78** (0/4 stale; the one red is the lander's land-suite receipt at 682f0295c);
`log-lint` own lane green. Page identity on the 5 reviewed editions (12..16): `edition_items`
canonical sha identical 5/5, `layout.candidate_budget` identical 5/5; against lane after only the
probe-date closing word differs, against base code the non-derived diff is only `params.tried`.

**Next command:** re-review `curated-prune-levers-2-pass2`; land after the review. The lane does not
merge or push.

**Open question:** unchanged from `curated-prune-levers-2`: the `+0.5`/`+1.0` scale-step prune
(1 010 ms/issue) waits on the budget-as-input design.

**Last thing that worked:** all four wall re-reads at the merge tip plus the final-commit probe and
`rederive` clean-tree verification.
