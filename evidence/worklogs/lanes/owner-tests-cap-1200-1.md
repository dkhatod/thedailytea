# owner-tests-cap-1200-1 — work log

**Wall clock:** 2026-12-18T17:54:10-05:00 → (open)   **Commands:** in the LOG block
**Tip at start:** 8b4a44baa (origin/land/final5 floor)   **Tip at end:** (this lane's final commit)
**Files touched:** scripts/land_check.py, scripts/land_precheck.py, scripts/tests/test_land_check_workers.py,
docs/harness/LANDING.md, docs/decisions.md, plus re-derived inventory/census/quotes/report/stamps/map and this log.

## LOG

```jsonl
{"t": "2026-12-18T17:54:10-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/owner-tests-cap-1200-1 /tmp/wt-otc1 origin/land/final5", "exit": 0, "why": "worktree at the 8b4a44baa floor"}
{"t": null, "stamp": "none", "cmd": "grep -n '900\\|timeout\\|owner-tests' scripts/land_check.py", "exit": 0, "why": "recon: _step default 900, owner-tests call at line 380, other stages explicit 600/1800"}
{"t": null, "stamp": "none", "cmd": "grep -rn '900' .github/workflows/verify.yml docs/harness/LANDING.md Makefile", "exit": 0, "why": "recon: LANDING.md:75 and Makefile:939 name 900; verify.yml names 40 min only"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check_workers.py -q -k owner_tests_step_runs", "exit": 1, "why": "red first: new pin saw owner-tests timeout 900, not 1200"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check*.py scripts/tests/test_land_precheck.py -q", "exit": 0, "why": "owning tests: 69 passed in 232.14 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8b4a44baa", "exit": 1, "why": "first run: 4 introduced (RUF003 en dash, 2 E501, S108 Path('/tmp'))"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8b4a44baa", "exit": 0, "why": "after lint fixes: PASS, 0 introduced, 10 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 8b4a44baa", "exit": 0, "why": "3 changed file(s), 0 over budget, 0 over ceiling; land_check.py 694/700"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa", "exit": 0, "why": "seam: no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "dirty tree: updated scripts_inventory, census, projection quotes; report/stamps skipped"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 2, "why": "clean tree: walls refresh; sabotage red 66/69 (3 BASELINE RED = stale context-map), parameter-proofs timeout 900.1 s, scenarios green 49"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "parameter-proofs green 17/17 in 211.2 s; sabotage re-read red 66/69 at 277c512b5"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "667 doc(s), 515 orphan(s), 170 ADR orphan(s)"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "91/92 pass, 1 red (suite receipt = lander's), 0 of 4 wall(s) STALE"}
{"t": null, "stamp": "none", "cmd": "make sabotage", "exit": 2, "why": "3 BASELINE RED named verify-static-changed-target/doc-headings/context-map-check because the committed map was not refreshed yet"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 2, "why": "static red: I001 pre-existing import-block blank line in touched test_land_check_workers.py"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 2, "why": "static red: check_comments 3 unmarked comments in land_check.py; marked as '# why: ... · owner-approved 18 Dec 2026'"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 2, "why": "tests red after 468 s: 349 passed, 2 failed (projection census stale after later prose edits; land_precheck derived-pins red same cause)"}
```

## 1. Where I started, and why there
Read the brief and `docs/harness/HEAD.md`, then the caller `scripts/land_check.py` at floor `8b4a44baa`.
`_step(kind, argv, root, run, timeout: float = 900)` was the default for every stage; the
`owner-tests` stage called `scripts/verify_changed.py` with no timeout, while parity/static-delta/
tip-audit already passed explicit 600/1800/600. No existing test pinned the owner-tests cap.
`docs/harness/LANDING.md:75` said "its 900 s cap"; `scripts/land_precheck.py:36` echoed "900 s step
cap is untouched"; Makefile:939's "900 s cap" is `walls-refresh`'s unmeasured-wall default, not
this stage; `verify.yml` names the 40 min backend job budget and no 900.

## 2. The recon that paid, and the recon that did not
- Paid: grepping `900` across Makefile/workflows/docs told me which prose was true and which was
  a different mechanism, avoiding a silent Makefile edit the brief forbids.
- Paid: reading the existing `run_checks` fake in `test_land_check.py` (file at 700-line ceiling)
  put the new pin in `test_land_check_workers.py` with a tiny fake runner; red first showed
  `{'wall-signal': 900, 'owner-tests': 900}`.
- Paid: a first `make verify-changed` run told me about the wall-signal and map sequencing before
  I claimed the gate was green.
- Paid nothing: initial 120-char docstring/comment lines cost one static_delta cycle (4 findings).

## 3. Decisions, and what decided them
- Owner-tests only: pass `timeout=OWNER_TESTS_CAP` (1200) at the one call site; keep `_step`
  default 900 for the other six stages. Reversible in one line; no other stage approached 900 s
  (parity 600, static 1800 explicit; wall-signal/tip-audit cheap).
- Named constant `OWNER_TESTS_CAP = 1200` with marked dated owner-approved why comment (18 Dec,
  rot #15 / pr-base-fallback-fit-1: ~995 s measured on 4-vCPU PR-base, ~205 s headroom at 1200).
- Updated `LANDING.md` to "1200 s owner-tests cap" and `land_precheck.py` docstring to "step caps
  (900 s default, 1200 s owner-tests)"; appended dated confirmed row in `docs/decisions.md`.
- Did not touch Makefile `TIMEOUT 600`, `verify-fast` caps, memguard, or backend
  `timeout-minutes: 40` (brief/owner constraint).

## 4. Dead ends, with their price
- `Path("/tmp")` in the fake test tripped S108; replaced with `tmp_path` (~5 s).
- En dash in the new comment tripped RUF003; replaced with ASCII hyphen (~5 s).
- Pre-existing I001 blank line in the touched test file blocked verify-static-changed; removed the
  one extra blank line (54df2c943, ~10 s).
- `#:` comment style tripped `check_comments`; re-marked as two `# why: ... · owner-approved 18
  Dec 2026` lines (15255d362, ~15 s).
- `make walls-refresh` re-read sabotage while the context-map was stale and recorded a red reading
  (66/69; all 3 BASELINE REDs were verify-static-changed-target, doc-headings, context-map-check);
  re-reading after context_map --write is the fix, not a code defect (~280 s).
- First clean-tree walls refresh parameter-proofs call timed out at the 900.0 s wall cap with no
  verdict (NOT RECORDED); retry completed green 17/17 in 211.2 s (~1,100 s lost).

## 5. What I could not find
No existing test anywhere pinned the 900 s step cap, so the pin is new rather than adjusted. No
tool showed the owner-tests stage's own elapsed wall in a lane without running the whole fallback;
`verify-changed`'s summary line is the only place it appears. I did not find a tip_stamps flag to
force re-reading a red wall whose inputs still match; the tree moving is the designed trigger.

## 6. Where I waited
- `make lane-start` waited 69 s in the capacity lock (cpu 4/4 held by two observe runs, position 3).
- Owning tests: 232.14 s wall (six test files, 69 passed).
- Walls refresh: 430.2 s first attempt (one parameter-proofs timeout at 900.1 s), then 211.2 s retry.
- `make verify-changed BASE=8b4a44baa`: 468.0 s for the selected 27 test files (349 passed, 2 failed
  on stale derived pins, 1 skipped).

## 7. What I would delete, and what I would keep
- Delete: the duplicate 900-cap wording in `land_precheck.py` (now updated instead, because the
  precheck docstring asserts the gate's cap and had already drifted).
- Keep: `_step`'s default 900 for the stages nobody measured near 900; one named cap at one call
  site is cheaper than raising every stage.

## 8. What I would tell the next lane, in three lines
1. Run `make verify-changed BASE=<floor>` only after `rederive.py` on a clean commit and
   `context_map.py --write`: wall-signal and map checks red before the tests even start.
2. Keep `land_check.py` edits to two marked `# why: ... · <owner>` lines; unmarked comments and
   the 700-line ceiling both red fast.
3. `test_land_check.py` is at exactly 700 lines; put new land_check pins in `test_land_check_workers.py`.

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every file; direct greps resolved the 900 mentions.
- `make explain` — not_used: the two touched gates were readable in the brief and the Makefile.
- `make cost` — not_run: the widest commands were owning tests, verify-changed and walls refresh; peaks stayed in memguard.
- `make verdict` — not_needed: no merge or push; the lander owns the receipt/verdict.
- `make lanes` — not_used: single lane worktree; no shared files being edited by another lane.
