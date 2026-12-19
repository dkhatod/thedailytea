# STATE — lane/pr-base-floor-compare-1-pass2

## Lane, base and next command
- Branch `lane/pr-base-floor-compare-1-pass2`, worktree `/tmp/wt-pbfc1p2`, base
  `lane/pr-base-floor-compare-1` (reviewed at `a3aed8a5e`; branch tip already carried pass-1
  followup commits through `57d354d83`). Gate base for this lane: `746ebe584` (floor).
- **Next command (reviewer):** `uv run --offline pytest -q scripts/tests/test_scripts_inventory.py
  scripts/tests/test_land_floor.py harness/tests/test_verify_jobs_floor.py
  harness/tests/test_verify_jobs.py harness/tests/test_ci_names_the_size_gate.py` and
  `uv run python scripts/context_map.py --check`; then `make verify-changed BASE=746ebe584`.
- **Next command (lander):** push, write `reviews/pr-base-floor-compare-1-pass2.json`, land in
  land-79; run `make land-suite` at the landed tip to replace the lander-owned suite receipt
  (the only expected tip-audit red here).

## Done — pass 2 (closing the three blockers from reviews/pr-base-floor-compare-1.json)
1. **Registered `scripts/land_floor.py` and raised the ceiling:** `harness/scripts.toml` row
   beside `land_check`: `land_floor = { role = "library", owner = "landing" }` (a small helper
   feeding the landing floor gate, matching the landing-helper convention: `land_rows`,
   `land_suite_config`, `base_refusal`, `tip_signal`), dated `[[raise]]` 2026-12-18 and
   `ceiling` 210 -> 211; `scripts/scripts_inventory.json` re-derived (211 top-level scripts).
   `pytest -q scripts/tests/test_scripts_inventory.py`: **18 passed in 5.24 s** (was 2 failed).
2. **Context map written LAST:** `evidence/context-map.json` regenerated after the final
   worklog/STATE/doc edits; `context_map.py --check` green; `verify-static-changed
   BASE=746ebe584` green.
3. **Walls fresh at this tip:** refreshed detached after the final input-moving commit (only
   `scripts/tip_stamps.json` committed); `tip_stamps.py --signal` 4/4 current;
   `tip-audit --require-tip` green except the lander-owned `evidence/suite_green.json`
   receipt (0/4 walls STALE).

## Done — followups
- Real STATE.md (this file); pass-1 worklog gains the independent-review local-proof numbers.
- `floor()` edge tests in `scripts/tests/test_land_floor.py`: merge-head picks the receipt
  ancestor (the walk is now `git log --topo-order head^@` — every strict ancestor, including a
  merge head's second parent; red before, green after), shallow depth-1 clone falls back to the PR
  base, and a git log error (bad ref) falls back like no receipt. `docs/harness/LANDING.md`
  documents the walk and both fallbacks.
- Parity guard (comment-pins-rebaseline-1 review): `_FLOOR_CALL` in
  `scripts/tests/test_static_argv_parity.py` matches the floor verb inline or in a `run: |` block
  body; red-first 2 failed / 75 passed in 12.64 s -> parity trio 77 passed in 10.70 s.
- Pass 1 (`lane/pr-base-floor-compare-1`): `scripts/land_floor.py` owns the PR landing floor
  base; verify.yml floor step, tests in `scripts/tests/test_land_floor.py` and
  `harness/tests/test_verify_jobs_floor.py`; floor at this tree 8b4a44baa, base 746ebe584.

## Proof
- `pytest -q` the five check files: **38 passed in 8.15 s**.
- Parity trio (`test_static_argv_parity.py`, `test_selftest.py`, `test_primitive_duplication.py`):
  **77 passed in 10.70 s** (was 2 failed, 75 passed in 12.64 s before the floor-step guard fix).
- `scripts/rederive.py`: every pin matches this tree (EXPECTED 210 scripts/*.py, reachable
  live 360 / manual 8 / one-shot 1 / orphan 0, census 104 in universe).
- **Local proof gap (recorded honestly, not reproduced):** the reviewer measured
  `make verify-changed --base 8b4a44baa` at `746ebe584` as static green in **13.6 s**, selection
  **262 of 883 test file(s) / 2,923 tests**, 0 unmarked comments, but its tests stage hit
  **Error 124 at 603.1 s under concurrent load** (exit 2 NOT MEASURED). Pass-1 also could not finish
  it: 4000 MB memguard kill at 549 s (exit 137) and a SIGTERM at 66.6 s (Error 143). No one has seen
  the 2,923 selected tests finish green on this machine; CI's `land-suite` owns that proof.
- Final `make verify-changed BASE=746ebe584` at `36f74664d`: **green**, 59 passed / 0 failed /
  0 skipped, static 19.9 s + tests 38.5 s = **61.2 s**, selected **7 of 885** test files (6 changed
  test files run themselves), shadow selection 111 nodeids, selection id
  `sel-20261219T040530-337ed15c`, wall-signal 4 current. An earlier run at `e04959ae4` before the
  parity test edit was 20 passed, 5 of 885, 67.5 s. `verify-static-changed BASE=746ebe584` green
  (7 files, 0 unmarked comments, 0 over budget/ceiling, context-map green); seam 0;
  `tip-audit --require-tip` 96/97 (only the lander's suite receipt red, 0/4 walls STALE);
  `rederive.py` every pin matches.

## Open question
- None blocking. The floor walk now includes a merge head's second parent (`head^@`), which
  matches the documented "newest receipt that is a strict ancestor" rule; a receipt merged in from
  a side branch is therefore a candidate by design (LANDING.md).
