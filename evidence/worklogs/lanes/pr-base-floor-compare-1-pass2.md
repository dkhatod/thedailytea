# pr-base-floor-compare-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-18T23:35:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline pytest -q scripts/tests/test_scripts_inventory.py", "exit": 1, "why": "reproduce blocker 1: land_floor unregistered; 211 top-level scripts exceed ceiling 210 (2 failed, 16 passed in 8.99 s)"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline python scripts/context_map.py --check", "exit": 1, "why": "reproduce blocker 2: context-map STALE at this tree"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline python scripts/tip_stamps.py --signal", "exit": 1, "why": "reproduce blocker 3 part: scenarios stamp stale at 7a9029542 (1 of 172 inputs: pass-1 worklog moved); parameter-proofs already refreshed at a3aed8a5e by 6b63fcca9"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline pytest -q scripts/tests/test_land_floor.py", "exit": 1, "why": "red first: merge-head fixture picked the older first-parent receipt; green after head^@ walk (1 failed, 9 passed -> 10 passed in 2.01 s)"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline python scripts/scripts_inventory.py --write && uv run --offline pytest -q scripts/tests/test_scripts_inventory.py", "exit": 0, "why": "land_floor registered library/landing, ceiling 210 -> 211 with dated raise, inventory 211 scripts; 18 passed in 5.24 s"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline pytest -q scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py", "exit": 1, "why": "land-79 parity blocker: floor step is a run: | block so _floor_step_lines saw 0 floor verbs; 2 failed, 75 passed in 12.64 s"}
{"t": null, "stamp": "none", "cmd": "cd /tmp/wt-pbfc1p2 && uv run --offline pytest -q scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py", "exit": 0, "why": "widened _FLOOR_CALL to accept inline or run-block floor line; 77 passed in 10.70 s"}
```

## 1. Where I started, and why there
Read `harness-local/agent-workflow/reviews/pr-base-floor-compare-1.json` (3 blockers + 4
followups) and `docs/harness/HEAD.md`, then created `/tmp/wt-pbfc1p2` with `git coworktree add
-b lane/pr-base-floor-compare-1-pass2 /tmp/wt-pbfc1p2 lane/pr-base-floor-compare-1`. The branch
tip is `57d354d83`, four commits past the reviewed `a3aed8a5e`: those commits already refreshed
`parameter-proofs` at `a3aed8a5e`, wrote the context map, repaired two test docstrings and added
pass-1's `262 of 883` selection numbers to `pr-base-floor-compare-1.md`. I kept them as the base of
this lane (same branch the brief names) and verified each blocker still reproduces where it did.

## 2. Blocker 1 — unregistered `scripts/land_floor.py`, ceiling 210
`pytest scripts/tests/test_scripts_inventory.py` failed exactly as the review said: `land_floor`
unregistered and 211 top-level scripts over `ceiling = 210`.
- Added `land_floor = { role = "library", owner = "landing" }` beside `land_check` in
  `harness/scripts.toml`. Library is the convention for this file's landing helpers
  (`land_rows`, `land_suite_config`, `base_refusal`, `tip_signal`): it derives one value for the
  floor gate and never refuses by itself; owner is `landing` (`docs/harness/LANDING.md`).
- Added a dated `[[raise]]` (2026-12-18) and `ceiling = 211`, so the ratchet is
  `211 <= base_ceiling 186 + 25 raises`; no silent bump.
- Re-derived `scripts/scripts_inventory.json` with `scripts_inventory.py --write` (211 top-level
  scripts). `pytest -q scripts/tests/test_scripts_inventory.py`: **18 passed in 5.24 s**.

## 3. Edge hardening — `floor()` merge-head, shallow clone, git error
The review observed that `floor()` walks `git log --topo-order` from `head^`, not
`--first-parent`: a side branch's receipt merged below the head can be chosen. Probing also
showed `head^` is the *first parent only*, so a merge-commit head whose second parent carries a
newer receipt returned the older first-parent receipt (or the PR-base fallback), contradicting the
docstring's "newest receipt that is a strict ancestor of the checked-out head".
- Wrote the merge-head test first (side branch carries the receipt; head is `--no-ff` merge):
  it failed (picked `4857f018` instead of the side receipt `33ea7028`), then changed `floor()`'s
  rev from `{head}^` to `{head}^@` (every strict ancestor: all parents of a merge head) and it
  passed. `pytest -q scripts/tests/test_land_floor.py`: **10 passed in 2.01 s**.
- Added shallow-clone (real `git clone --depth 1` of the fixture repo -> PR base fallback with
  the "no land-suite receipt" line) and git-error (bad ref -> same fallback, never a guess).
- Updated the module docstring and `docs/harness/LANDING.md` §"What a PR run's land-check compares
  against" to state the `head^@` walk (side-branch receipts are candidates by design), the
  depth-1 shallow fallback and that a failed `git log` reads as no receipt.

## 4. Blocker 3 and 2 ordering — walls, then map LAST
Wall inputs measured before editing: `parameter-proofs` includes
`docs/harness/LANDING.md`; `scenarios` includes `evidence/worklogs/lanes/`; neither
`scripts/tip_stamps.json`, `STATE.md`, `evidence/context-map.json` nor `harness/scripts.toml`
is a wall input. So: final content commit (code, docs, tests, STATE, worklogs) -> refresh stale
walls detached (`tip_stamps.py --refresh --detach`) -> commit only `scripts/tip_stamps.json` ->
`rederive.py` on the clean tree -> `context_map.py --write` LAST -> commit the map -> checks.

## 5. Local proof record gap (honest, not reproduced)
- Reviewer at `a3aed8a5e` on `746ebe584` with `verify-changed --base 8b4a44baa`: static green in
  **13.6 s** (0 unmarked comments), selection **262 of 883 test file(s)** (**2,923 tests**), tests
  stage **603.1 s / Error 124 / exit 2 NOT MEASURED** while a concurrent verify-changed held CPU.
- Pass-1 on the same selection: 4000 MB memguard kill at 549 s (peak 4305 MB, exit 137) and a
  SIGTERM at 66.6 s under `MEM=6000` (Error 143). No green completion of those 2,923 tests exists
  on this machine; CI's `land-suite` owns it.
- This lane's own gate is `make verify-changed BASE=746ebe584` (the floor, a much smaller
  selection); numbers recorded in §9 after the clean-tree run.

## 6. Checks and their outcomes
See §9 for the numbers and the report for the command block. `rederive.py` on the dirty tree:
every worktree-derived pin matched this tree (census 104, EXPECTED 210, reachable live 360 /
manual 8 / one-shot 1 / orphan 0, scripts inventory green).

**Parity guard (reported by comment-pins-rebaseline-1):** the parity trio failed with 2 red / 75
passed in 12.64 s because `_floor_step_lines` matched only a single-line `run: make land-check`,
and the floor step now wraps the verb in a `run: |` block after the `land_floor.py` base
derivation. Widened `_FLOOR_CALL` to match the floor verb inline **or** as a block body line; the
guard still requires exactly one floor-verb line, the line bare (no `|` or `;`) and no
`continue-on-error` on the step. After: **77 passed in 10.70 s**.

## 7. What I would tell the next lane, in three lines
- The floor walk is `head^@` now, so a merge head's second parent is searched; LANDING.md says so.
- Adding a top-level script needs both the register row and the dated raise; `--write` re-derives
  `scripts/scripts_inventory.json`, and `rederive.py` names any remaining pin.
- Editing `docs/harness/LANDING.md` stales `parameter-proofs` (~177 s); editing
  `evidence/worklogs/lanes/` stales `scenarios` (~8 s). Refresh walls after the final content
  commit, then write the context map LAST.

## 8. What I could not find

- A locally green run of the 262-file / 2,923-test selection at `746ebe584` against
  `8b4a44baa`: mine is the scoped `BASE=746ebe584` gate, smaller, and CI's land-suite owns the
  whole selection.
- No stale claim remains in the three blockers: the context map and every wall are re-read at the
  final commit (the lander's suite receipt is the one expected tip-audit red).

## 9. Honest numbers
- `pytest -q` the five owned/coupled files: **38 passed in 8.15 s** (evidenced).
- `test_land_floor.py`: 1 failed / 9 passed before the `head^@` fix, **10 passed in 2.01 s** after
  (evidenced).
- `test_scripts_inventory.py`: 2 failed / 16 passed in 8.99 s before; **18 passed in 5.24 s**
  after registration, raise and `--write` (evidenced).
- `scripts/scripts_inventory.py --write`: **211 top-level scripts** (evidenced).
- Local proof gap (reviewer + pass-1 numbers, not reproduced green): 13.6 s static, 262 of 883
  files / 2,923 tests selected, 603.1 s Error 124; pass-1 memguard exit 137 at 549 s and Error 143
  at 66.6 s (evidenced as reported, not re-run here).
- `make verify-changed BASE=746ebe584` at `e04959ae4` (clean tree): **green**, 20 passed / 0
  failed / 0 skipped · static 15.2 s + tests 49.8 s = **67.5 s** · selected **5 of 885** test
  file(s) (880 not selected, none reached) · shadow selection 88 nodeids · selection id
  `sel-20261219T035330-0a148b55` · wall-signal 4 current (evidenced).
- `make verify-static-changed BASE=746ebe584`: green for 6 file(s), size 6 changed 0 over
  budget/ceiling, comments 0 unmarked, context-map green (evidenced).
- `harness/bin/harness.py check --fail-on-seam --base 746ebe584`: exit 0, no seam touches
  (evidenced).
- Walls refresh detached at `73e17c247`: parameter-proofs green in **68.4 s** (17 numbers, 17
  proved, 0 red), scenarios green in **8.0 s** (49 cases); `tip_stamps.py --signal` 4 of 4
  current at `52b6849f1` (evidenced).
- `rederive.py` at `52b6849f1`: every pin matches this tree (evidenced).
- Parity trio `pytest -q scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py
  harness/tests/test_primitive_duplication.py`: **2 failed, 75 passed in 12.64 s** before the
  `_FLOOR_CALL` widening; **77 passed in 10.70 s** after (evidenced).
- `make tip-audit ARGS=--require-tip` at `e04959ae4`: **96/97 checks**, 1 red = lander-owned
  `evidence/suite_green.json` stale at `f3dab3b70fdc`, **0 of 4 walls STALE** (parameter-proofs
  and scenarios at `73e17c247`, parity `56178d956`, sabotage `6be76d140`) (evidenced).
## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (the review and brief named the files; the open question was git history!)
- make explain — not_used (no unexplained red gate; the gate messages named the fix)
- make cost — not_used (longest command was the wall refresh, ~3 min, under a detached session)
- make verdict — not_used (no suite-wide run started in this lane)
- make lanes CLAIM — not_used (single-lane worktree, no shared files)

Not lane-tool rows: OptMem skipped per the brief; `make land-suite` / `make verify-fast` not run
in a lane; no merge or push.