# precheck-doc-bounds-1 — work log

**Wall clock:** 2026-12-18T06:19:00-05:00 → 07:50-05:00 (~91 min)   **Commands:** ~55   **Guarded seconds:** unknown
**Tip at start:** 08386e4eb (+ merge ee91bcc4b)   **Tip at end:** c0ab61485 (+ this work-log/STATE commit)   **Files touched:** 8

## LOG

```jsonl
{"t": "2026-12-18T06:29:25-05:00", "stamp": "observed", "why": "lane start"}
{"t": "06:26", "stamp": "observed", "cmd": "git commit -m \"merge(lane): lane/land-precheck-merged-1-pass2 @ 220d02054 into lane/precheck-doc-bounds-1\"", "exit": 0, "why": "commit"}
{"t": "~06:29", "stamp": "derived", "cmd": "uv run python -m ruff check scripts/tests/test_land_precheck.py", "exit": 1, "why": "lint"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/harness_docs.py", "exit": 0, "why": "gate"}
{"t": "06:35", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" --durations=0", "exit": 0, "why": "test"}
{"t": "06:40", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -s -k \"stale_expected or clean_tree\" (wall/stdout measurement under load 43)", "exit": 1, "why": "prove"}
{"t": "06:41", "stamp": "observed", "cmd": "git commit -q --amend (stage-line seconds -> load-independent detail guards)", "exit": 0, "why": "commit"}
{"t": "06:42", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"not (...)\"; 22 passed", "exit": 0, "why": "test"}
{"t": "06:46", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (load 43, final assertions; 2 passed)", "exit": 0, "why": "prove"}
{"t": "06:49", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (mutation M1; 2 failed)", "exit": 1, "why": "prove"}
{"t": "06:52", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (mutation M2; 2 failed)", "exit": 1, "why": "prove"}
{"t": "06:55", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k clean_tree (mutation M3; 1 failed)", "exit": 1, "why": "prove"}
{"t": "06:57", "stamp": "observed", "cmd": "git commit -q (work log + STATE)", "exit": 0, "why": "commit"}
{"t": "06:58", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (census + projection quotes)", "exit": 0, "why": "gate"}
{"t": "~06:59", "stamp": "derived", "cmd": "git commit -q (census + projection quotes)", "exit": 0, "why": "commit"}
{"t": "~07:04", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (killed by a 300 s fabric timeout mid-sabotage wall read)", "exit": 124, "why": "gate"}
{"t": "07:11", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (sabotage wall re-read 342.5 s, 64/64)", "exit": 0, "why": "gate"}
{"t": "07:11", "stamp": "observed", "cmd": "git commit -q (tip_stamps.json sabotage stamp)", "exit": 0, "why": "commit"}
{"t": "~07:12", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (clean, 0 of 4 walls to re-read)", "exit": 0, "why": "gate"}
{"t": "~07:12", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip (86/87, 1 red land-suite receipt)", "exit": 1, "why": "gate"}
{"t": "07:20", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py scripts/tests/test_land_check.py -q (49 passed, 409.27 s)", "exit": 0, "why": "test"}
{"t": "07:24", "stamp": "observed", "cmd": "make verify-changed BASE=08386e4eb (attempt 1: tests stage exit 124 at the 600 s cap, 266/296)", "exit": 2, "why": "gate"}
{"t": "07:35", "stamp": "observed", "cmd": "make verify-changed BASE=08386e4eb (attempt 2 alone: tests stage exit 124 at the 600 s cap, 211/296)", "exit": 2, "why": "gate"}
{"t": "07:47", "stamp": "observed", "cmd": "env TIMEOUT=1200 make verify-changed BASE=08386e4eb (green, 295 passed, 1 skipped, tests 659.8 s)", "exit": 0, "why": "gate"}
{"t": "~07:48", "stamp": "derived", "cmd": "uv run python harness/devx/worklog_lint.py (1 red pre-existing)", "exit": 1, "why": "gate"}
```

## 1. Where I started, and why there
Read HEAD.md, the three HOWTOs, the brief and `reviews/land-precheck-merged-1-pass2.json`. The
floor `origin/land/final5` @ `08386e4eb` had `docs/harness/LANDING.md` only — no
`scripts/land_precheck.py` and no `scripts/tests/test_land_precheck.py` — and
`lane/land-precheck-merged-1-pass2` @ `220d02054` was a descendant of the floor but not in it, so
the brief's conditional fired: `git coworktree add -b lane/precheck-doc-bounds-1 /tmp/wt-pdb1
origin/land/final5`, then `git merge --no-ff 220d02054` (clean, 15 files, `ee91bcc4b`).

## 2. The recon that paid, and the recon that did not
- `git show adfb78e22` — the pass2 fix that converted the depth case from `took < 90` to the
  stage line's own seconds (`< 60`), the shape the review suggested copying.
- `grep -n "took" scripts/tests/test_land_precheck.py` — the two named `took < 90` bounds
  (stale-pin, clean tree) plus three other wall bounds (`took < 60` / `< 90` in E501,
  expired-doc, failing-owning). The two named cases are the brief's scope; the other three are
  the same shape and are flagged for a future brief in §8.
- `sed -n '321,360p' scripts/land_precheck.py` — the stage line format
  `land-precheck: {name:<13} · exit {code} · {detail} ({seconds:.1f} s)`.
- `grep -n "def pins" -A70 scripts/land_check.py` — pins-only mode's detail is
  `pins match this tree (rederive --pins-only byte-identical)` vs full mode's
  `(rederive byte-identical)`; `stage_pins` prints `tree_pins`'s `rederive: …` lines while the
  full `rederive.py` subprocess is captured and prints none.
- Cost that bought nothing: `git worktree list` unfiltered printed 405 lines (cut by the context
  harness; seconds).

## 3. Decisions, and what decided them
- **Merge pass2 first** — the floor lacks both target code/test files; the brief's own condition;
  reversible (one merge commit, `ee91bcc4b`).
- **Stage-line seconds was tried and rejected for these two cases**: under load average 43 the
  stale-pin `_precheck` wall was **90.3 s** (the old `took < 90` would have failed) and its
  derived-pins stage line printed **62.6 s** (> the 60 s bound). A seconds bound is not
  contention-proof there. The depth case keeps `_stage_seconds` + `STAGE_SECONDS = 60.0` (its
  defect is the 240 s budget kill against 4.7 s green, 12x headroom).
- **Load-independent detail guards instead**:
  - stale-pin: `"rederive: reachable" in ran.stdout` — proves `stage_pins` ran `tree_pins`
    in-process (pins-only) and printed its lines; the full `rederive.py` spawn (150-280 s) captures
    them.
  - clean-tree: no stage line contains `skipped —` (the budget kill, selector fallback and
    25-file cap all exit 0 with a skip), owning-tests says `test file(s) attributable, green`,
    derived-pins says `pins match this tree (rederive --pins-only byte-identical)`.
  Reversible in one edit; no product behaviour moved.
- **LANDING.md sentence** after the exit-124 sentence: pytest exit 5 (`collected no tests`) prints
  `skipped — …` and the run exits 0 with `1 skipped`, matching `stage_owning_tests` and the two
  exit-5 tests.

## 4. Dead ends, with their price
- **RUF003 en dash in a comment** (`0.3–17 s`, `150–280 s`): `ruff check` exit 1, fixed in one
  edit (~1 min).
- **First fix (stage-line seconds < 60) failed under load** on the stale-pin case (62.6 s vs 60);
  the instrumented run cost ~4 min and produced the measurement that replaced the bound.
- **`pi.bash(background:true)` did not detach** — the fabric call hit its 120 s deadline and was
  killed, leaving one interrupted pytest run; switched to `bg_run` (~2 min lost).
- **`rederive.py` killed at a 300 s fabric timeout mid-census**: the census commit moved the
  sabotage wall's inputs, so a clean rederive started the 342.5 s wall read; killing the parent at
  300 s orphaned `make sabotage` and forced a full repeat read (~342.5 s twice + ~7 min). Give
  `rederive.py` ≥ 10 min on a census-moving commit.
- **`make verify-changed` hit its 600 s tests child cap twice at host load 50-58** (attempt 1:
  266/296 done at 570 s, tests 604.9 s; attempt 2 alone: 211/296 at 570 s, tests 603.6 s; both
  exit 124 from `tests_cmd`, no test failure). Pass2's own run was 585.2 s tests, 15 s under the
  cap. With the documented guard raised (`env TIMEOUT=1200 make verify-changed BASE=08386e4eb`)
  the same 23-file selection ran **295 passed, 0 failed, 1 skipped in 659.8 s** (static 30.6 s,
  total 697.3 s, exit 0). The cap is a wall guard, not an assertion; no test failure was hidden.

## 5. What I could not find
- Whether the three other wall-clock bounds (`took < 60` in E501 / expired-doc / failing-owning)
  were meant to convert too: the review names only the two `took < 90` cases, so they were left
  and recorded here. A brief listing all wall-clock bounds would remove the ambiguity.

## 6. Where I waited
- Host load **43.23 / 31.80 / 36.55** (17 users) at 06:29, then 29-58; all scratch-tree runs
  happened under it (faulthandler 60 s stuck-test dumps appear in the logs).
- Sabotage wall re-read at 92c5b1005: 342.5 s (64/64 guards bit, tree unchanged 0 -> 0).
- `make verify-changed BASE=08386e4eb`: attempts ~10.7 min, ~10.5 min (600 s cap), then 11.6 min
  green with TIMEOUT=1200 (tests 659.8 s).

## 7. What I would delete, and what I would keep
- Delete: the remaining wall-clock `took < 60` bounds in the three other scratch-tree cases.
- Keep: `_stage_seconds` + `STAGE_SECONDS` for the depth case and the detail assertions for the
  stale-pin/clean cases (each defect class shows in the stage detail or stdout).

## 8. What I would tell the next lane, in three lines
- Check `git ls-tree origin/land/final5 -- scripts/land_precheck.py` first; merge
  `lane/land-precheck-merged-1-pass2` @ `220d02054` if missing.
- Under contention assert *details* (pins-only marker, no `skipped —`, owning-tests green), not
  wall seconds: at load 43 the stale-pin precheck wall hit 90.3 s and its pins stage 62.6 s.
- A census-moving commit triggers a 342.5 s sabotage wall re-read inside `rederive.py` (give it
  ≥10 min); at load 50 `make verify-changed` needs `TIMEOUT=1200` to clear its 600 s tests cap.
  Three `took < 60` wall bounds remain in the E501 / expired-doc / failing-owning cases.

## 9. Honest numbers
- Proof logs (shared copy): `harness-local/agent-workflow/evidence/lanes/precheck-doc-bounds-1/`
  — `green-load43.log`, `wall-proof-load43.log`, `green-final-load43.log`,
  `mutation-M1-remove-derived-pins.log`, `mutation-M2-full-pins-detail.log`,
  `mutation-M3-budget-skip.log`, `rederive-wall-sabotage.log`, `pdb1-rederive4.txt`,
  `pdb1-tipaudit.txt`, `log-lint.txt`, `log-lint-final.txt`, `owning-tests.log`,
  `verify-changed-attempt1-timeout.log`, `verify-changed-attempt2-timeout.log`,
  `verify-changed-green.log`.
- Load 43, first green run with stage-seconds guard: 2 passed in 208.97 s (stale-pin 78.04 s call,
  clean 130.28 s call).
- Instrumented run at load 43: stale-pin `_precheck` wall **90.3 s**, derived-pins stage
  **62.6 s**; clean wall **83.8 s**, derived-pins 40.6 s, owning-tests 20.6 s. Deriving 62.6 > 60
  rejected the seconds bound.
- Load 43, final assertions: **2 passed in 218.03 s** (stale-pin 86.41 s call, clean 131.53 s
  call; faulthandler stuck dumps present).
- Mutations: M1 remove `derived-pins` from `stages()` → 2 failed in 128.87 s (`assert 0 == 1`;
  `green — 5 of 5` vs 6 of 6); M2 pins stage reports full-mode detail and captures rederive lines
  → 2 failed in 220.54 s (stale-pin missing `rederive: reachable`, clean missing pins-only marker);
  M3 owning-tests reports the budget-kill skip → clean failed in 143.24 s on `skipped —`.
- `check_sizes --changed 08386e4eb`: 5 changed, 0 over budget, 0 over ceiling.
- `static_delta --base 08386e4eb`: PASS, new 0, pre-existing 0.
- Seam: exit 0, no seam touches. `check_doc_freshness.py`: 0 expired. `harness_docs.py`: 26 old
  paths deleted, LANDING.md 6487 B < 8192 B. `check_doc_citations.py`, `adr_index.py --check`,
  `vocab.py`: exit 0.
- Owning tests `scripts/tests/test_land_precheck.py` + `scripts/tests/test_land_check.py`:
  **49 passed in 409.27 s** (0:06:49) under load: 29 in test_land_precheck (clean tree 153.30 s,
  stale-pin 103.69 s, depth 76.56 s, failing-owning 55.26 s, freshness 8.98 s, E501 7.03 s) and
  20 in test_land_check.
- `make verify-changed BASE=08386e4eb`: 23 of 903 test file(s) selected (includes
  `test_land_precheck.py` and `test_land_check.py`); attempts 1 and 2 stopped at the 600 s tests
  child cap (exit 124, no test failure); `env TIMEOUT=1200 make verify-changed BASE=08386e4eb`
  **green — 295 passed, 0 failed, 0 error, 1 skipped, tests 659.8 s, static 30.6 s, total
  697.3 s, peak 1314 MB**.
- `rederive.py`: at 6ee8a7ac0 census updated (100 in universe) and projection quotes
  `docs/projection-layer-design.md` + `scripts/view.py` updated → committed 92c5b1005; at
  92c5b1005 report unchanged, walls-refresh 1 of 4 to re-read — sabotage green in 342.5 s,
  64/64 guards bit, tree unchanged 0 -> 0, recorded in `scripts/tip_stamps.json` → committed
  c0ab61485; clean rederive at c0ab61485: every pin matches this tree, 0 of 4 walls to re-read.
- `tip_audit.py --require-tip` at c0ab61485: exit 1, 86/87, 0 of 4 walls STALE; sole red is the
  lander's stale `make land-suite` receipt (`evidence/suite_green.json` read at
  `279863bc7d35`).
- `worklog_lint.py`: exit 1, 1 red only the pre-existing `verify-changed-plugin-edges-1.md`;
  own lane green (§10 block present, 0 blocks with only the opening row).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — `not_used`: the brief and review named every file; read them directly.
- `make explain` — `not_used`: gate behaviour read from `land_precheck.py` and `LANDING.md`.
- `make cost` — `not_run`: no new heavy tool; test durations measured directly.
- `make verdict` — `not_run`: scoped checks only; no inherited red to attribute.
- `make lanes` — `not_used`: single-lane worktree, no shared tracked edits.
- `make land-suite` / `verify-fast` / `verify-full` — `not_run`: the brief forbids them in a lane.
