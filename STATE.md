# STATE — lane `harness-router-no-card` (worktree /tmp/wt-hrnc, branch off `origin/land/final5` = `8abaa7ce6`)

**What is done:** the generated toolbelt card is deleted (`scripts/toolbelt_card.py`,
`scripts/tests/test_toolbelt_card.py`, `make card`, `CARD_CHECK` in 4 Makefile sites, the
`TOOLBELT-CARD` block in `docs/harness/HEAD.md`, the `question`/`call` fields and `card` row in
`explain_provenance.py`, `card` non-gate in `explain_non_gates.py`, `card` selftest/parameter-proof
rows, the sabotage card-currency entry, the trial tool entry, and every doc claim); `make help` is a
static six-line door; `docs/harness/README.md` routes test value. Census (94 universe / 86 orphans /
22 views), reachable pins, scripts EXPECTED, explain 110-target counts, view.py budgets, tip-audit
64-check baseline and the projection doc are re-derived and pinned.
Worklog: `evidence/worklogs/lanes/harness-router-no-card.md`.

**Last checks:** `static_delta --base 8abaa7ce6` PASS (0 new), `check_sizes --changed 8abaa7ce6`
0 over budget / 1 named debt, `make harness-docs` exit 0 (3694 B README), owning tests green
(tool_inventory, explain*, static_argv_parity, reader_floor, parameter_proofs, projection_census,
view, selftest, trial_report, check_examples, reachable/rederive), all four walls green at
`aba969499`, `make tip-audit ARGS=--require-tip` 63/64 — only the lander's `evidence/suite_green.json`
receipt is stale (`make land-suite` re-signs it, not run in-lane).

**Next command (at the FINAL commit after the worklog commit):** `uv run python scripts/rederive.py`
re-reads the one wall staled by `docs/projection-layer-design.md` (parameter-proofs, ~56 s), commit
`scripts/tip_stamps.json`, then `make tip-audit ARGS=--require-tip`. No merge, no push.

**Open question:** none for the owner. `make verify-changed` cannot scope a deletion — its only
fallback is `make verify-fast`, which HEAD forbids in a lane; the lander should run `make land-suite`
and then `make land-check`.
