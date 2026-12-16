# Lane scripts-roles — state

Branch lane/scripts-roles rebased on origin/land/final5 = 3fa1113ef. Pilot done: engine A/B rig moved to scripts/probes/ (6 files: 5 py + html); EXPECTED follows the tree (172 base − 5 moved probes + 1 new check_sizes_paths.py = 168; re-derived after rebase).
Pass 2: dead budget keys refused by check_sizes_paths.py (recorded key with no file fails; moved key never falls back to the ceiling), projection doc `why` synced, census/doc/EXPECTED/reachable/report/stamps re-derived at the final tree.
Next command: `make tip-audit ARGS=--require-tip && make verify-changed BASE=origin/land/final5`.
Open question: whether scripts/gates/ move should precede a size_budgets key rename helper.
