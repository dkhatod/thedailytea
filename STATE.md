# STATE — lane/p7-night-dispatch-pass2
**Base:** `9b6d5adb5` (`origin/land/final5`, the floor tip; lane started at `1a93ba17d` off `7d95332c6`
and was rebased onto the floor).
**HEAD:** see `git log -1`. **Unpushed.**
**Next command:**
    make land-suite              # on this clean tree; writes evidence/suite_green.json
    make tip-audit ARGS=--require-tip
**What changed (pass 2).**
- Blocker 1: `docs/projection-layer-design.md` re-quoted to the census at the rebased tip — §2/§7/§8
  `--map` 18 327 -> 18 321 B, §6 explain `83/40/11/20/12` -> `84/40/11/20/13`, tip-audit
  `59/25/3/11/20` -> `60/25/3/11/21`, sum `83 + 82 + 59 + 43 = 267` -> `84 + 82 + 60 + 43 = 269`;
  `scripts/view.py` `full_budget_bytes` pinned 18321. Red-before: `test_projection_census` 3 failed
  at `1a93ba17d`; green after with `test_view.py`.
- Blocker 2: rebased onto `origin/land/final5` (`9b6d5adb5`). Census conflicts resolved to the
  floor's file and re-derived at the rebased tree; the two derived commits (`f10386dbb` census and
  `2a23c5b78` explain-map pin/stamps) became empty/skipped and are superseded by this re-derive.
  `make walls-refresh` re-read only parity (76 passed, 9.0 s); `scripts/rederive.py` green on the
  clean tree.
**Open question:** none; the suite receipt is re-run at the final commit.
