# land-precheck-merged-1 — work log

Lane: land-precheck-merged-1, base origin/land/final5 @ 08386e4eb (87/87 tip-audit, walls green).
Branch lane/land-precheck-merged-1, worktree /tmp/wt-lpm1. No merge, no push; never
land-suite/verify-fast/verify-full.

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-precheck-merged-1 /tmp/wt-lpm1 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "time (uv run python scripts/rederive.py)", "exit": 0, "why": "measure the pin cost"}
{"t": null, "stamp": "none", "cmd": "time (uv run python scripts/static_delta.py --base 9c079cb3b)", "exit": 0, "why": "measure the delta cost"}
{"t": null, "stamp": "none", "cmd": "time (uv run python scripts/land_precheck.py --base 9c079cb3b)", "exit": 1, "why": "first real run, 645-file selection killed at the 240 s stage budget"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p no:randomly", "exit": 0, "why": "the five scratch-tree cases and eighteen injected-runner cases"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/size_pins.py --write", "exit": 0, "why": "record the new script's line budget"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/land_precheck.py --base 6e4d627e2 (scratch worktree)", "exit": 0, "why": "6 of 6 stages green in 41.5 s"}
```

**Wall clock:** 19:05 → 21:10 (125 min)   **Commands:** 7 in the log above, ~90 run   **Guarded seconds:** unknown

## Problem

Rot #4 in `harness-local/agent-workflow/SELF-IMPROVE.md`: per-lane gates are scoped to a base, so
cross-lane damage only appears at the merged tip, and the only thing that looked at the merged tip
was `make land-suite` (430 s). land-75 paid six suite runs for six cheap, local findings: a duplicate
provenance row, a denominator bare rate, two transitive defect tests, doc-freshness dates, the
flake_hunt `tests` package shadow, plus static lint/format and wall-stale tip-audit tests.

## 1. Where I started, and why there

Read the brief, `HEAD.md`, the three HOWTOs, `SELF-IMPROVE.md` rot #4, `records/land-76-recon.md`
and `LANDING.md`, then priced every candidate stage on the land-75 merged diff (`--base 9c079cb3b`,
100 touched `.py` files) before writing a line: ruff check 0.03 s, ruff format 0.03 s, pyrefly 0.25 s,
doc-freshness 1.0 s, static_delta 6.9 s, check_sizes 0.24 s, rederive 26.1 s (pins-only 10.4 s).

**The brief's premise was right on the cost and wrong on one stage's bound**: `verify_changed`'s
selection on that diff is **645 of 753 test files** (not a fallback), so "the owning tests the
resolutions touched" is unbounded on a big landing — measured: my first run spent **253 s** there and
was killed at the stage budget. That measurement is what produced `MAX_TEST_FILES = 25`.

## 2. The recon that paid, and the recon that did not

Paid: timing each candidate stage first (above) — it chose the design (6 stages, pins-only, no make
target); reading `scripts/static_delta_env.py` — a borrowed venv turns one module into two names and
reported **13 phantom new findings and a FAIL on an untouched tree**; discovering that
`scripts/rederive.py` sits at its recorded budget (214/214 lines) — so `--pins-only` could not live
there.

Did not pay: hunting for an existing "precheck" (none), and reading `explain_targets.py`'s surface
ratchet — I read it to decide between a target and a mode, and the answer (a new make target raises
`SURFACE_PINS` 112→113 and needs a queued deletion) is what made `--precheck` the narrowest home.

## 3. Decisions, and what decided them

- **A mode of `land_check.py`, not a new `make` target.** The surface ratchet says the target count
  may only shrink; `land_check.py` already hosts three modes and "owns the argv". Cost to reverse:
  one argparse flag.
- **The stage logic in `scripts/land_precheck.py`** (registered row + dated `[[raise]]`), because
  `land_check.py` is 616 lines against a 700 ceiling and `rederive.py` is at 214/214.
- **`sys.executable -m ruff|pyrefly`** instead of `uv run ruff`: same binary out of the same venv,
  0.03 s against 0.3 s, and the only form that works in a scratch worktree.
- **The pins stage reuses `land_check.pins(pins_only=True)`** so the clean-tree refusal and the
  "a rewritten pin is a red" diff have one owner; `tree_pins` calls rederive's own three steps.
- **Past 25 test files the tests stage skips and names the count** rather than run a suite inside a
  precheck (see the 253 s measurement).

## 4. Dead ends, with their price

- `rederive.py --pins-only`: implemented, then reverted — the file was 230 lines against a 214
  budget and `size_pins --check` refuses a raise on a train. ~15 min.
- A borrowed venv for the scratch tree: 13 phantom findings (above). ~10 min.
- `assert False` as the failing owning test: ruff B011 redded the *static* stage instead (0.1 s),
  which is exactly the precheck working; the test now uses `assert 1 == 2`. ~5 min.
- `scripts/context_map.py` as the scratch target was replaced twice: first `static_changed.py`
  (its import closure **contains `test_land_precheck.py`**, so the scratch precheck ran the five
  worktree cases again), then `dynamic`-free modules whose `last_change` day moves.

## 5. What I could not find

A `rederive --check` verb. The cheap derived-pin question had no owner that did not also refresh the
walls; `rederive._docs/_script_count/_reachable` are the three steps, and there is no mode on top.

## 6. Where I waited

The five scratch-tree cases: 95 s (clean, incl. a re-derivation), 65 s (stale pin), 23 s (owning
test), 4 s (expired page), 3 s (E501). That is ~3 min added to `make land-suite` — the price of
proving the precheck sees a defect on a real tree.

## 7. What I would delete, and what I would keep

Delete: nothing in this lane. Keep: `MAX_TEST_FILES` — it is the bound the first real run found.

## 8. What I would tell the next lane, in three lines

The precheck runs *after* the merge and the re-derivation, never instead of them: commit the
resolution, then re-derive, then `make land-check BASE=<pre-merge sha> ARGS=--precheck`. A pin
derived from an uncommitted edit records the day before the commit and drifts the moment it lands.
If you add a stage, add it to `stages()` and to `_ATTR` in the test — the mutation test reads that
dict. If you touch a script the precheck imports, a scratch case's selection will include
`test_land_precheck.py`; `DEPTH_ENV` is the guard, not a pass.

## 9. Honest numbers

- Precheck on the land-75 merged diff (100 `.py` files): 0.5 + 1.3 + 9.0 + 0.3 + 17.0 = **28.1 s** to
  the sixth stage; green on six stages in **41.5 s** on a 1-file landing with its pins re-derived.
- Red latency: E501 0.1 s · expired page 4 s · failing owning test 23 s · stale pin 65 s.
- `land_precheck.py` 360 lines (328 before the pass2 followups), `land_check.py` 586 → 616
  (ceiling 700; no budget raise), `rederive.py` 214 → 214.
- `log-lint`: base 08386e4eb carries **1** red (`verify-changed-plugin-edges-1.md`), not 6; this
  log's §10 is now the row block (pass2), so the lane adds no red of its own.
- Scaffolding: 1 new gate script, 1 register row, 1 dated raise row, 1 test file, 1 doc section.
- Not measured: the peak RSS of a precheck run (a landing precheck is one pytest process, not
  `-n auto`); the effect on land-suite's first-try pass rate (that needs land-76's numbers).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — `not_used`: `git grep -rn precheck` answered it in one call (no such verb existed).
- `make explain` — `not_used`: read `scripts/land_check.py` and `scripts/verify_changed.py` at source.
- `make cost` — `not_used`: timed the existing `rederive` and `static_delta` instead of estimating.
- `make verdict` — `not_run`: the lane never ran a wide gate, so there was no inherited red.
- `make lanes` — `not_used`: single-lane worktree, no shared edits.
- `habit` — `not_run`: the five kit verbs answer an unknown tree; these unknowns were inside two
  scripts the lane read.
