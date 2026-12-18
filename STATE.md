# STATE — lane `scripts-registry-gate-1-pass2`

**Status: complete on branch `lane/scripts-registry-gate-1-pass2` (no merge, no push).**
Pass-2 of `lane/scripts-registry-gate-1` (review verdict 0 blockers at `10564075f`), merged onto the
moved floor `origin/land/final5` @ `dc03238a2`. Worktree: `/tmp/wt-srg1p2`.
Brief: `harness-local/agent-workflow/briefs/scripts-registry-gate-1-pass2.md`.
Worklog: `evidence/worklogs/lanes/scripts-registry-gate-1-pass2.md`.

## Merge of `dc03238a2` (9 conflicts)
- **Derived, resolved `--ours` then re-derived:** `docs/concepts.md`,
  `docs/projection-layer-design.md`, `evidence/projection/census.json`,
  `scripts/tests/test_check_sizes_write_tree.py`, `scripts/tip_stamps.json`.
  The hand-written §4 `index` Reads cell in the projection doc was updated to
  `scripts/concepts.json` to match the floor's census groups (the test guards it; quotes keep the
  cell by hand).
- **`evidence/projection/census.py`:** floor's `if f in (...STATE.md...)` form (semantically
  identical to the lane's `skip` tuple), then restored the lane's 5-line `skip` block so the file
  is **777** lines at its recorded budget 777 (the floor form was 778 against the lowered budget).
- **`scripts/rederive_docs.py`:** floor's `CONCEPTS_JSON` path row + the lane's scripts-inventory
  step before the census (`PRE = STEPS[:4]` still holds); trimmed the docstring 2 lines to
  **112/112**.
- **`scripts/tests/test_rederive_docs.py`:** budget 160; `_writer`'s `codes =` concatenation
  became two f-strings → **156/156** (size_pins lowered the row).
- **`docs/harness/HOWTO-tooling.md`:** floor's `scripts/concepts.json` wording + the lane's
  `scripts/scripts_inventory.json` pin, in both copies; the order sentence (both copies) now names
  the scripts census step. The `howto-tooling-duplicate-1` lane owns the duplicate-page merge.
- **`scripts/CONTEXT.md`:** floor's trims + the register gate sentence, the `reachable.py --check`
  pin and the `harness/scripts.toml` role/owner bullet.
- No conflict in `harness/scripts.toml` / `scripts_inventory.json`.

## Followups closed
1. **Ratchet loophole:** `scripts_inventory.OPENING_CEILING = 186` pins `base_ceiling`;
   `ratchet_problems` reds `base > OPENING_CEILING` ("base_ceiling 193 exceeds pinned cap 186"),
   register comment points at the pin, new test
   `test_a_rebased_opening_ceiling_is_red_even_when_ceiling_moves_with_it` (asserts the constant
   and a 187/188 + one raise tree red). Mutation: removing the check reds the test (1 failed),
   restoring it gives 18 passed. Real register base 193 + ceiling 193 → `--gate` rc 1.
2. **MAP Graduation bullet:** now says `explain_gates.py` catalogues gates by make target or CI
   step (never by script file) and a gate with no verb (`scripts_inventory.py`) is reached through
   its test and row; pointer style kept.
3. **HOWTO ordering sentence:** both copies name the scripts census step before `census`.

## Checks (measured at 756b2e81b and re-run at cf0ffba14; this STATE commit moves no code or pin)
- `scripts_inventory.py --gate` rc 0: 192 top-level, all registered, ceiling holds, inventory
  current; register `base_ceiling 186`, `ceiling 192`, **6** dated `[[raise]]` rows (2026-12-17).
- `scripts/tests/test_scripts_inventory.py`: **18 passed** (17 + the new base-pin test) + siblings
  `test_rederive_docs test_projection_census test_reachable test_agent_context_layers
  test_blind_inventory test_scripts_package test_explain_targets` all green.
- `test_land_train_derived_docs.py`: 19 passed.
- `rederive.py` exit 0 at cf0ffba14 — every pin matches this tree, `walls-refresh: 0 of 4
  wall(s) to re-read` (sabotage was re-read once at d91568a7b after the worklog landed: 59/59 guards
  bit; report page unchanged).
- `check_sizes.py --changed dc03238a2`: rc 0 — 7 files checked, **0 over budget**, 1 over ceiling
  named debt (`evidence/projection/census.py` 777/700 at its 777 budget).
- `verify-static-changed BASE=dc03238a2`: green for 7 files.
- `static_delta.py --base dc03238a2`: PASS — new 0, pre-existing 0.
- Seam `harness.py check --fail-on-seam --base dc03238a2`: rc 0, no seam touches.
- `tip_audit.py --require-tip`: 81/82 — 0/4 walls STALE, tree clean; sole red is
  `evidence/suite_green.json` stale (the lander's `make land-suite` at landing).
- Doc gates: `check_doc_citations`, `adr_index --check`, `harness_docs`, `vocab`,
  `check_doc_freshness`, `check_doc_headings` all rc 0.

**Next command:** re-review of `lane/scripts-registry-gate-1-pass2` (brief:
`briefs/review-scripts-registry-gate-1-pass2.md`). Nothing is half-done.

**Open question for the lander:** the `howto-tooling-duplicate-1` lane (`8c13c9860`, review
pending) removes the duplicated HOWTO blocks; both copies here carry the same pin and order text so
the resolutions match whichever lands first.
