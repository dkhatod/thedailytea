# STATE — lane scripts-registry-gate-1

**Status: complete on branch `lane/scripts-registry-gate-1` (no merge, no push).**
Base: origin/land/final5 @ 682f0295c; merged the moved floor origin/land/final5 @ 18fa51fe7 into
the lane (271 floor commits; derived conflicts resolved to the floor then re-derived).
Worktree: /tmp/wt-srg1. Brief: harness-local/agent-workflow/briefs/scripts-registry-gate-1.md.
Worklog: evidence/worklogs/lanes/scripts-registry-gate-1.md.

## What changed
- **`harness/scripts.toml`** (new): the scripts/ register — one row per top-level `scripts/*.py`
  with `role` (docs/harness/MAP.md's set: gate 42 · view 29 · probe 24 · library 97) and `owner`
  (harness 85 · lake 34 · landing 24 · docs 13 · product 12 · composition 11 · sizes 7 · corpus 6),
  the count ratchet `ceiling = 192` over `base_ceiling = 186` with six dated `[[raise]]` rows (one
  slot each for the six top-level scripts the floor merge landed), and the raise door.
- **`scripts/scripts_inventory.py`** (new, 466 lines, role gate, owner harness): registration rule
  (a real root-Makefile recipe line via `harness.core.registry.script_commands`, OR a register row
  with role + owner), phantom/role/owner checks, the ratchet (`count <= ceiling <= base +
  len(raises)`, every raise dated with a why), the derived census (`--write` / `--check` drift)
  and `--gate` (all checks).
- **`scripts/scripts_inventory.json`** (new, generated): role, owner, lines, make targets, selftest
  rows, callers (Makefile/scripts/tests/docs/CI), test file, reachability verdict, last-change
  date for all 192 top-level scripts. Callers come from the tree's owners — `script_commands`,
  `reachable_graph.makefile_recipes`, `reachable_edges.code_edges`, `reachable.inspect`.
- **`scripts/tests/test_scripts_inventory.py`** (new, 225 lines, at budget): the gate — real-tree
  green (17 tests) and scratch-tree reds for unregistered, missing role/owner, phantom row,
  over-ceiling, silent ceiling bump, the dated raise door, add + delete green, `--write` never
  touches the register, `--check` drift vs `--gate`.
- **`scripts/rederive_docs.py`** + **`scripts/tests/test_rederive_docs.py`**: the scripts census is
  an 11th derived pin, run BEFORE the census (the census counts consumer files and the inventory
  names page tools) and after the doc pins; `PATHS` feeds `land_train.DERIVED`, so a train
  resolves a conflict on it mechanically. `rederive.py`, `land_train.py` and `test_rederive.py`
  are at their recorded line budgets and were NOT touched.
- **`evidence/projection/census.py`** (777 lines, its 778 budget lowered): `STATE.md` is not a
  consumer file — every lane rewrites it and `land_train` rewrites it after `rederive`; counting
  it made the census depend on one lane's prose (the train test's census pin went stale on my
  STATE.md).
- **Docs**: `docs/harness/MAP.md` — population paragraph points at the register/census (no rotted
  counts), Naming names the register as role's owner, new **Graduation** section (experiment →
  registered probe → gate → retire; pointer-style per ADR-0196); `scripts/CONTEXT.md` — role/owner
  pointer + the register's gate command; `HOWTO-tooling.md` — "Ten pins" → "Eleven pins" with the
  scripts census named (both copies).

## Findings against the brief (measured, not assumed)
- **State at 682f0295c was 185 top-level `scripts/*.py` / 64,112 lines**, not 182 / 63,543
  (`ls scripts/*.py | wc -l`, `wc -l scripts/*.py`). After the lane and the floor merge:
  **192 files / 65,436 lines** (191 modules + the package marker; EXPECTED 191).
- **Zero-caller deletions: none.** `scripts/reachable.py` already holds orphan = 0 (192 top-level
  scripts included: live 339 · manual 9 · one-shot 1 · orphan 0), and the precise sweep (AST
  import/argv edges, literal `scripts/<name>.py` citations in docs/CI/Makefile, selftest rows)
  finds 0 scripts with no caller of any kind. The brief's literal filter (no make target, no
  selftest row, no test, no doc/brief mention) selected 5 at the base — `base_refusal`,
  `concept_scan`, `explain_discovery_pages`, `owns_index`, `reds_report` — and every one is
  imported by live gate scripts, so deleting any breaks an importer; all 5 are `role = "library"`.
  36 top-level scripts have no make/test/doc/CI caller and all 36 are imported or invoked by
  another script (callers.scripts non-empty in the census).
- **Role subdirs NOT moved**: `repo-scaffolding-2-renames` has not landed (no `scripts/gates/`,
  `scripts/views/`); paths stay flat and the role lives in the register row.
- **`rederive.py` / `land_train.py` / `test_rederive.py` sit at their exact line budgets**
  (214/681/121), so the new pin lives in `rederive_docs.py` and its `PATHS` already feeds
  `land_train.DERIVED`.
- **Floor merge took six raise rows**: `check_perf`, `check_perf_rules`, `explain_non_gates_probes`,
  `explain_provenance_perf`, `sabotage_catalogue_perf`, `vulture_ratchet` landed on final5 while
  the register was in review; each has a row and a dated `[[raise]]` (ceiling 186 -> 192).
- **Pre-existing red on the floor (not this lane):**
  `harness/tests/test_product_facts.py::test_the_product_fact_count_only_falls` — pinned
  harness/core 48 vs measured 47, reproduced at 18fa51fe7 in a detached worktree (floor commit
  e1f84d3a4 touched harness/core without lowering the pin). Left alone; it reds `make verify-docs`
  on the floor too.

## Numbers
- Top-level scripts: 185 -> **192** (186 before the floor merge: +466 lines new script; 65,436
  lines now); deletions 0 files / 0 lines.
- Registered under the new rule: 69/185 = 37.3% at the base (make-verb scripts only; no register
  existed) -> **192/192 = 100%** with role + owner. Make verbs: 71 of 192 (37.0%).
- Ratchet: `base_ceiling = 186`, `ceiling = 192`, six `[[raise]]` rows (dated 2026-12-17).
- Zero-caller: 0; reachable orphan 0 -> 0; manual 9, one-shot 1 unchanged.
- Gate mutations on the real tree (merged population): new unregistered script -> `--gate` rc 1
  naming it plus ceiling and drift; its row added -> registration passes, ceiling red (193 > 192)
  + drift, rc 1; delete file + row -> rc 0 green, 17 tests pass.

## Checks at the final tree
- Owning tests: `scripts/tests/test_scripts_inventory.py` 17 passed; gate run
  `scripts_inventory.py --gate` exit 0 (192 top-level, all registered, ceiling holds, inventory
  current); with `test_rederive_docs.py test_projection_census.py test_reachable.py
  test_agent_context_layers.py test_blind_inventory.py test_scripts_package.py
  test_explain_targets.py`: 89 passed.
- `make verify-changed BASE=18fa51fe7` equivalent: `verify_changed.py --base 18fa51fe7` GREEN —
  static 10.4 s, tests 153.4 s (14 of 886 test files selected), **143 passed, 1 skipped, 0 failed**;
  lake receipt not folded (duckdb lock held by another process on the machine).
- `check_sizes.py --changed 18fa51fe7`: rc 0 — 7 files checked, **0 over budget**, 1 over ceiling
  named debt (`evidence/projection/census.py` 777/700 at its recorded budget, lower than the
  floor's 778).
- `static_delta.py --base 18fa51fe7`: PASS — new 0, pre-existing 0.
- Seam `harness.py check --fail-on-seam --base 18fa51fe7`: rc 0, "no seam touches detected".
- Doc gates: `check_doc_citations.py`, `adr_index.py --check`, `harness_docs.py`, `vocab.py`,
  `check_doc_freshness.py`, `check_doc_headings.py` all exit 0.
- `pytest harness/tests -q`: **1114 passed, 1 skipped, 1 failed** — the failure is the pre-existing
  product-fact pin red reproduced on the floor (above).
- `rederive.py` at the final clean commit: every pin matches this tree (census 100 in universe,
  EXPECTED 191, reachable live 339, inventory current, report page unchanged, 0 of 4 walls stale).
- `tip_audit.py` / `--require-tip`: 81/82 checks pass, the only RED is the lander's suite receipt
  (`evidence/suite_green.json`, stale by design until the lander runs `make land-suite`); 0 of 4
  walls STALE — sabotage 59/59, parameter-proofs 17/17, scenarios 49, parity 76 re-read green at
  this branch (sabotage/proofs/scenarios at 06d82fbbc).
- `log-lint`: this lane's `scripts-registry-gate-1.md` clean (the floor's 27 pre-existing reds
  unchanged).
- Never run: `make land-suite`, `make verify-fast`, `make verify-full`; no merge, no push.

## Next command
Lander: review, merge, `make land-suite` at the merge tree for the suite receipt, then
`make rederive` for the stamps at that tree.
