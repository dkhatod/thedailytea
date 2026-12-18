# fresh-clone-corpus-red-1 — work log

**Wall clock:** 2026-12-18T00:22:49-05:00 → 2026-12-18T01:08:00-05:00   **Commands:** 29   **Guarded seconds:** unknown
**Tip at start:** 9c079cb3b   **Tip at end:** e7c3bd384 + this worklog commit   **Files touched:** 14

## LOG

```jsonl
{"t": "2026-12-18T00:22:49-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/fresh-clone-corpus-red-1 /tmp/wt-fccr1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git clone -q <source checkout> /tmp/fccr1-clone && git checkout -q 9c079cb3b && uv sync --locked", "exit": 0, "why": "reproduce"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests -q (fresh clone, before guards)", "exit": 1, "why": "reproduce"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests -q (fresh clone)", "exit": 0, "why": "census"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=fresh-clone-corpus-red-1", "exit": 0, "why": "worklog"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=9c079cb3b", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests -q (fresh clone, guards in place)", "exit": 0, "why": "both-directions"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests -q (fresh clone, guards reverted: mutation)", "exit": 1, "why": "red-first"}
{"t": null, "stamp": "none", "cmd": "uv run pytest test_stages.py test_stages_real.py test_page_shots.py test_showcase_vocabulary.py -q -rs (corpus-present worktree)", "exit": 1, "why": "both-directions"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "seam"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9c079cb3b", "exit": 0, "why": "static"}
{"t": "2026-12-18T00:43:46-05:00", "stamp": "observed", "cmd": "git commit -q -m 'test(edition-reel): skip real-corpus tests with the missing path in a fresh clone'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9c079cb3b", "exit": 2, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/base_showcase_check.py -q -k 'duotone or z_order' (base test file, scratch specimens)", "exit": 1, "why": "attribute"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9c079cb3b (showcase symlink removed)", "exit": 0, "why": "gate"}
{"t": "2026-12-18T00:53:25-05:00", "stamp": "observed", "cmd": "git commit -q -m 'docs(lane): fresh-clone-corpus-red-1 worklog, LOG and §10; STATE'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (size pins after the test split)", "exit": 0, "why": "rederive"}
{"t": "2026-12-18T00:53:49-05:00", "stamp": "observed", "cmd": "git commit -q -m 'chore(rederive): size pins after the edition-reel test split'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (walls refresh at bf884599b)", "exit": 0, "why": "rederive"}
{"t": "2026-12-18T00:55:09-05:00", "stamp": "observed", "cmd": "git commit -q -m 'chore(rederive): wall stamps re-read at bf884599b'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at 4d7d5cfb5)", "exit": 0, "why": "rederive"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "tip-audit"}
{"t": null, "stamp": "none", "cmd": "make log-lint / worklog_lint.py --verbose", "exit": 1, "why": "lint"}
{"t": "2026-12-18T00:56:54-05:00", "stamp": "observed", "cmd": "git commit -q -m 'docs(lane): record final checks in fresh-clone-corpus-red-1 worklog and STATE'", "exit": 0, "why": "commit"}
{"t": "2026-12-18T00:57:47-05:00", "stamp": "observed", "cmd": "git commit -q -m 'chore(rederive): tip-audit mention census +1 from the lane worklog'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (sabotage wall re-read at 73725367e)", "exit": 0, "why": "rederive"}
{"t": "2026-12-18T01:06:06-05:00", "stamp": "observed", "cmd": "git commit -q -m 'chore(rederive): sabotage wall re-read at 73725367e'", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at eaeee6618)", "exit": 0, "why": "rederive"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9c079cb3b (at e7c3bd384)", "exit": 0, "why": "gate"}
```

## 1. Where I started, and why there

The brief named one fresh-clone red: `scripts/edition_reel/tests/test_stages.py::test_a_real_plan_build_loads_nothing_outside_the_stages`.
A fresh clone at 9c079cb3b (`git clone`, `uv sync --locked`) red 10 tests in
`scripts/edition_reel/tests`, not one: 2 in `test_stages.py`, 2 slow shots in `test_page_shots.py`, and all 6 in
`test_showcase_vocabulary.py`. The other 92 passed and 12 skipped (2.7-5.5 s). `scripts/tests` in the same
fresh clone was already green: 2122 passed, 5 skipped in 808.98 s, exit 0 — no fresh-clone reds there.
The premise that the failure was unique to `test_stages.py` was the first thing the run corrected.

## 2. The recon that paid, and the recon that did not

- Paid: running the whole fresh-clone edition reel directory first (5.5 s) named all 10 failures and their exact paths.
- Paid: reading `test_pages.py`, `test_plan_diff.py`, `test_scenarios.py`, `test_verdict_draft.py` — four existing
  `pytest.mark.skipif(path)` patterns to copy.
- Paid: `git show <base>:<file> | wc -l` against `scripts/size_budgets.json` — every budget equals the file's
  current length, so any added line reds `check_sizes --changed` until a split frees room.
- Paid: running the base `test_showcase_vocabulary.py` (not our copy) against the same scratch specimens: 2 failed,
  confirming the two material reds predate this lane.
- Bought nothing: grepping for `harness-local/corpus` in `scripts/edition_reel/tests` — the tests reach the corpus
  through `review.one_day_edition` and `page_png.resolve_day`, so the literal never appears; the fresh-clone run was
  the only census that mattered.
- Bought nothing: looking for `harness-local/agent-workflow/evidence/foundation/showcases` in the source checkout
  and all worktrees — absent everywhere; only `scratch/foundation/showcases` exists.

## 3. Decisions, and what decided them

- Skip, never fake: guards return the missing path (`private_material.py`), so a fresh clone says
  `the private corpus is not here (harness-local/corpus)` rather than passing over nothing. Reversal: free.
- Day-aware guard: `page_png.resolve_day(day)` decides the page-shots guard (catches a corpus that exists but
  lacks 2026-11-28/2026-12-01); the showcase guard reads each definition's `base` day under `corpus/measured`.
  Reversal: free.
- Split the two real-plan tests into `test_stages_real.py` rather than add 11 lines to a 153-line/153-budget file.
  The source-closure seven stay in `test_stages.py` and still run everywhere. Reversal: one file revert.
- Extract the duplicated pixel arithmetic into `shot_ink.py` and the reasons into `private_material.py`; both are
  test-only and under 50 lines, so they carry no budget. Reversal: free.
- `scripts/denominator_baseline.json`: the tracked bare-rate place in `test_showcase_vocabulary.py` moved 119 -> 118
  when `_rgb` left the file. A place is a measurement; the offender did not disappear. Reversal: one line.
- No change to `verify-changed`/`verify-fast` selection, no fixture data invented, assertions unchanged.

## 4. Dead ends, with their price

- Believed the 10-line guard could simply be added to three files. `make verify-static-changed` named all three over
  budget (222/199, 309/292, 164/153) in 12 s; `check_sizes --write` refuses a raised budget. Cost: one edit + one gate
  run (~1 min), then two helper extractions and one split.
- Believed `harness-local/corpus` alone was the missing material for `test_showcase_vocabulary.py`. With a temporary
  symlink from `evidence/foundation/showcases` to the scratch definitions the six tests ran, and 2 failed on the
  specimens themselves (0% on the two-ink ramp; 0 bytes moved with the z row). Confirmed against the base test file:
  same 2 failures in 30.6 s — pre-existing, not the guard.
- Forgot pyrefly does not see the tests directory on its import path; the first `make verify-static-changed` red
  with `Cannot find module page_png [missing-import]`. Fixed with the repo's `# pyrefly: ignore[missing-import]`
  pattern on the three helper imports.
- Left the showcase symlink in place for the first `make verify-changed`: it ran the six specimen tests and failed
  on the same pre-existing 2 (17 passed, 2 failed in 180 s). Removed the untracked symlink; the normal worktree
  skips them.
- The first `rederive.py` at 73725367e triggered a sabotage wall re-read (234 s) and hit the command timeout at
  120 s mid-write; `make sabotage` kept running and restored `Makefile` itself. Waited for it, then reran
  `rederive.py` with a 420 s timeout: 60/60 guards bit, tree unchanged, stamp recorded.

## 5. What I could not find

Where the canonical `harness-local/agent-workflow/evidence/foundation/showcases/*.json` lived: absent in the source
checkout, the coworktree and a fresh clone; only `scratch/foundation/showcases/` holds `cover-a.json`,
`cover-duotone.json` and `atelier.json`, and those two specimen assertions still fail with them. A tool that prints
"showcases: found at <path> (n definitions), source of truth: evidence/… or scratch/…" would have answered this in one
call instead of a symlink probe and a base-file replay.

## 6. Where I waited

- Fresh clone `scripts/tests`: 808.98 s (13 min 29 s) — the long pole, run once in the background.
- Corpus-present run: 254.3 s for the four changed test files; `test_stages` alone 128 s; `test_page_shots` 150 s.
- `verify-changed`: 195.1 s with the showcase symlink present (red on the 2 pre-existing specimen assertions),
  then 183.7 s without it (green, 13 passed / 6 skipped, run 20261218T054852-9e994edeba).

## 7. What I would delete, and what I would keep

- Delete: the duplicate `_rgb`/pixel-loop arithmetic across `test_page_shots.py` and `test_showcase_vocabulary.py`
  (now one `shot_ink.py`).
- Keep even if redundant-looking: the day-aware guard calling `page_png.resolve_day`; a plain `corpus.is_dir()`
  check would be green on a checkout that has the corpus but not the named day.

## 8. What I would tell the next lane, in three lines

- Run `uv run pytest scripts/edition_reel/tests -q` in a fresh clone before trusting any "only one test" claim.
- Every budget in `scripts/size_budgets.json` equals the file's size; add no line without a split or a helper.
- `test_showcase_vocabulary.py` reads `evidence/foundation/showcases/` (absent here); only `scratch/foundation/`
  has specimens, and its 2 material assertions are red at base.

## 9. Honest numbers

- 10 fresh-clone red tests found (evidenced: fresh-clone log, 10 failed / 92 passed / 12 skipped).
- 10 skipped after guards, 0 failed (evidenced: 92 passed / 22 skipped in 1.94 s).
- 0 reds in fresh-clone `scripts/tests` (evidenced: 2122 passed / 5 skipped / 808.98 s).
- 4 changed test files at or under budget (evidenced: check_sizes --changed 0 over).
- 2 pre-existing showcase material reds when definitions are present (evidenced: base-file run 2 failed in 30.6 s).
- verify-changed scoped green at 60a14074e: 13 passed, 6 skipped, 0 failed, static 10.6 s + tests 171.1 s =
  183.7 s, run 20261218T054852-9e994edeba; at e7c3bd384: 58 passed, 7 skipped, 0 failed, static 12.9 s +
  tests 166.2 s = 180.8 s, run 20261218T060846-2cc7eaf8b1 (7 test files selected; evidenced: logs).
- static_delta --base 9c079cb3b PASS: 0 introduced, 0 pre-existing, 0 fixed (evidenced: /tmp/static_delta.log).
- rederive.py at eaeee6618: exit 0, every pin matches, 0 of 4 walls to re-read (evidenced: rederive run).
- Derived pins from this lane: size pins in bf884599b; parameter-proofs/scenarios/parity stamps at
  bf884599b in 4d7d5cfb5; the tracked worklog added one tip-audit mention file (151 -> 152 mentions,
  101 -> 102 records) in 73725367e; sabotage re-read 60/60 bit, 234.2 s, in eaeee6618.
- tip-audit --require-tip: 82/83, 1 red (suite receipt stale at this tree, lander's land-suite), 0 of 4 walls
  STALE, tree clean (evidenced: exit 1, expected).
- Own worklog: section10_defects [], log_defects [], 30 rows (evidenced: worklog_lint functions on the file).
- Estimated 13 min saved for the next lane by not rerunning fresh-clone `scripts/tests` when only
  `scripts/edition_reel/tests` changes (unevidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the fresh-clone run named every red in 5.5 s).
- `make explain` — not_used (no gate red needed explaining; the failures named their own paths).
- `make cost` — not_used (the first fresh-clone run showed slow tests fail in 1-5 s without corpus; the present run was timed directly).
- `make verdict` — not_used (the base was a clean land tip 9c079cb3b and the red reproduced there in the fresh clone).
- `make lanes` — not_used (single lane, no shared tracked file being edited concurrently).
