# STATE — lane fresh-clone-corpus-red-1

**Status: guards committed; corpus-present proof running; checks pending (no merge, no push).**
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
- `scripts/denominator_baseline.json`: the one tracked bare-rate place in
  `test_showcase_vocabulary.py` moved from line 119 to 118 after the shared helper extraction.

## Evidence so far
- Fresh clone before guards: `10 failed, 92 passed, 12 skipped in 5.51s` (`uv run pytest
  scripts/edition_reel/tests -q` at 9c079cb3b).
- Fresh clone after guards: `92 passed, 22 skipped in 1.94s`, exit 0.
- Fresh clone `scripts/tests`: `2122 passed, 5 skipped in 808.98s`, exit 0 (no reds there).
- Red-first mutation (guards removed in the clone): `10 failed, 92 passed, 12 skipped`, exit 1.
- `make verify-static-changed BASE=9c079cb3b`: green for 6 files, sizes 0 over budget.
- Corpus-present proof on the final files: running (log /tmp/wt-fccr1-present-final.log).

## Next command
- Finish the present-direction run, record it in the worklog, then run `make verify-changed
  BASE=9c079cb3b`, `check_sizes --changed 9c079cb3b`, `static_delta --base 9c079cb3b`, seam
  check, `rederive.py` at the final commit, `tip-audit --require-tip`, `make log-lint`.

## Last thing that worked
- Fresh-clone `scripts/edition_reel/tests` green-with-skips (92 passed, 22 skipped) on the final
  test files; red-first mutation back to 10 failed.
