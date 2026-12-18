# wall-signal-followups-1 — work log

**Wall clock:** 2026-12-18T01:38-05:00 → (close)   **Commands:** see LOG   **Guarded seconds:** 0.90 s signal (measured); verify-changed selected 40 test file(s)
**Tip at start:** 9c079cb3b (floor) + merged lane/stale-wall-stamp-signal-1 @ 41397087c   **Tip at end:** d81132368 (code+docs+STATE; worklog/rederive commits after)   **Files touched:** scripts/tip_stamps.py, scripts/land_check.py, scripts/tests/test_wall_signal.py, scripts/tests/test_land_check.py, scripts/explain_gate_lane.py, docs/harness/HOWTO-tooling.md, docs/harness/REVIEW.md, docs/testing-and-deployment.md, STATE.md, this worklog

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/wall-signal-followups-1 /tmp/wt-wsf1 origin/land/final5", "exit": 0, "why": "lane start at floor 9c079cb3b"}
{"t": null, "stamp": "none", "cmd": "git merge --no-edit lane/stale-wall-stamp-signal-1", "exit": 0, "why": "41397087c not in the floor; fast-forward"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py scripts/tests/test_land_check.py -q", "exit": 1, "why": "red-first at 41397087c: 4 failed, 32 passed (shallow truth + land_check stage absent)"}
{"t": null, "stamp": "none", "cmd": "sed -i '' real WALLS mutation (add README.md to sabotage declared) && uv run pytest scripts/tests/test_wall_signal.py -q", "exit": 1, "why": "mutation proof: 2 real-wall tests fail, 13 other pass"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_wall_signal.py scripts/tests/test_land_check.py scripts/tests/test_tip_stamps.py scripts/tests/test_tip_audit.py -q", "exit": 0, "why": "green: 101 passed in 52.96s"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format scripts/tests/test_wall_signal.py && uv run ruff check && uv run ruff format --check changed scripts", "exit": 0, "why": "fixed E501 (101>100) and format; all checks passed"}
{"t": null, "stamp": "none", "cmd": "git commit -qm feat(walls): shallow-checkout truth in --signal, land_check runs the signal, real-wall fixtures", "exit": 0, "why": "d81132368 (amended after ruff fix)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 9c079cb3b", "exit": 0, "why": "7 changed file(s) checked, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 9c079cb3b", "exit": 0, "why": "static_delta: PASS — 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "82/83 pass; 1 red = lander suite receipt stale; 0 of 4 walls STALE"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9c079cb3b", "exit": 2, "why": "582 passed, 4 failed, 1 skipped in 257 s (280 s total): 3 census-stale reds after the explain_gate_lane edit + test_check_examples timing flake (green on re-run)"}
```

## 1. Where I started, and why there

At the review's three followups (`reviews/stale-wall-stamp-signal-1.json`), read against
`scripts/tip_stamps.py` (`current`/`clause`/`_moved`/`signal`), `scripts/land_check.py`'s
`run_checks`, and `scripts/tests/test_wall_signal.py`. The lane merged
`lane/stale-wall-stamp-signal-1` @ `41397087c` first (not in `origin/land/final5` @ `9c079cb3b`).

## 2. The recon that paid, and the recon that did not

- Paid: computing `tip_audit.wall_paths` membership for every planned file — none of
  `scripts/tip_stamps.py`, `scripts/land_check.py`, the two test files, `docs/harness/HOWTO-tooling.md`,
  `docs/harness/REVIEW.md`, `docs/testing-and-deployment.md`, `scripts/explain_gate_lane.py` is a wall
  input, so no wall refresh was owed for the code/docs edits. Only `evidence/projection/census.json` is
  in the sabotage wall, and only the worklog can move census counts.
- Paid: reading `_summary`'s per-kind regex in `land_check.py`; without a `wall-signal` pattern the
  one-line detail fell through to the first child line.
- Did not pay: searching for a single-test log-lint invocation — `harness/devx/worklog_lint.py` has
  no path filter, so "own green" means our log is absent from the red list.

## 3. Decisions, and what decided them

- **Shallow checkout is a refusal, not a pass or a stale red.** When recorded inputs match HEAD's
  tree and only `rev-parse --verify <sha>^{commit}` fails, `signal` prints
  `wall-signal: NOT MEASURED … shallow checkout cannot verify N wall(s)' recorded sha; deepen with
  git fetch --unshallow (CI: fetch-depth: 0)` and exits **2** (the repo's NOT MEASURED convention,
  same as `land_check`'s BASE refusal). Inputs that genuinely differ from the recorded digest still
  red exit 1 at any depth — the verifier does not silently pass an unverifiable certificate.
- **The signal is a stage in `land_check`, first.** `land_check.py` calls
  `scripts/verify_changed.py` directly, so the Makefile recipe line never ran in the floor; the new
  first stage runs the same `scripts/tip_stamps.py --signal` before owner-tests, one line per stage
  (7 steps), 900 s cap untouched. It reads the committed certificate at HEAD by design.
- **Real-wall fixtures read the real table and real stamps.** Test A asserts all four real walls
  (40/73/128/40 inputs) are current at HEAD; test B uses the real wall's real history
  (`git log -1 -- <paths>`→parent) on a scratch stamps path (monkeypatched `STAMPS`/`at_ref`) and
  never writes `scripts/tip_stamps.json`.

## 4. Dead ends, with their price

- Two failed mutation attempts on the real table (replace `scripts/sabotage.py` with a nonexistent
  `sabotage_typo.py`; drop `harness/selftest.toml`): both left `wall_paths` digest identical
  (`git ls-tree` ignores missing paths; the derived union restores the declared path), so both
  "passed" and proved nothing. A mutation that changes the digest (add existing `README.md` to the
  sabotage declared tuple) fails exactly the two real-wall tests and leaves 13 passing — that is
  the proof. ~3 min.
- `make verify-changed BASE=9c079cb3b` exceeds the 120 s tool cap (40 test files, 587 tests); run
  detached (`bg_run`), as the prior lane used launchctl. ~4 min of retries.
- Heredoc `python3 - <<'EOF'` inside the ctx_execute shell did not apply the mutation (empty
  output, tests passed); `sed -i ''` showed the two `README.md` insertions and the red. Use a
  single-line `python3 -c` or `sed`.

## 5. What I could not find

- A way to make `test_wall_signal.py`'s real-wall test isolate one wall from the other three real
  stamps: if a real wall is stale at HEAD, both real-wall tests fail (that is the intended
  falsifier), and test B's "1 wall" assertion reds as "2 walls" when the repo itself is stale.
- A log-lint single-file mode (see §2).

## 6. Where I waited

- `make verify-changed BASE=9c079cb3b` in the background (40 test file(s), 587 tests, 2 workers);
  static delta/check_sizes/seam/tip-audit ran while it paid.

## 7. What I would delete, and what I would keep

- **Delete:** the idea that a shallow clone's unresolvable sha is "stale"; a distinct NOT MEASURED
  sentence with the remedial command is the honest shape. Keep the `current()` sha cross-check
  unchanged.
- **Keep:** the real four-wall table in `test_wall_signal.py` — the synthetic one-wall fixture
  passed even when the real declared table named a wrong file.

## 8. What I would tell the next lane, in three lines

1. `make land-check` now runs `tip_stamps.py --signal` first (7 floor stages, not 6); the stage is
   HEAD-committed-tree based, exit 2 = shallow/NOT MEASURED, exit 1 = stale stamp.
2. In a shallow checkout, deepen (`git fetch --unshallow`, CI `fetch-depth: 0`) — the signal says
   NOT MEASURED instead of a false stale.
3. `test_wall_signal.py`'s two real-wall tests fail whenever the real four-wall table or real
   stamps are stale at HEAD; refresh with `rederive.py` at the final commit.

## 9. Honest numbers

- `tip_stamps.py --signal` on the green tree: **0.90 s** real (`/usr/bin/time -p`, evidenced).
- Red-first at `41397087c` before implementation: **4 failed, 32 passed in 7.62 s** (2 shallow
  tests in `test_wall_signal.py`: the NOT MEASURED one failed, the moved-input one passed; 3 in
  `test_land_check.py` — 2 count/order + the new signal-stage test; evidenced).
- Real-WALLS mutation (`README.md` added to sabotage declared): **2 failed, 13 passed in 5.15 s**
  (evidence: both real-wall tests failed, 13 synthetic/other passed).
- Owning tests after implementation: 4 files **101 passed in 52.96s**; `test_wall_signal.py` +
  `test_land_check.py` **36 passed in 9.94 s**.
- `check_sizes --changed 9c079cb3b`: 7 changed files, **0 over budget / 0 over ceiling**
  (`tip_audit.py` unchanged at 592/592). `static_delta --base 9c079cb3b`: **PASS**, 0 introduced.
  Seam: `no seam touches detected`, exit 0.
- `make tip-audit ARGS=--require-tip`: 82/83 pass, **1 red = the lander's suite receipt**
  (`evidence/suite_green.json` stale at this tree), 0 of 4 walls STALE.
- `make verify-changed BASE=9c079cb3b` at d81132368: 40 of 894 test files selected, **582 passed,
  4 failed, 1 skipped, 257 s tests / 279 s total**: 3 reds are the stale
  `evidence/projection/census.json` after the `explain_gate_lane` edit
  (`test_projection_census`, `test_view`, `test_land_train_derived_docs`), 1 is the
  `test_check_examples` stdout timing flake (same test passed in 0.11 s on re-run). Census is
  re-derived after the worklog commit and the gate re-run at the final commit (below).
- `make log-lint`: red tree-wide on 31 pre-existing tracked lane logs (other lanes; unchanged);
  our own `wall-signal-followups-1.md` is absent from the red list (own green).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the exact files; read `scripts/tip_stamps.py`,
  `scripts/land_check.py`, `scripts/tip_audit.py`, `scripts/tests/test_wall_signal.py` first.
- `make explain` — `not_used`: module docstrings and the Makefile named the checks; I updated the
  `ci-land-check` explain entry only for the 6→7 stage count.
- `make cost` — `not_used`: the signal was timed directly (0.90 s) and the test files are small.
- `make verdict` — `not_run`: not in the brief's check list; static_delta and check_sizes answer
  the static question scoped.
- `make lanes` — `not_used`: own worktree, no file claimed by another lane was touched.
- `make reds` — `not_run`: no unexpected red; the suite receipt is the lander's.
- `make verify-fast` — `not_run`: forbidden in a lane.
- `make verify-full` — `not_run`: forbidden in a lane.
- `make land-suite` — `not_run`: forbidden in a lane; the lander runs it at the merged tip.
