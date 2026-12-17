# STATE — lane agent-docs-1 (additive context/docs instruments) — DONE, land-ready

Base = `origin/land/final5` @ `34d5c55b4557df52eb4b817b006cf636f2eb0067`; worktree `/tmp/wt-ad1`;
branch `lane/agent-docs-1`; worklog `evidence/worklogs/lanes/agent-docs-1.md`. No merge, no push.

## What shipped (all additive; no Makefile/docs-hot/AGENTS edits)

- `scripts/check_read_cut.py` + `scripts/tests/test_check_read_cut.py` +
  `evidence/read-cut-baseline.json` (101 pinned offenders of 114 pages over 8 KB in scope 345).
- `scripts/context_map.py` + `scripts/tests/test_context_map.py` + `evidence/context-map.json`
  (505 docs, 386 internal links, 362 orphans, 166 of 232 ADR records orphaned, 0 ADR index links).
- `scripts/docs_dupes.py` + `scripts/tests/test_docs_dupes.py` +
  `evidence/docs-dupes-baseline.json` (8 rules, 79 restatements in 152 docs, avg 9.9; shingles
  2.2 %).
- `scripts/context_budget.py` + `scripts/tests/test_context_budget.py` +
  `evidence/context-budget.json` (always-read 21,320 B = 2.6× 8,192; T1/T2/T3 minimal 72,151 /
  52,355 / 54,785 B; scoreboard incl. 14 verified / 491 unverified and the two named gates 0 / 0;
  `--check` is red by design with 7 budget violations on this tree — not wired to a gate yet).
- 64 owning tests, red-first (`3131d07a5` red → `e06d4837e` green); 12/12 hand mutations bitten.
- `docs/projection-layer-design.md` §6 re-quoted only where the census moved: 25 `--json` flags
  (was 21) and consumer totals 86 + 85 + 91 + 45 = 307; `context_map.index` drops edge `why`
  prose; census/EXPECTED(177)/reachable(309) re-derived; sabotage wall re-read green (47/47 BITE);
  tip_stamps committed at `25727a20d`.

## Verified at the final tree

- `make verify-changed BASE=34d5c55b4…`: green, 7 selected test files, static 11.6 s + tests
  101.6 s.
- `check_sizes --changed`: 9 files, 0 over budget / 0 over ceiling; `static_delta --base`: 0
  introduced / 0 pre-existing; seam check: no seam touches; `rederive.py`: every pin matches (0
  walls stale).
- Script checks: `check_read_cut --check`, `docs_dupes --check`, `context_map --check`,
  `context_budget --check-evidence` all exit 0; `context_budget --check` exits 1 (7 expected
  budget violations). `harness_docs.py` and `concepts.py --check` exit 0.
- `tip-audit --require-tip`: 69/70, sole red is the suite receipt (lander's; this lane never runs
  land-suite). `make log-lint`: this worklog passes; the tree's 36 pre-existing red tracked logs
  are other lanes' (the gate is red at base).

## Handoff (hot files not touched)

1. Wire later, one commit: `make where PATH=…` → `scripts/context_map.py PATH`, and add
   `context_budget --check` / `docs_dupes --check` / `check_read_cut --check` to `verify-docs` or
   `verify-static` once the owner accepts the budget violations as debt (7) and the ratchet
   baselines as the floor; add explain rows/selftest registration with the Makefile targets.
   `blind_inventory` needs nothing: the tests import the scripts statically.
2. After-queue `agent-docs-2`: trim `AGENTS.md` to <=4 KB and `docs/README.md` to <=6 KB; add the
   two missing task rows (change a composition stage; add a review gate); shave the 101 read-cut
   offenders in baseline order (biggest: `docs/concepts.md` 180,195 B, `docs/curated-edition-design.md`
   103,435 B, `docs/composition-engine-gaps.md` 87,478 B, `docs/testing-visibility.md` 87,258 B);
   start cutting the 362 orphan docs / ADR index links; the ~3 KB of pocket lint in `STATE.md`
   (this page) is rewritten by each lane and is not corridor law.
