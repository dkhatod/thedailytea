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
- `make verify-static-changed BASE=…`, 4 changed scripts/harness files (ratchet skipped): **10.1 s**.
- Same with one `backend/app` change (ratchet runs): **11.4 s** → **+1.3–1.4 s**.
- Docs-only branch: 0-changed arm, ratchet skipped (the `git diff … -- backend/app` test is one
  git call); delta **0 s** vs the same arm before this change.

## Dead ends / waits

- First `make verify-changed BASE=…` hit a 300 s tool cap while an earlier whole-suite run of
  another shape was still winding down; killed and reran on a unique log (a shared `/tmp/vc.log`
  was overwritten by another lane's `verify-fast` — use a worktree-named log).
- Two line-budget reds from `check_sizes --changed` (explain_gates 945 vs 935, workflow test 786
  vs 782) — fixed by making the prose edits line-neutral, not by raising a ceiling.
- `tip-audit` at the tip: all 4 walls STALE because the Makefile moved (parity also
  `scripts/explain_gates.py`); `rederive.py` at the final commit re-reads and re-signs them.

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
