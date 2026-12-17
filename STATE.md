# STATE — lane obligations-spike-pass2

Lane `lane/obligations-spike-pass2` @ base `lane/obligations-spike` = `0c5dacf0d`; worktree `/tmp/wt-obl2`.
Brief: `harness-local/agent-workflow/briefs/obligations-spike-pass2.md`; review `harness-local/agent-workflow/reviews/obligations-spike.json`.
Worklog: `evidence/worklogs/lanes/obligations-spike-pass2.md`. Study (untracked, shared):
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/obligations-spike-2026-12-17.md`.

## What exists (done)

- `scripts/obligations_check.py`: line-anchored `[frozen]` table header in `_rewrite_version`;
  `SHA_LINE`/`VERSION_LINE` preserve trailing `[ \t]*` in canonical text and rewrites; 31 tests
  (9 new: real-file copy freeze + refusals byte-unchanged + `--verify-witnesses`, sha whitespace
  digest/preservation, shipped `applies_to` inputs matrix, 3 existing mutants).
- `harness/obligations.toml` **v2** (sha256 `d6f90456…a884bc`): `applies_to` widened per checker audit
  (`parameter-guards-hold` +`backend/tests/**/*.py`; `doc-citations-resolve` +root `*.md`,
  `scripts/**/*.md`, `Makefile`, `docs/**/*.{html,txt}`, `doc_path_ledger.json`, `**/*.py`;
  `card-current` +`explain_provenance_lane.py` + import closure; `impact-depth-bounded`
  +`harness/core/**/*.py`, `harness/harness.toml`; `vocab-no-phantom-target` +page globs;
  `blind-inventory-pinned` +`evidence/projection/census.json`).
- Makefile comment/legend + `docs/harness/OBLIGATIONS.md`: runner exit vs GNU make's 2; real-file
  freeze + sha whitespace + audited globs documented.
- Study written at the shared untracked records path above.
- Proof on `/tmp/wt-obl2-proof` @ `52db17eb8`: accept 8/8 30.41 s; planted 2-line
  `backend/tests/test_zz_scope_probe.py` → `--base HEAD` reject naming `parameter-guards-hold`
  (runner exit 1, make exit 2, 24.30 s); restore accept 42.92 s; `--verify-witnesses` 8/8.
- Re-derived: census 96 (obligations_check 496; explain consumers 86 total / 13 records), EXPECTED 173,
  reachable 305; projection doc numbers updated (obligations_check 496; explain 86/13; sum 289);
  wall stamps re-read at `a8e03bf75` (sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76).
- Final tip `62c076c91` (this STATE commit follows): `verify-changed BASE=0c5dacf0d` green
  (static 7.0 s + tests 76.8 s, 75 passed/1 skipped), `check_sizes --changed` 0 over, `static_delta`
  PASS 0 introduced (0c5dacf0d), seam 0, rederive every pin matches (0 of 4 walls stale at
  `62c076c91`), `tip-audit --require-tip` 69/70 with the 1 lander suite-receipt red.

## Next command

None: lane is committed, unmerged, unpushed. Lander: when `lane/harness-router-no-card` lands, drop
or rebind `card-current` + `blind-inventory-pinned`, bump version, re-freeze; re-check witnesses.

## Last thing that worked

`uv run pytest scripts/tests/test_obligations_check.py -q` → 31 passed in 0.93 s.
`make verify-changed BASE=0c5dacf0d` → green; `make obligations ARGS=--verify-witnesses` → 8/8 ok.
