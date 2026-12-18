# STATE — lane fresh-clone-corpus-red-1

**Status: complete on branch `lane/fresh-clone-corpus-red-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree /tmp/wt-fccr1.
Brief: harness-local/agent-workflow/briefs/fresh-clone-corpus-red-1.md.
Review: harness-local/agent-workflow/reviews/ci-green-after-land74-1-pass2.json.

## What changed
- Honest skip guards for the untracked private material:
  * `test_stages_real.py` (split from `test_stages.py`) skips both real-plan tests when
    `harness-local/corpus/real/quiet-2026-11-10.json` is absent.
  * `test_page_shots.py` skips each shot test when `page_png.resolve_day` cannot resolve its
    day (2026-11-28, 2026-12-01) or `harness-local/corpus` is absent.
  * `test_showcase_vocabulary.py` skips all six when a showcase definition under
    `harness-local/agent-workflow/evidence/foundation/showcases` or its corpus day is absent.
- Test-only helpers `private_material.py` (measured reasons) and `shot_ink.py` (shared ink
  measurement), keeping every touched test file at or under its recorded size budget.
- `scripts/denominator_baseline.json`: the tracked bare-rate place in
  `test_showcase_vocabulary.py` moved from line 119 to 118 after the shared helper extraction.

## Checks
- Fresh clone before guards: `10 failed, 92 passed, 12 skipped in 5.51s` (`uv run pytest
  scripts/edition_reel/tests -q` at 9c079cb3b, exit 1).
- Fresh clone after guards: `92 passed, 22 skipped in 1.94s`, exit 0.
- Fresh clone `scripts/tests`: `2122 passed, 5 skipped in 808.98s`, exit 0 (no reds there).
- Red-first mutation (guards reverted in the clone): `10 failed, 92 passed, 12 skipped`, exit 1.
- Corpus-present worktree (material supplied): 17 passed, 2 failed; the 2 are pre-existing
  showcase specimen assertions (0% two-ink ramp, 0 bytes z-move), reproduced on the base test file
  at 9c079cb3b (2 failed, 4 deselected, 30.61 s). All 19 selected tests executed — none skipped.
- `make verify-changed BASE=9c079cb3b` at e7c3bd384: green, 58 passed, 7 skipped, 0 failed; static 12.9 s +
  tests 166.2 s = 180.8 s, run 20261218T060846-2cc7eaf8b1 (7 test files selected).
- `make verify-static-changed BASE=9c079cb3b`: green for 6 files.
- `check_sizes --changed 9c079cb3b`: exit 0, 0 over budget (7 changed python files).
- `static_delta --base 9c079cb3b`: PASS, 0 introduced, 0 pre-existing, 0 fixed.
- `harness.py check --fail-on-seam --base 9c079cb3b`: exit 0, no seam touches.
- `rederive.py` at eaeee6618: exit 0, every pin matches, 0 of 4 walls to re-read. Derived commits:
  size pins bf884599b; parameter-proofs/scenarios/parity stamps 4d7d5cfb5; tip-audit mention census
  151->152 files in 73725367e; sabotage wall re-read 60/60, 234.2 s in eaeee6618.
- `tip-audit --require-tip`: 82/83, 1 red (lander's stale `suite` receipt), 0 of 4 walls STALE,
  tree clean.
- `log-lint` own worklog: 0 §10 defects, 0 LOG defects, 30 rows (pre-existing other logs red).

## Next command
- Lander: run `make land-suite` at the landed tree (the only tip-audit red is the suite receipt);
  then re-run `uv run python scripts/rederive.py`.

## Last thing that worked
- `uv run python scripts/rederive.py` clean at eaeee6618: exit 0, 0 of 4 walls to re-read, tree clean.
