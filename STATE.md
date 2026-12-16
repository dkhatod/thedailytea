# STATE — lane/vulture-ratchet-in-land

**Base:** `origin/land/final5` @ `8c4d8e04f` · **Worktree:** `/tmp/wt-vrl` · **Branch:**
`lane/vulture-ratchet-in-land` · **Tip:** `d8d20298f` (+ this STATE commit).

**What exists:** `scripts/vulture_ratchet.py` (one owner of the vulture @60 baseline ratchet:
exit 0 green / 1 new findings + triage hint / 2 NOT MEASURED; vulture rc 3 = findings; removals
are notices), `scripts/tests/test_vulture_ratchet.py` (8 tests), nightly `vulture-triage` step
one line calling the script (heredoc deleted), land path: `verify-static` whole-tree + scoped
when FILES touch `backend/app`, `verify-static-changed` via `VULTURE_RATCHET_SCOPED` when the diff
touches `backend/app` (skipped message otherwise); `scripts/explain_gates.py`, `scripts/view.py`
(census full_budget_bytes 18372), `scripts/explain_shape_steps.py` step rule, `harness/selftest.toml`
excluded row, `evidence/projection/census.py` CLASSES row (929 lines held), three docs + census
doc numbers + `reachable_pins.json` live 296.

**Next command:** none for this lane — `make tip-audit ARGS=--require-tip` is 65/65, 0 STALE, tree
clean; `rederive.py` reports every pin matches at `d8d20298f`; `make verify-static-changed
BASE=8c4d8e04f` green. `make verify-changed BASE=8c4d8e04f` static stage green; its suite half
falls back to the whole suite because `evidence/projection/census.py` has no static importer
(`--plan` names it), which the lane rule forbids starting — the attributable tests were run
directly (264 passed + census 10 passed).

**Last thing that worked:** red-first probe — appended unused def to `backend/app/api/errors.py`
→ script exit 1 and `verify-static-changed` red on `NEW …`; restored → 482 current, 0 new, 0
removed, green. Baseline stays data: 497 lines = 15 header + 482 findings, in sync.
