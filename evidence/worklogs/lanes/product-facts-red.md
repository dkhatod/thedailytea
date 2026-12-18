# product-facts-red — work log

**Wall clock:** 2026-12-16T23:29 → ~00:50 (81 min)   **Commands:** ~32   **Guarded seconds:** known for receipted runs
**Tip at start:** 8ed86c438   **Tip at end:** see `git log -1`   **Files touched:** 6 (selector_closure.py, STATE.md, scripts/tip_stamps.json, this worklog, census.json, docs/projection-layer-design.md)

## LOG

```jsonl
{"t": "~23:29", "stamp": "observed", "why": "lane start", "note": "coworktree from land/final5 8ed86c438"}
{"t": "~23:32", "stamp": "observed", "cmd": "pytest test_product_facts.py -q", "exit": 1, "why": "base red: (96, 99) in tdt_test_visibility"}
{"t": "~23:35", "stamp": "observed", "cmd": "python3 counter over the 3 roots", "exit": 0, "why": "48 core / 2 bin top / 99 tdt; selector_closure.py 9 of 99"}
{"t": "~23:47", "stamp": "observed", "cmd": "pytest test_product_facts.py -q", "exit": 0, "why": "2 passed after the reword (48/2/96)"}
{"t": "~23:48", "stamp": "observed", "cmd": "mutation: restore the evidence literal; revert", "exit": 1, "why": "red (96, 97) on the literal, green after revert"}
{"t": "~23:52", "stamp": "observed", "cmd": "pytest harness/tests -q", "exit": 0, "why": "1092 passed, 1 skipped, 225.12 s"}
{"t": "~23:55", "stamp": "observed", "cmd": "sizes-changed / static_delta / check --fail-on-seam", "exit": 0, "why": "1 file 0 over budget (687/700); 0 introduced; no seam"}
{"t": "~23:57", "stamp": "observed", "cmd": "scripts/rederive.py", "exit": 0, "why": "pins unchanged; scenarios wall stale, re-read 49 cases 4.8 s"}
{"t": "~23:59", "stamp": "observed", "cmd": "make tip-audit", "exit": 1, "why": "69/70; only red = suite receipt (the lander's)"}
{"t": "~00:11", "stamp": "observed", "cmd": "make verdict BASE=8ed86c438", "exit": 2, "why": "UNKNOWN: [lake] declared-list escalates to verify-fast (not run in lane)"}
{"t": "~00:40", "stamp": "observed", "cmd": "rederive after committing this worklog", "exit": 0, "why": "census tip-audit 74->75, records 32->33 (worklog is a consumer record)"}
{"t": "~00:43", "stamp": "observed", "cmd": "verify-changed BASE=8ed86c438", "exit": 2, "why": "red: §6 tip-audit row drifted from the census"}
{"t": "~00:45", "stamp": "observed", "cmd": "pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after re-quoting §6 (75|26|4|12|33, sum 285)"}
{"t": "~00:50", "stamp": "observed", "cmd": "verify-changed BASE=8ed86c438 at FINAL commit", "exit": 0, "why": "green: 26 files, 387 passed, 1 skipped, 432.3 s; tip-audit 69/70, tree clean"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md`; created `/tmp/wt-pfr` from `origin/land/final5` =
`8ed86c438`; read `test_product_facts.py`. The brief's premise about the 3 new facts' *where* was
**false**: it guessed `cost.py`/`selection_runs`/`verify_selection`/`cut`. Counting put them in
`selector_closure.py` docstrings added by `lane/blind-selection-edges-pass2`. The rule and pins were
right (96, grown to 99).

## 2. The recon that paid, and the recon that did not

- Paid: the 15-line counter over the 3 roots gives 48 / 2 / 99 per file;
  `selector_closure.py` held 9 of the 99, 84 lines added in `480625e49..c0ca5ef29`. A per-commit counter
  gave 96 at `480625e49` → 99 at `c0ca5ef29`; `git log` named `fad2a7933`, `ab9dbecf1`, merge `c0ca5ef29`.
- Paid: `git show c45199710` showed the precedent honest fix — reword a docstring/comment
  (`backend/app/config.py` → `app.config.Settings`), lower the pin 147 → 146; never widen the regex.
- Bought nothing: `make find TERM=product_fact` (0 concepts), `make explain ARGS=test_product_facts` (no
  gate id), `make cost` (exit 2, lake empty), `make reds` (timeouts), `make verdict` default base (300 s).

## 3. Decisions, and what decided them

- **Reword the docstrings; no adapter key, no pin move.** The three strings are prose examples of the
  `[[visibility.data_edges]]` seam; the code already reads `[visibility]` from `harness/harness.toml`.
  Edits: `evidence/` dropped to `(a projection's \`census.json\`, say)`; `scripts/impact.py` →
  `the impact graph`; `scripts/tests/test_blind_inventory.py` → `the blind-inventory pinning test`.
  Reverse cost: 3 lines.
- **Leave the 6 pre-existing matches** — out of scope per brief; count stays 96.

## 4. Dead ends, with their price

- `make verdict` with no `BASE`: 300 s, exit 2 (origin/main merge-base, 1 257 files); with
  `BASE=8ed86c438` ~2 min.
- `make lanes LANE=lane/product-facts-red` → exit 2 (no `/` in lane names).
- `make reds` killed at 240 s twice; a background retry finished exit 1 (22 pre-existing open reds + 1
  expired acceptance `capacity-module-missing`; `evidence/reds.jsonl` untouched here).
- **The worklog commit moved the census** (tip-audit records 32 → 33), so the first `verify-changed` at the
  final commit went red on `scripts/tests/test_projection_census.py` (`74, 26, 4, 12, 32` vs `75, ..., 33`)
  until `docs/projection-layer-design.md` §6 was re-quoted (row + `84 + 82 + 75 + 44 = 285`), ~10 min;
  prior worklog commits (c5e9f4860) did the same walk.

## 5. What I could not find

- What `make cost` needs to price `pytest harness/tests`: a fresh worktree's memory lake is empty, 81/81
  files `UNKNOWN`, exit 2. Filling it (`make cost ... --record`) was not run; I used the suite's 225.12 s.
  A useful printout: the lake path + "run `make cost ... --record`".

## 6. Where I waited

- `make verdict` default base: 300 s. `make reds`: 240 s. `pytest harness/tests -q`: 225.12 s alone,
  as the brief required. `verify-changed` twice: 230 s and 432 s.

## 7. What I would delete, and what I would keep

- **Delete:** the second home for pin counts in `docs/harness/FRAMEWORK.md` §11 prose (147 / 146 beside
  the test's constants) — the test is the owner; prose drifts. (Kept accurate: 96 = 48 + 2 + 96 = 146.)
- **Keep:** the two-direction assertion in `test_product_facts.py` (`grown`/`fell`, `(pinned, measured)`
  dict) — it named the directory and both numbers in one line. Also `scripts/rederive.py`: it named the
  one stale wall (scenarios) and re-read it green in 4.8 s.

## 8. What I would tell the next lane, in three lines

- Count first: a 15-line python script prints the exact file:line; `git diff <old> <new> --
  harness/bin/tdt_test_visibility` names the lane in a minute. The brief's example strings were wrong.
- The honest fix for a docstring fact is a reword that drops the product path (precedent `c45199710`),
  never a pin bump; put the literal back and watch it red (96, 97).
- `make verdict BASE=<lane base>` exits 2 UNKNOWN for any `tdt_test_visibility` change ([lake] declared
  list); `make verify-changed BASE=<base>` is the lane answer, and the worklog commit moves the census, so
  re-derive and re-quote §6 before the final run.

## 9. Honest numbers

- Saved **~1 134 s** (`evidenced`: `verify-changed` vs HEAD's measured verify-fast 1 364 s; not started).
- Lost **540 s** (`evidenced`: two tool timeouts, verdict 300 s + reds 240 s; neither is a brief check).
- Lost **~600 s** (`evidenced`: the worklog census bump reddened §6; re-derive + re-quote + a 408 s
  verify-changed run to see it).
- Lost **~120 s** (`evidenced`: the slashed lane-name claim, exit 2).
- Total lost attributed: **~1 260 s** (evidenced), almost all worklog/evidence side effects.

## 10. Tools I did not use, and why

- `make find` — `wrong_shape`: ran `TERM=product_fact`; 0 concepts.
- `make explain` — `not_present`: no gate id `test_product_facts`.
- `make cost` — not_known (ran; exit 2, memory lake empty).
- `make verdict` — blocked (`BASE=8ed86c438` exit 2 UNKNOWN: `[lake]` list escalates to verify-fast).
- `make reds` — blocked at first (240 s timeout); background retry exit 1, pre-existing ledger reds.
- `make lanes` — `wrong_shape`: used to claim; `LANE=lane/product-facts-red` rejected (exit 2, no `/` in lane names).
- `make tip-audit` — used (69/70; the one red is the suite receipt, the lander's).
- `make verify-changed` — used (green at final commit: 26 files, 387 passed, 1 skipped).
- `make land-suite` — not_run (the lander's; brief forbids it in a lane).
- `make verify-fast` — not_run (a lane never starts it; [lake] escalation is the owner's call).
