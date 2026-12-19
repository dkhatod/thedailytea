# STATE.md — lane/recon-verbs-debloat-1-pass2

Final state (pass 2 on `5c9380315`; awaiting the last rederive + checks + report):

- Blocker closed: `evidence/adoption-sample/README.md` now prints `make adoption` (the recipe exits
  0 against the sample); `scripts/tests/test_adoption.py` pins the README command and forbids
  `make lake` from returning.
- `make owns` and `make measure` restored: the pass-1 retirement rule was not met (1/229 floor
  lane log each, `not_used`; 0 guarded receipts ever; `make search` 1/229, `make concepts` 8/229
  and neither answers the owns/measure question). `make find` and `make lake` stay retired (rule
  met: 218 §10 rows 110/73/31/4; adoption runs in every selftest and in 15 floor lane logs).
- Docs: STUDIES.md:40 retired label; WORKLOG §10 + HOWTO-report say what `KIT` is (`explain`,
  `cost`, `verdict`, `lanes`); TOOLBELT applied paragraph honest; projection doc + census
  re-derived (104 modules) so the `measure.py`/`owns.py` rows in `census_classes.py` are correct
  again.
- Pass-1 worklog §3/§4/§8/§10 amended (vocab 51 admitted absent at the pass-1 tip -> 47 now;
  log-lint 218 enforced §10 / LOG 220; make find rows 110/73/31/4).
- Next: `context_map.py --write` LAST, `rederive.py`, `walls-refresh` (sabotage had 3 baseline
  reds from the stale context-map), `tip-audit --require-tip`, `verify-changed BASE=8b4a44baa`.
- Last thing that worked: rederive green (census 104, quotes, EXPECTED 208, reachable 358),
  parameter-proofs 17/17, scenarios 49, parity 77.
