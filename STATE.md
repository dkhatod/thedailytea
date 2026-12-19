# STATE — lane/slow-test-timeout-policy-1-pass3

## Done
- 1bc884d82 docs-only pass3 on `9c7d2eb36`: STATE land-79 conflict list replaced by the real 8-file
  overlap — `STATE.md`, `docs/decisions.md`, `docs/harness/LANDING.md`, `docs/testing-visibility.md`,
  `evidence/context-map.json`, `scripts/sabotage_catalogue_gates.py`, `scripts/scripts_inventory.json`,
  `scripts/tip_stamps.json`. `docs/testing-and-deployment.md` is changed by none of the ten land-79
  lanes; `verify_changed.py`/`land_check.py`/`land_rows.py` are untouched here and not conflicts.
- 1bc884d82 pass2 worklog header corrected from the lane diff: `Files touched` adds
  `scripts/tip_stamps.json`; `Tip at end` is `9c7d2eb36`. LANDING names ~1137–1170 s (33 s CI
  static measured in `ci-land-78-reds-1` → ~1137 s; `1200 − 30` ceiling = 1170 s); land-79 first.
- fe2437611 pass3 worklog tracked (context-map captures it) and clean-tree rederive at 1bc884d82
  re-read 2 of 4 stale walls: parameter-proofs 81.2 s, scenarios 9.1 s, both green.
- b07129852 wall stamps from clean-tree rederive at fe2437611: scenarios re-read green in 8.7 s;
  final clean-tree rederive at b07129852 reports 0 of 4 walls to re-read.

## Proof
- Final clean tree b07129852: `rederive.py` every pin matches, 0 of 4 walls STALE; `tip_audit
  --require-tip` 96/97 checks, only lander-owned `suite_green` receipt stale, 0 of 4 walls STALE.
- `verify-static-changed BASE=9c7d2eb36`: 0 python files differ, linters NOT run (docs-only by
  design), 17 + 6 inventory tests passed; `static_delta`: PASS new 0 pre-existing 0.
- `check-sizes-changed BASE=9c7d2eb36`: green vacuous (nothing changed); `check-comments
  --changed`: 0 unmarked; `log-lint`: 0 red, 236 tracked logs.
- `context_map.py --write` then `--check`: green LAST.
- No code or test logic changed; no merge/push.

## Next command
- Commit this STATE/context-map, rerun `context_map.py --check` LAST, report final sha and hand to
  review(`slow-test-timeout-policy-1-pass3`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation
  must land first for the 900 s slow deadline to be the effective bound under verify-changed.
- Land-79 conflicts for the lander (advisory): the 8 files listed above; recompute the intersection
  at merge time (`docs/testing-and-deployment.md` is not one of them).
