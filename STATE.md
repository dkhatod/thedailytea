# STATE — lane/slow-test-timeout-policy-1-pass5 (docs-only followup; pass4 record below)

## Done
- **Pass5 (docs-only, no code/test logic):** closed the three pass4-review one-off followups on
  `bb02f29b7`:
  1. Pass4 worklog `Tip at end` set to the real pass4 branch tip `bb02f29b7` (`git rev-parse
     lane/slow-test-timeout-policy-1-pass4` = `bb02f29b72439bc4e20e7ec91481332a962cd559`);
     `Tip at start` `9c24e08e7` and the 5-file `Files touched` list unchanged (matches
     `git diff --name-only 9c24e08e7..bb02f29b7`).
  2. Added `## Ambition and reframe` to `evidence/worklogs/lanes/slow-test-timeout-policy-1-pass4.md`
     (review found no such section in the tracked blob; `grep -inE
     'altitude|ambition|attestation|reframe|content-addressed|release tag'` at `bb02f29b7`
     matched nothing): Altitude (reviewer zero re-derivation; every provenance claim names its
     commit; wall receipt outside judge), Depth (git diffs `9c7d2eb36..9c24e08e7` = 6 files and
     `b07129852..9c24e08e7` = `STATE.md` + `evidence/context-map.json` only; clean-tree rederive,
     never hand edit; real stamp commit `2c6b0267f`), Range (build/legal attestation habit,
     content-addressed tree vs label; keeps pass3 final `9c24e08e7` distinct from pass4 stamp
     commit `2c6b0267f`), reframe term **content-addressed attestation** vs rival **release
     tagging**. New pass5 worklog:
     `evidence/worklogs/lanes/slow-test-timeout-policy-1-pass5.md`.
  3. Corrected the pass4 worklog scenarios timing from `~9 s` (sections 4, 6, 9) to the committed
     `scripts/tip_stamps.json` receipt **6.7 s** at `f5c410527` everywhere, keeping the reviewer's
     independent 49 cases **5.9 s** measurement at `bb02f29b7` beside it (number honesty: repo
     receipt vs host variance).
- **Pass4 record:** docs-only followup of review(`slow-test-timeout-policy-1-pass3`) followup 1:
  pass3 worklog `Tip at end` set to its real branch tip `9c24e08e7` (`Tip at start` `9c7d2eb36`
  and the 6-file `Files touched` already matched `git diff --name-only 9c7d2eb36..9c24e08e7`);
  STATE Proof named `9c24e08e7` as the final pass3 commit (identical to `b07129852` except
  `STATE.md` and `evidence/context-map.json`, which no wall reads); pass4 worklog added;
  clean-tree rederive at `f5c410527` re-read scenarios green in 6.7 s (49 cases), stamps committed
  at `2c6b0267f`; final clean-tree rederive at `bb02f29b7` reports 0 of 4 walls to re-read.

## Proof
- Pass4 final branch tip `bb02f29b7`: `git diff --name-only 9c24e08e7..bb02f29b7` = 5 files
  (STATE.md, evidence/context-map.json, pass3 worklog, pass4 worklog, scripts/tip_stamps.json);
  pass4 `Files touched` list equals that set; `git show bb02f29b7:scripts/tip_stamps.json`
  records scenarios `6.7` s at `f5c410527` (inputs `4dbb1c0ff7b579f9`, state green).
- Pass5 commits: docs commit `f7dd51d41` (pass4 worklog truth + `## Ambition and reframe`,
  new pass5 worklog, STATE, evidence/context-map.json — 4 files); stamp commit `9c43c7ae5`
  (`scripts/tip_stamps.json` scenarios re-read at `f7dd51d41`: inputs `57e725e4949ef056`, 5.5 s,
  49 cases green; other three walls kept at their own shas); clean-tree rederive at `9c43c7ae5`
  reports 0 of 4 walls to re-read; the final STATE/context-map commit moves no wall input.
- Pass5 docs-only checks at the final clean tree (shas in Next command/report):
  `make verify-static-changed BASE=bb02f29b7` exit 0 docs-only arm — 0 python files differ,
  linters NOT run (NOT MEASURED for lint by design), 17 + 6 inventory tests passed, comments 0
  unmarked, doc sweeps green, context-map green; `make verify-static-delta BASE=bb02f29b7` PASS
  0 introduced / 0 pre-existing; `make check-sizes-changed BASE=bb02f29b7` green (vacuous:
  docs-only, 0 over); `make check-comments ARGS='--changed bb02f29b7'` 0 unmarked;
  `make log-lint` 0 red; `uv run python scripts/tip_audit.py --require-tip` 96/97 (sole red the
  lander-owned `evidence/suite_green.json` receipt), 0 of 4 walls STALE; clean-tree
  `uv run python scripts/rederive.py` 0 of 4 walls to re-read; `uv run python
  scripts/context_map.py --check` green LAST; `git status clean`.
- Pass4 wall certificate still valid: sabotage `fa64e410b7c933c3`, parameter-proofs
  `f886859960a898eb`, scenarios re-read at `f7dd51d41` (5.5 s, inputs `57e725e4949ef056`,
  state green), parity `43a77e482de05d18`; only the scenarios row moved.
- No code or test logic changed; no merge/push.

## Next command
- Report final sha (`git rev-parse lane/slow-test-timeout-policy-1-pass5`), diffs and checks; hand to
  review(`slow-test-timeout-policy-1-pass5`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation
  must land first for the 900 s slow deadline to be the effective bound under verify-changed.
- Land-79 conflicts for the lander (advisory): `STATE.md`, `docs/decisions.md`,
  `docs/harness/LANDING.md`, `docs/testing-visibility.md`, `evidence/context-map.json`,
  `scripts/sabotage_catalogue_gates.py`, `scripts/scripts_inventory.json`,
  `scripts/tip_stamps.json`; recompute the intersection at merge time
  (`docs/testing-and-deployment.md` is not one of them).
