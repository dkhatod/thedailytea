# STATE.md — lane/recon-verbs-debloat-1

Final state (awaiting the last rederive + verify-changed + report):

- Retired: `make find`, `make owns`, `make measure` (targets, scripts, tests, docs, explain rows,
  selftest rows), and the `make lake` alias. Targets 117 → 113; scripts 209 → 205; ceiling 205.
- `harness/devx/worklog_lint.py`: §10 needs one row per tool considered or `none needed: <why>`
  (no mandatory kit rows; KIT is the four verbs).
- Fresh-clone recipe: `docs/harness/HOWTO-tooling.md` (doc only).
- Triage of the 31-row deletion queue is in the worklog (§5, §6).
- Next: `uv run python scripts/rederive.py` at this tip, commit the derived pins, then
  `make verify-changed BASE=8b4a44baa` and `make log-lint`.
- Last thing that worked: rederive green (sabotage 69/69, parameter-proofs 16/16, scenarios 49,
  parity 77 passed), worklog_lint 0 red, vocab 0 red.
