# Worklog — lane/scripts-roles (pilot: scripts/probes/)

Started 4faad4ca5 (`origin/land/final5`). Branch `lane/scripts-roles`. Worktree
`/Users/dkat/Documents/cs/tea-pgstack-scripts-roles`.

## Where we started
- Census (evidence/projection/census.py): 86 orphans = 23 view / 27 one-off / 36 different; 168 top-level
  `scripts/*.py` (169 with `__init__.py`). 76 of the 168 are in `CLASSES` (the 86 minus 10 harness/evidence/edition_reel).
- MAP.md has NOT landed on `origin/land/final5` (it lives on local `lane/org-map`); used its brief's standard:
  layers harness/scripts/Makefile, roles gate/view/probe/library/registry/generated, decision rule.

## Inventory (168 top-level scripts, role by MAP rule; entry detected by `if __name__` / `def main`)
- gate 31 (exit is verdict; check_*, law_check, harness_docs, instruments, vocab, adr_index, landing/verify runners
  verify_changed, verify_stages, land_gate, quick, verdict, static_delta, test_value, test_taxonomy, tests_cmd, ops,
  tip_audit, sabotage, known_reds, pytest_counts, repo_search)
- view 20 (census `view` class: adoption, concepts, config_explain, denominator, escapes, facts, knob_proofs, lanes,
  life, reachable, reds, report, reviews, test_health, test_taxonomy_report, toolbelt_card, trial_report, upkeep,
  verdict_answer, view)
- view-query 12 (one-off parameterised reads / aliases: claim_kit, cost, impact, measure, owns, piped, static_changed,
  verify_commit, verify_tally, evidence, explain, e2e_observation_class)
- probe 15 (research/rig, non-gate: arm_trace, cover, defect_replay, engine_ab, flake_hunt, judge, mem_profile,
  mutation_probe, page_end, reap, run_drills, showcase_png, page_png, corpus_measure, measure_printed)
- writer 17 (re-derives/generates: export_faces, export_tokens, fetch_core_models, fetch_models, gen_font_metrics,
  gen_page_roles, gen_schema_doc, instance_curated_fonts, migrate, pr_stack, quarantine, rederive, refetch_predating,
  setup, tip_stamps, page_hashes, seam_impact)
- library 73 (no argv; imported only. Includes 4 engine_ab helpers moved in the pilot, explain_* tables, lanes_*,
  mutation_*, reachable_*, verdict_* helpers, and quick_affected which has a main() but no target.)
- Ambiguous named: brief_check (verdict-like exit on premises, declared non-gate), sabotage (gate wall vs probe
  report), known_reds (may-only-shrink gate over scripts/tests), evidence (CLI echo with a make verb), page_png
  (helper + runnable render tool), quick_affected (main() but imported helper).
- Callers: 71 scripts named directly in Makefile recipes (109 targets); 60 in selftest.toml (entries/instruments);
  CI workflows name ~7 directly / via make; tests import nearly every gate module.

## Target layout (points at MAP.md; no second doctrine)
- scripts/gates/     31 gates + gate runners (verify_changed, verify_stages, land_gate, quick, verdict, static_delta,
                     test_value, test_taxonomy, tests_cmd, ops). ~35 files.
- scripts/views/     20 named views minus view.py (stays top-level) + 12 view-queries; later fold 12 of §4's 13
                     groups into `scripts/view.py` VIEWS (one read verb), leaving argument queries as scripts/views/.
- scripts/probes/    15 probes (composition A/B rig moved in pilot; flake/mutation/replay/rigs join).
- scripts/ops/       17 writers (gen_*/export_*/fetch_*/rederive/migrate/quarantine/pr_stack/setup/tip_stamps).
- top-level stays: the four agent verbs' scripts (view.py, verify_changed.py, explain.py, quick.py/land_check.py when
  landed), lanes.py/config_explain.py (verbs), registry data (size_budgets.json, reachable_pins.json, stack_rules.json,
  explain_gates.py tables), shell wrappers (memguard.sh, setup.sh, docker-smoke.sh), rederive.py (command cited in
  briefs), and ~73 libraries until a harness/core extraction lane.

## Pilot: probes role group — composition A/B rig
Moved (git mv, 6 files): scripts/engine_ab{,_compose,_index,_page,_space}.py + engine_ab_page.html -> scripts/probes/.
Fixes: HERE/ROOT sys.path block in 4 moved modules; probes path in cover.py, plan_reader.py, 4 tests (folded to 2-line
loop to stay in budget); Makefile recipe; selftest.toml registered row; pyrefly_suppressions.toml; census CLASSES key
(+ why shortened to fit 100 cols without growing census.py's 929/929 budget); EXPECTED 168->163; harness.toml
`visibility.path_roots` gains `scripts/probes/` (+ pin in test_visibility_impact.py) so reachability/impact resolve
bare probe imports; docs citations in 4 docs + concepts.md 5 rows; §3 table path + line counts (engine_ab 641,
cover 205); report page rederived; 4 walls refreshed at 6f507c923.

## Proofs (exit codes)
- Red-before (origin/land/final5 + updated tests copied in): 2 failed, 29 passed — test_script_cli_imports
  (EXPECTED 163 != 168) and test_engine_ab (probes/engine_ab_page.html absent).
- Green-after: test_script_cli_imports + test_engine_ab + test_engine_ab_space = 31 passed.
- Engine/census/reachable/citations/rederive: 38 passed (test_projection_census 10, reachable+cli+rederive 28).
- Parity trio 76: test_static_argv_parity + test_selftest + test_primitive_duplication = 76 passed.
- make walls-refresh: exit 0 (sabotage, knob-proofs, scenarios, parity recorded at 6f507c923).
- make tip-audit ARGS=--require-tip: exit 0 (all walls ok at 6f507c923).
- ruff check . : 0 errors; ruff format --check . : 2338 formatted; pyrefly check . : 0 errors (1159 suppressed).
- check_sizes.py --changed origin/land/final5: 28 files, 0 over budget, 1 over ceiling (census.py 929 recorded debt).
- make view ARGS=census: exit 0 (45 gates, 108 targets).
- make verify-changed BASE=4faad4ca5: started, exceeded a 300 s tool timeout (no red observed before kill; not cited green).
- make land-check: target not landed on origin/land/final5 (only land-gate exists).

## Dead ends / price
- A repo-wide `grep -rl` (not `git grep`) over node_modules/venv timed out after 600 s once; git grep is the only
  search tool for this tree in a lane.

## Next lanes, in order
1. sizes/registry: move size_budgets.json keys + selftest rows for scripts/gates/ (largest mechanical cost) after adding
   a rename helper or making budgets path-prefix aware.
2. scripts/views/ move (31 files) then the VIEWS folding lane (§4 13 groups -> one read verb), one group at a time.
3. scripts/ops/ (17 writers) and scripts/probes/ remaining 14.
4. Extract the 73 libraries: keep harness/core for shared primitives; scripts/ keeps programs only.
5. Make path_roots follow subdirs from harness.toml without a second list; update MAP.md naming with landed paths.

## Pass 2 (rebased on origin/land/final5 680047901)
- Rebased 5 commits onto 680047901 (pin conflicts census/report/tip_stamps/EXPECTED/reachable re-derived at the merged tree;
  EXPECTED 171 -> 166 after the probes move, then 167 with check_sizes_paths.py).
- Dead budget key refusal: `scripts/check_sizes_paths.py` holds `write_targets`, `names_of` and
  `refuse_dead_budget_keys` (split out because check_sizes 446/446, guard 88/88, write 65/65 had no room);
  a recorded budget key naming no file now exits non-zero naming the key instead of handing the moved path the 700
  ceiling. Test in `scripts/tests/test_check_sizes_write.py` (dry-run test split to
  `test_check_sizes_write_tree.py` at 165/165; PINNED_ROWS_50/WRITTEN_50 re-pinned).
- Census: re-derived at the final tree (records needles unchanged — counting worklogs is honest; census.py 929/929 left
  untouched and the re-derive is the last commit); §6 consumer rows updated (explain 83, tip-audit 48, sum 256);
  `docs/projection-layer-design.md` §3 engine_ab `why` synced to "shoots both editions".

## Landing (land queue 51, rebased onto land/final5 3fa1113ef)
- Rebased 6 commits onto `3fa1113ef`; conflicts resolved: `scripts/probes/engine_ab.py` (kept the
  parameter rename + probes path + short day for the 100-col line), `test_script_cli_imports.py`
  (`EXPECTED` 172 − 5 probes + `check_sizes_paths.py` = **168**), `STATE.md`, generated
  `census.json` / `docs/projection-layer-design.md` §6 / `tip_stamps.json` (re-derived at the
  merged tree).
- Found a pre-existing red on the base `3fa1113ef` (reproduced in a detached worktree):
  `test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget` failed on 11 stale recorded
  budgets (room.py 631→630, test_config.py 330→329, test_curated_edition_shape.py 711→710,
  test_curated_faces.py 333→331, test_curated_facts_predates.py 170→169,
  test_curated_page_compositions.py 298→297, tdt_test_visibility/schema.py 292→291,
  test_parameter_guards.py 67→66, test_visibility_report_stability.py 433→432,
  test_visibility_reports.py 1051→1050, tip_inputs.py 298→295). Recorded those 11 shrinks with
  `check_sizes.py --write <paths>`; re-pinned `PINNED_ROWS_50` / `PINNED_WRITTEN_50` to the merged
  tree (recorded `f5a7ab00…`, written `905bd073…`).
- Census at the merged tree: explain 83/40/11/20/12, tip-audit 52/24/3/10/15, sum 260; reachable
  pin live 294 → **295** (new `scripts/check_sizes_paths.py`); EXPECTED **168**.
- Walls re-read and signed at the rebased tip; `make tip-audit ARGS=--require-tip` green.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T11:55:25-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "green at the rebased tip"}
```
