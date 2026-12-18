# precheck-doc-bounds-1 — work log

**Wall clock:** 2026-12-18T06:19:00-05:00 → (final commit)   **Commands:** ~45   **Guarded seconds:** unknown
**Tip at start:** 08386e4eb (+ merge ee91bcc4b)   **Tip at end:** (final commit)   **Files touched:** 4

## LOG

```jsonl
{"t": "2026-12-18T06:29:25-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git rev-parse origin/land/final5", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 08386e4eb origin/land/final5", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git ls-tree origin/land/final5 -- scripts/land_precheck.py scripts/tests/test_land_precheck.py docs/harness/LANDING.md", "exit": 0, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 220d02054 origin/land/final5", "exit": 1, "why": "read"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/precheck-doc-bounds-1 /tmp/wt-pdb1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": "~06:26", "stamp": "derived", "cmd": "git merge --no-ff --no-commit 220d02054", "exit": 0, "why": "merge"}
{"t": "06:26", "stamp": "observed", "cmd": "git commit -m \"merge(lane): lane/land-precheck-merged-1-pass2 @ 220d02054 into lane/precheck-doc-bounds-1\"", "exit": 0, "why": "commit"}
{"t": "~06:29", "stamp": "derived", "cmd": "uv run python -m ruff check scripts/tests/test_land_precheck.py", "exit": 1, "why": "lint"}
{"t": "~06:29", "stamp": "derived", "cmd": "uv run python -m ruff check scripts/tests/test_land_precheck.py", "exit": 0, "why": "lint"}
{"t": "~06:29", "stamp": "derived", "cmd": "make lane-start LANE=precheck-doc-bounds-1", "exit": 0, "why": "start"}
{"t": "~06:29", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"not (e501 or expired or stale_expected or failing_owning or clean_tree or selects_this_file)\"", "exit": 0, "why": "test"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "gate"}
{"t": "~06:31", "stamp": "derived", "cmd": "uv run python scripts/harness_docs.py", "exit": 0, "why": "gate"}
{"t": "~06:32", "stamp": "derived", "cmd": "uv run python harness/devx/worklog_lint.py | tail -20", "exit": 0, "why": "gate"}
{"t": "06:35", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" --durations=0", "exit": 0, "why": "test"}
{"t": "06:40", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -s -k \"stale_expected or clean_tree\" (temporary wall/stdout print under load 43)", "exit": 1, "why": "prove"}
{"t": "06:41", "stamp": "observed", "cmd": "git commit -q --amend (stage-line seconds -> load-independent detail guards)", "exit": 0, "why": "commit"}
{"t": "06:42", "stamp": "observed", "cmd": "uv run python -m ruff check scripts/tests/test_land_precheck.py", "exit": 0, "why": "lint"}
{"t": "06:42", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"not (...)\"", "exit": 0, "why": "test"}
{"t": "06:46", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (load 43, final assertions)", "exit": 0, "why": "prove"}
{"t": "06:49", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (mutation M1: derived-pins stage removed)", "exit": 1, "why": "prove"}
{"t": "06:52", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k \"stale_expected or clean_tree\" (mutation M2: full-pins detail)", "exit": 1, "why": "prove"}
{"t": "06:55", "stamp": "observed", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k clean_tree (mutation M3: owning-tests budget-skip)", "exit": 1, "why": "prove"}
```

## 1. Where I started, and why there
Read HEAD.md, the three HOWTOs, the brief and `reviews/land-precheck-merged-1-pass2.json`. The
floor `origin/land/final5` @ `08386e4eb` had `docs/harness/LANDING.md` only — no
`scripts/land_precheck.py` and no `scripts/tests/test_land_precheck.py` — and
`lane/land-precheck-merged-1-pass2` @ `220d02054` was not an ancestor, so the brief's conditional
fired: `git coworktree add -b lane/precheck-doc-bounds-1 /tmp/wt-pdb1 origin/land/final5`, then
`git merge --no-ff 220d02054` (clean, 15 files, `ee91bcc4b`).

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
  `(rederive byte-identical)`; `stage_pins` prints `tree_pins`'s own `rederive: …` lines while
  the full `rederive.py` subprocess is captured and prints none.
- Cost that bought nothing: `git worktree list` unfiltered printed 405 lines (cut by context
  harness; seconds); filtered output would have been enough.

## 3. Decisions, and what decided them
- **Merge pass2 first** — the floor lacks both target code/test files; the brief's own condition;
  reversible (one merge commit, `ee91bcc4b`).
- **Stage-line seconds was tried and rejected for these two cases**: under load average 43 the
  stale-pin `_precheck` wall was **90.3 s** (the old `took < 90` would have failed) and its
  derived-pins stage line printed **62.6 s** (> 60 s bound); a seconds bound is not contention-proof
  there. The depth case keeps `_stage_seconds` + `STAGE_SECONDS = 60.0` (its defect is the 240 s
  budget kill against 4.7 s green, 12x headroom).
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

## 5. What I could not find
- Whether the three other wall-clock bounds (`took < 60` in E501 / expired-doc / failing-owning)
  were meant to convert too: the review names only the two `took < 90` cases, so they were left
  and recorded here. A brief listing all wall-clock bounds would remove the ambiguity.

## 6. Where I waited
- Host load **43.23 / 31.80 / 36.55** (17 users) at 06:29, 29-42 through the lane; all scratch-tree
  runs happened under it (faulthandler 60 s stuck-test dumps appear in the logs).

## 7. What I would delete, and what I would keep
- Delete: the remaining wall-clock `took < 60` bounds in the three other scratch-tree cases.
- Keep: `_stage_seconds` + `STAGE_SECONDS` for the depth case and the detail assertions for the
  stale-pin/clean cases (each defect class names itself in the line).

## 8. What I would tell the next lane, in three lines
- Check `git ls-tree origin/land/final5 -- scripts/land_precheck.py` first; merge
  `lane/land-precheck-merged-1-pass2` @ `220d02054` if missing.
- Under contention assert *details* (pins-only marker, no `skipped —`, owning-tests green), not
  wall seconds: at load 43 the stale-pin precheck wall hit 90.3 s and its pins stage 62.6 s.
- Three `took < 60` wall bounds remain in the E501 / expired-doc / failing-owning cases.

## 9. Honest numbers
- Proof logs (shared copy): `harness-local/agent-workflow/evidence/lanes/precheck-doc-bounds-1/`
  — `green-load43.log`, `wall-proof-load43.log`, `green-final-load43.log`,
  `mutation-M1-remove-derived-pins.log`, `mutation-M2-full-pins-detail.log`,
  `mutation-M3-budget-skip.log`.
- Load 43, first green run with stage-seconds guard: 2 passed in 208.97 s (stale-pin 78.04 s call,
  clean 130.28 s call; evidenced `green-load43.log`).
- Instrumented run at load 43 (old bound + stage-seconds measurement): stale-pin `_precheck` wall
  **90.3 s**, derived-pins stage **62.6 s**; clean wall **83.8 s**, derived-pins 40.6 s, owning-tests
  20.6 s. Deriving 62.6 > 60 rejected the seconds bound (evidenced `wall-proof-load43.log`).
- Load 43, final assertions: **2 passed in 218.03 s** (stale-pin 86.41 s call, clean 131.53 s
  call; faulthandler stuck dumps present; evidenced `green-final-load43.log`).
- Mutations (evidenced logs above): M1 remove `derived-pins` from `stages()` → 2 failed in
  128.87 s (`assert 0 == 1`; `green — 5 of 5` vs 6 of 6); M2 pins stage reports full-mode detail
  and captures rederive lines → 2 failed in 220.54 s (stale-pin on missing `rederive: reachable`,
  clean on pins-only marker); M3 owning-tests reports the budget-kill skip → clean failed in
  143.24 s on `skipped —`.
- `check_sizes --changed 08386e4eb`: 5 changed, 0 over budget, 0 over ceiling (evidenced).
- `static_delta --base 08386e4eb`: PASS, new 0, pre-existing 0 (evidenced).
- Seam check: exit 0, no seam touches (evidenced). `check_doc_freshness.py`: 0 expired (evidenced).
  `harness_docs.py`: 26 old paths deleted, LANDING.md 6487 B < 8192 B (evidenced).
- Final checks (owning tests, `make verify-changed BASE=08386e4eb`, `rederive.py`,
  `tip_audit.py --require-tip`, `worklog_lint.py`): recorded in the report and STATE at the final
  commit.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — `not_used`: the brief and review named every file; read them directly.
- `make explain` — `not_used`: gate behaviour read from `land_precheck.py` and `LANDING.md`.
- `make cost` — `not_run`: no new heavy tool; test durations measured directly.
- `make verdict` — `not_run`: scoped checks only; no inherited red to attribute.
- `make lanes` — `not_used`: single-lane worktree, no shared tracked edits.
- `make verify-changed` — `not_run`: pending final check (brief requires it; recorded in report).
- `make land-suite` / `verify-fast` / `verify-full` — `not_run`: the brief forbids them in a lane.
