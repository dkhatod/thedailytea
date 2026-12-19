# STATE — lane/slow-test-timeout-policy-1-pass3

## Done
- Docs-only pass3 on `9c7d2eb36`: STATE land-79 conflict list replaced by the real 8-file overlap —
  `STATE.md`, `docs/decisions.md`, `docs/harness/LANDING.md`, `docs/testing-visibility.md`,
  `evidence/context-map.json`, `scripts/sabotage_catalogue_gates.py`, `scripts/scripts_inventory.json`,
  `scripts/tip_stamps.json`. `docs/testing-and-deployment.md` is changed by none of the ten land-79
  lanes; `verify_changed.py`/`land_check.py`/`land_rows.py` are untouched here and not conflicts.
- Pass2 worklog header corrected from the lane diff: `Files touched` adds `scripts/tip_stamps.json`;
  `Tip at end` is `9c7d2eb36`.
- `docs/harness/LANDING.md`: land-79's `verify_changed` `TIMEOUT=<cap - static - 30>` is
  ~1137–1170 s (33 s CI static measured in `ci-land-78-reds-1` → ~1137 s; `1200 − 30` ceiling =
  1170 s). Ordering unchanged: land-79 first, then rederive.

## Proof
- `make verify-static-changed BASE=9c7d2eb36`: 0 python files differ from `9c7d2eb36`, linters NOT
  run (docs-only by design); 17 + 6 inventory tests passed.
- `make verify-static-delta BASE=9c7d2eb36`: PASS, new 0, pre-existing 0.
- `make check-sizes-changed BASE=9c7d2eb36`: green vacuous (docs-only, nothing changed).
- `make check-comments ARGS=--changed`: 0 unmarked comments added.
- `make log-lint`: 0 red (tracked logs enforced).
- `uv run python scripts/context_map.py --write` then `--check`: green LAST.
- `uv run python scripts/rederive.py`: every pin matches, 0 of 4 walls STALE (clean tree).
- `uv run python scripts/tip_audit.py --require-tip`: 96/97 checks, only lander-owned
  `suite_green` receipt stale, 0 of 4 walls STALE.
- No code or test logic changed; no merge/push.

## Next command
- Commit this STATE/worklog and context-map, rerun `context_map.py --check` LAST, report final sha
  and hand to review(`slow-test-timeout-policy-1-pass3`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation
  must land first for the 900 s slow deadline to be the effective bound under verify-changed.
- Land-79 conflicts for the lander (advisory): the 8 files listed above; recompute the intersection
  at merge time (`docs/testing-and-deployment.md` is not one of them).
