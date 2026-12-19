# STATE — lane/slow-test-timeout-policy-1-pass6 (docs-only truth fix; pass5 record below)

## Done
- **Pass6 (docs-only, no code/test/wall logic):** closed the two pass5-review one-off followups on
  `8d903f63aa995f64840a505b38fa4f67bfb0f3b5`:
  1. Pass5 worklog `Tip at end` set from free prose to the real pass5 branch tip
     `8d903f63aa995f64840a505b38fa4f67bfb0f3b5` (`git rev-parse
     lane/slow-test-timeout-policy-1-pass5`), with a one-line pass6 note in its section 3: the
     blob at `8d903f63a` carried the placeholder and this edit is a scenarios wall input re-signed
     by the pass6 clean-tree rederive.
  2. Pass4 worklog `## Ambition and reframe` Altitude bullet reworded from "the outside judge the
     author cannot hand-edit" to the auditable claim: `tip_stamps.current`
     (`scripts/tip_stamps.py:130-145`) recomputes the input digest at HEAD and at the stamp sha so
     a hand-edited sha/digest reds STALE; `tip_audit.walls` (`scripts/tip_audit.py:475-488`)
     accepts the recorded green state — the signer's word, not independent re-execution;
     independent wall runs are separate evidence. `scripts/tip_stamps.json` is tracked and
     writable. Depth/Range bullets and the **content-addressed attestation** reframe term kept
     honest, not padded. New pass6 worklog:
     `evidence/worklogs/lanes/slow-test-timeout-policy-1-pass6.md`.
- **Pass5 record:** docs-only followup of review(`slow-test-timeout-policy-1-pass4`) on
  `bb02f29b7`: pass4 `Tip at end` set to `bb02f29b7`; `## Ambition and reframe` added to the
  pass4 worklog; pass4 scenarios timing corrected from `~9 s` to the committed **6.7 s** receipt at
  `f5c410527` (reviewer's independent 49 cases 5.9 s at `bb02f29b7` beside it). Commits: docs
  `f7dd51d41`, stamp `9c43c7ae5`, final `8d903f63a` (pass5 branch tip, named in its worklog).

## Proof
- Pass5 final branch tip `8d903f63aa995f64840a505b38fa4f67bfb0f3b5`: `git diff --name-only
  bb02f29b7..8d903f63a` = 5 files (STATE.md, evidence/context-map.json, pass4 worklog, pass5
  worklog, scripts/tip_stamps.json); `git grep 8d903f63a` on the pass6 tree hits the pass5
  worklog header and this STATE.
- Offending bytes at `8d903f63a` (before this pass): pass5 worklog header line 4 held
  `Tip at end: final sha in the report (this worklog commit + clean-tree rederive stamp commit
  follow)`; pass4 worklog Altitude bullet held "the wall receipt … the outside judge the author
  cannot hand-edit".
- Pass6 commits: docs commit `a38120d10` (STATE.md, evidence/context-map.json, pass4 worklog,
  pass5 worklog, new pass6 worklog — 5 files); stamp commit `5829afbe5` (`scripts/tip_stamps.json`
  only: scenarios re-read at `a38120d10`, inputs `ec913c43c50ee697`, 6.6 s, 49 cases green; the
  other three walls kept at their own shas); clean-tree rederive at `5829afbe5` reports 0 of 4
  walls to re-read; this final STATE/context-map commit moves no wall input, so the stamp stays
  current. The pass6 branch tip is this commit (`git rev-parse lane/slow-test-timeout-policy-1-pass6`).
- Pass6 docs-only checks at the final clean tree (shas in the report):
  `make verify-static-changed BASE=8d903f63a` exit 0 docs-only arm — 0 python files differ,
  linters NOT run (NOT MEASURED for lint by design), 17 + 6 inventory tests passed, comments 0
  unmarked, doc sweeps green, context-map green; `make verify-static-delta BASE=8d903f63a` PASS
  0 introduced / 0 pre-existing; `make check-sizes-changed BASE=8d903f63a` green (vacuous:
  docs-only, 0 over); `make check-comments ARGS='--changed 8d903f63a'` 0 unmarked;
  `make log-lint` 0 red; `uv run python scripts/tip_audit.py --require-tip` 96/97 (sole red the
  lander-owned `evidence/suite_green.json` receipt), 0 of 4 walls STALE; clean-tree
  `uv run python scripts/rederive.py` 0 of 4 walls to re-read; `uv run python
  scripts/context_map.py --check` green LAST; `git status` clean.
- Wall certificate: sabotage `fa64e410b7c933c3`, parameter-proofs `f886859960a898eb`, parity
  `43a77e482de05d18` unchanged; scenarios re-read by the pass6 clean-tree rederive (seconds and
  sha recorded in `scripts/tip_stamps.json`).
- No code or test logic changed; no merge/push.

## Next command
- Report the pass6 final sha (`git rev-parse lane/slow-test-timeout-policy-1-pass6`), diffs and
  checks; hand to review(`slow-test-timeout-policy-1-pass6`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation
  must land first for the 900 s slow deadline to be the effective bound under verify-changed.
- Structural, and the reason this followup class keeps recurring: no tracked file inside commit N
  can name N, and this worklog is a scenarios wall input, so a pass's own `Tip at end` cannot carry
  its own tip sha. Pass6 fixes pass5's; the fix for the class is a `log-lint`-derived field or a
  lander fill.
- Land-79 conflicts for the lander (advisory): `STATE.md`, `docs/decisions.md`,
  `docs/harness/LANDING.md`, `docs/testing-visibility.md`, `evidence/context-map.json`,
  `scripts/sabotage_catalogue_gates.py`, `scripts/scripts_inventory.json`,
  `scripts/tip_stamps.json`; recompute the intersection at merge time
  (`docs/testing-and-deployment.md` is not one of them).
