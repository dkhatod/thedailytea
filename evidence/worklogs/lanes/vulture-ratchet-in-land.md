# Work log — lane/vulture-ratchet-in-land

**Started:** `origin/land/final5` @ `8c4d8e04f` (tip unchanged after fetch). Worktree `/tmp/wt-vrl`.
**Goal:** one owner for the vulture @60 baseline ratchet, and the @60 ratchet in the land path.

## What the brief got right and wrong (evidenced)

- **Wrong path premise:** there is no `scripts/verify_static.py`; the static stage lives in the
  Makefile — `verify-static` (whole-tree, two arms) plus `SCOPED_STATIC` and
  `verify-static-changed` (the lane form `verify-changed` calls). `lint-imports-gate` has not
  landed (`git branch -r` has no such branch; `imports=uv run lint-imports` is a `verify-fast`
  stage and a line in `verify.yml`). The current owner of "what the static stage runs" is the
  Makefile + `scripts/explain_gates.py`.
- **Right premise:** the nightly `vulture-triage` job held the only @60 ratchet, as a ~50-line
  inline heredoc (`uv run vulture … > tmp; python - <<'PYEOF'`), and no land-path gate ran @60.
- **Baseline:** `backend/vulture_baseline.txt` is 497 lines = 15 header lines + **482 findings**
  (not 497 findings). Measured at the tip against real vulture: 482 current, 0 new, 0 removed —
  in sync, no baseline edit needed. 513 raw lines → 482 normalized entries (same name at several
  lines collapses).
- **No live doc mentions vulture** (`git grep -in vulture -- docs` empty); the pages that own the
  static stage / CI-nightly facts are `docs/development-setup.md`,
  `docs/harness/HOWTO-tooling.md` (the `quick` static row) and `docs/testing-and-deployment.md`
  (governs `Makefile` + `.github/workflows/`). Updated those three; no artificial "vulture page".

## Built

- `scripts/vulture_ratchet.py` — one owner of argv + normalize + baseline diff + annotations.
  Exit 0 green / 1 new findings (with triage hint) / 2 NOT MEASURED (rc ∉ {0,3}, unreadable
  baseline, unparseable output). rc 3 is findings; removals are `::notice`, never fatal.
  `sys.executable -m vulture` so the same interpreter runs vulture (no PATH ambiguity).
- `scripts/tests/test_vulture_ratchet.py` — 8 tests: new→1, removed→0+notice, rc 3→0, rc 1→2,
  missing baseline→2, garbage output→2, normalize, argv (60 + whitelist + backend/app).
  Red first: the suite failed on `ModuleNotFoundError: vulture_ratchet` before the script existed.
- Nightly `vulture-triage` step is now one line: `uv run python scripts/vulture_ratchet.py`
  (heredoc deleted); `harness/tests/test_verification_workflow.py` now pins the script call and
  refuses `PYEOF` / `--min-confidence` in the step (net 0 lines: file budget 782).
- Land path: whole-tree `verify-static` runs the ratchet (1.4 s warm); scoped `verify-static`
  (`FILES=` arm, what `quick` calls) runs it when a FILE is under `backend/app`;
  `verify-static-changed` runs it via one `VULTURE_RATCHET_SCOPED` rule when the diff touches
  `backend/app` (`$$*` for added/modified/untracked, `git diff` for deletions), else prints
  `skipped — the diff touches nothing under backend/app`. `VULTURE_RATCHET_SCOPED` is outside
  `SCOPED_STATIC` so `sabotage_discovery` still reads the three linters unchanged.
- `scripts/explain_gates.py`: `verify-static`, `verify-static-changed`, `ci-vulture-triage` texts
  updated (935 lines = budget, single-line strings); `scripts/reachable_pins.json` live 295→296.

## Red-first (real, same input)

Appended `def _vulture_ratchet_probe_unused()` to `backend/app/api/errors.py`:
- `uv run python scripts/vulture_ratchet.py` → exit **1**, `NEW backend/app/api/errors.py: unused
  function '_vulture_ratchet_probe_unused'` + triage hint.
- `make verify-static-changed BASE=8c4d8e04f` → `vulture @60 ratchet (diff touches backend/app)`
  then the same NEW line, `make[1]: *** [verify-static-changed] Error 1` (exit 2 at make).
Restored the file (byte-identical, `git diff --stat` empty): script → exit **0**, `482 current
finding(s), 0 new, 0 removed vs baseline (482 entries)`; `verify-static-changed` → green.

## Measured cost (warm, this machine, 16 Dec 2026)

- `uv run python scripts/vulture_ratchet.py`: **1.36–1.42 s** (user 1.28–1.33 s).
- `make verify-static-changed BASE=8c4d8e04f` at the final commit (8 changed .py files, ratchet
  skipped because none is under `backend/app`): **10.2 s**.
- Same with one `backend/app` change (ratchet runs, probe def): **11.4 s** → **+1.3–1.4 s**.
- Docs-only shape (`make verify-static-changed BASE=HEAD` on a clean tree, 0-changed arm): **7.2 s**,
  `vulture @60 ratchet skipped — the diff touches nothing under backend/app`; delta **0 s**.

## Final checks at the final commit (a450ad5ef, and the commit after it)

- `rederive.py` at the final commit: census unchanged (95 in universe), EXPECTED 169, reachable
  live 296 · manual 9 · one-shot 1 · orphan 2. `scripts/view.py` full_budget_bytes 18291 → 18372
  (the explain-map text grew with the three explain_gates rows); census.py stayed at 929 lines by
  adding the CLASSES row and reflowing its 15-line `#:` block to 14 lines.
- `make walls-refresh` (via rederive): sabotage 43/43 green, parameter-proofs 17/17, scenarios 49
  cases, parity 76 passed; at 3ce7d04cf; `make tip-audit ARGS=--require-tip`: **65/65 checks pass,
  0 red, 0 of 4 STALE**, tree clean at a450ad5ef.
- `make static_delta.py --base 8c4d8e04f` (static_delta): PASS — 0 introduced, 0 pre-existing,
  0 fixed (ruff/format/pyrefly/sizes all 0).
- `make verify-changed BASE=8c4d8e04f`: static stage green (10.2 s); the suite half correctly
  falls back to the whole suite because `evidence/projection/census.py` has **no static importer**
  (`--plan`: "no importer: nothing static reaches evidence/projection/census.py … the gate runs
  the whole suite instead: make verify-fast") — that whole suite was not run in this lane per the
  lane rule (`make verify-fast` proves other lanes' commits). The attributable tests were run
  directly instead: `test_vulture_ratchet`, `test_verification_workflow`, `test_static_changed`,
  `test_static_argv_parity`, `test_selftest`, `test_primitive_duplication`, `test_explain`,
  `test_explain_targets`, `test_tool_inventory`, `test_projection_census`,
  `test_script_cli_imports`, `test_view`, `test_tip_audit`.
- Pre-existing red at the base, reproduced on this tree and not ours:
  `scripts/tests/test_check_sizes_write_tree.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget`
  fails because `backend/tests/test_layout_look_width.py` (332 lines vs budget 337) and
  `backend/tests/test_picture_facts_10.py` (131 vs 159) are identical to the base while their
  recorded budgets are higher (git show 8c4d8e04f).
- Land path ran the ratchet for real on a `backend/app` diff (the probe) and skipped it on the
  scripts-only diff, as designed.

## Dead ends / waits

- First `make verify-changed BASE=…` hit a 300 s tool cap while an earlier whole-suite run of
  another shape was still winding down; killed and reran on a unique log (a shared `/tmp/vc.log`
  was overwritten by another lane's `verify-fast` — use a worktree-named log).
- Two line-budget reds from `check_sizes --changed` (explain_gates 945 vs 935, workflow test 786
  vs 782) — fixed by making the prose edits line-neutral, not by raising a ceiling.
- Census refused the new script as a page-orphan (`CLASSES` row required); `census.py` sits at
  929/929 exactly. Added the one row and reflowed its 15-line `#:` comment to 14 lines (same
  wording, ≤100 cols) to hold the line count; no budget raised.
- `harness/selftest.toml` red on the first rederive: a make recipe ran a script with no manifest
  row, which also showed as the one `BASELINE RED` guard in `make sabotage` (42/43) and as the
  parity wall's 2 failures. Fixed with an `[[excluded]]` row saying why (the ratchet's valid input
  is the live tree, so a selftest probe would red the instrument gate whenever the ratchet is
  correctly red); re-read gave sabotage 43/43 and parity 76 passed.
- `tip-audit` at the pre-wall tip: all 4 walls STALE because the Makefile moved (parity also
  `scripts/explain_gates.py`); `rederive.py` at the final commit re-read and re-signed them.
- `verify-changed` without `--plan` fell back to the whole suite (see Final checks): the fallback
  is correct but means the composed gate cannot be finished in a lane once `census.py` is in the
  diff; `--plan` names the file and the reason in 0.1 s.

## The one deletion I believe in

The ~50-line inline Python heredoc in `.github/workflows/nightly.yml`: two possible callers (night
and land) with one copy each is how the ratchet and its argv drift; the script is the single owner.

## For the next lane

- The `VULTURE_RATCHET_SCOPED` rule in the Makefile is the one place to change which diffs pay the
  1.4 s ratchet; `scripts/vulture_ratchet.py` is the one place to change the argv or the parse.
- If a lane edits `backend/app` non-python (e.g. JSON/HTML template) the ratchet still runs and
  costs 1.4 s — harmless, no false red (vulture reads only Python).
- Estimates (unevidenced): a full `verify-fast` adds the same ~1.4 s (one whole-tree ratchet run);
  CI `verify.yml` still spells its own Python half and does not carry vulture @100 or the @60
  ratchet — pre-existing gap, out of this lane's scope.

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
{"t": "2026-12-16T14:59:44-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -in vulture -- docs", "why": "no live doc mentions vulture"}
```
