# product-facts-red — work log

**Wall clock:** 2026-12-16T23:29 → ~00:50 (81 min)   **Commands:** ~32   **Guarded seconds:** known for receipted runs
**Tip at start:** 8ed86c438   **Tip at end:** see `git log -1`   **Files touched:** 6 (selector_closure.py, STATE.md, scripts/tip_stamps.json, this worklog, census.json, docs/projection-layer-design.md)

## LOG

```jsonl
{"t": "~23:29", "stamp": "observed", "why": "lane start: coworktree from origin/land/final5 8ed86c438"}
{"t": "~23:32", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_product_facts.py -q", "exit": 1, "why": "base red: {'harness/bin/tdt_test_visibility': (96, 99)}"}
{"t": "~23:35", "stamp": "observed", "cmd": "python3 count script (PRODUCT_FACT per file over the 3 roots)", "exit": 0, "why": "48 core / 2 bin top / 99 tdt; selector_closure.py 9 of 99"}
{"t": "~23:36", "stamp": "observed", "cmd": "make lanes CLAIM=harness/bin/tdt_test_visibility/selector_closure.py LANE=product-facts-red", "exit": 0, "why": "claim (a slashed lane name exits 2)"}
{"t": "~23:47", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_product_facts.py -q", "exit": 0, "why": "2 passed after rewording the 3 new facts (48/2/96)"}
{"t": "~23:48", "stamp": "observed", "cmd": "mutation: restore `evidence/` literal -> test_product_facts.py; revert", "exit": 1, "why": "red (96, 97) on the literal; green after revert"}
{"t": "~23:52", "stamp": "observed", "cmd": "uv run pytest harness/tests -q", "exit": 0, "why": "1092 passed, 1 skipped, 225.12 s (was 1 failed at base)"}
{"t": "~23:54", "stamp": "observed", "cmd": "make check-sizes-changed BASE=8ed86c438", "exit": 0, "why": "1 changed file, 0 over budget; selector_closure.py 687/700"}
{"t": "~23:55", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 8ed86c438", "exit": 0, "why": "PASS: 0 introduced, 0 pre-existing, 0 fixed"}
{"t": "~23:56", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 8ed86c438", "exit": 0, "why": "no seam touches detected"}
{"t": "~23:57", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins unchanged; scenarios wall stale at e9f11feed, re-read 49 cases 4.8 s"}
{"t": "~23:59", "stamp": "observed", "cmd": "make tip-audit", "exit": 1, "why": "69/70; only red = suite receipt stale (the lander's)"}
{"t": "~00:11", "stamp": "observed", "cmd": "make verdict BASE=8ed86c438", "exit": 2, "why": "UNKNOWN: selector_closure.py is in the [lake] declared list -> escalate to verify-fast (not run in lane)"}
{"t": "~00:40", "stamp": "observed", "cmd": "scripts/rederive.py after committing this worklog", "exit": 0, "why": "census moved tip-audit 74|26|4|12|32 -> 75|26|4|12|33 (this worklog is a consumer record)"}
{"t": "~00:43", "stamp": "observed", "cmd": "make verify-changed BASE=8ed86c438 at 1743a3117", "exit": 2, "why": "red: §6 tip-audit row drifted from the new census"}
{"t": "~00:45", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after re-quoting §6 (75|26|4|12|33, sum 285)"}
{"t": "~00:50", "stamp": "observed", "cmd": "make verify-changed BASE=8ed86c438 at FINAL commit", "exit": 0, "why": "green: 26 files selected, 387 passed, 1 skipped, 432.3 s"}
{"t": "~00:51", "stamp": "observed", "cmd": "make tip-audit at FINAL commit", "exit": 1, "why": "69/70; only red = suite receipt (lander's); 0 of 4 walls stale, tree clean"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md`; created `/tmp/wt-pfr` from `origin/land/final5` = `8ed86c438`
(already at the brief's tip); read `test_product_facts.py`. The brief's premise about *where* the 3 new
facts were was **false**: it guessed `cost.py`/`selection_runs`/`verify_selection`/`cut`. Counting put them
in `selector_closure.py` docstrings added by `lane/blind-selection-edges-pass2`, which the brief did not
name. The rule and pin numbers were right (96, grown to 99).

## 2. The recon that paid, and the recon that did not

- Paid: a 15-line python counter over the 3 roots gives 48 / 2 / 99 and prints per-file counts;
  `selector_closure.py` held 9 of the 99 and 84 lines were added in `480625e49..c0ca5ef29`.
- Paid: a per-commit counter over first-parent history gave 96 at `480625e49` → 99 at `c0ca5ef29`;
  `git log 480625e49..c0ca5ef29 -- selector_closure.py` named `fad2a7933`, `ab9dbecf1` and the merge
  `c0ca5ef29` (land-q60).
- Paid: `git show c45199710` showed the precedent honest fix — reword a docstring/comment
  (`backend/app/config.py` → `app.config.Settings`), lower the pin 147 → 146; never widen the regex.
- Bought nothing: `make find TERM=product_fact` (0 concepts), `make explain ARGS=test_product_facts`
  (no gate id), `make cost` (exit 2, memory lake empty), `make reds` (timeouts), `make verdict` with the
  default base (origin/main merge-base, 1 257 files, 300 s timeout).

## 3. Decisions, and what decided them

- **Reword the docstrings; no adapter key, no pin move.** The three strings are prose examples of the
  `[[visibility.data_edges]]` seam; the code already reads `[visibility]` from `harness/harness.toml`.
  Edits: `evidence/` prefix dropped to `(a projection's \`census.json\`, say)`; `scripts/impact.py` →
  `the impact graph`; `scripts/tests/test_blind_inventory.py` → `the blind-inventory pinning test`.
  Reverse cost: 3 lines.
- **Leave the 6 pre-existing matches in `selector_closure.py`** — out of scope per the brief; count stays 96.

## 4. Dead ends, with their price

- `make verdict` with no `BASE`: 300 s, exit 2, because it used origin/main's merge-base (1 257 files);
  with `BASE=8ed86c438` it ran in ~2 min. Always pass the lane base.
- `make lanes LANE=lane/product-facts-red` → exit 2 (no `/` in lane names).
- `make reds` killed at 240 s twice before a later background retry finished (exit 1: 22 pre-existing
  open reds + 1 expired acceptance `capacity-module-missing`; `evidence/reds.jsonl` untouched here).
- **The worklog commit moved the census** (tip-audit records 32 → 33) and the first `verify-changed` at the
  final commit went red on `scripts/tests/test_projection_census.py` (`74, 26, 4, 12, 32` vs the census's
  `75, ..., 33`) until `docs/projection-layer-design.md` §6 was re-quoted (row + `84 + 82 + 75 + 44 = 285`
  sum line), ~10 min. Prior worklog commits (c5e9f4860) did the same walk.

## 5. What I could not find

- What `make cost` needs to price `pytest harness/tests`: a fresh worktree's memory lake
  (`.cache/tdt-visibility/memory.jsonl`) is empty, 81/81 files `UNKNOWN`, exit 2. Filling it
  (`make cost ... --record` / `scripts/mem_profile.py`) was not run; I used the suite's own 225.12 s.
  A useful printout would be: the lake path + "run `make cost ... --record` once".

## 6. Where I waited

- `make verdict` default base: 300 s (tool timeout). `make reds`: 240 s (tool timeout). `pytest
  harness/tests -q`: 225.12 s alone, as the brief required. `verify-changed` twice: 230 s and 432 s.

## 7. What I would delete, and what I would keep

- **Delete:** the second home for pin counts in `docs/harness/FRAMEWORK.md` §11 prose (147 / 146 quoted
  beside the test's own constants) — the test is the owner; prose drifts silently. (Kept accurate: 96 =
  48 + 2 + 96, sum 146.)
- **Keep:** the two-direction assertion in `test_product_facts.py` (`grown`/`fell`, `(pinned, measured)`
  dict) — it named the directory and both numbers in one line. Also `scripts/rederive.py`: it named the one
  stale wall (scenarios) at the new sha and re-read it green in 4.8 s.

## 8. What I would tell the next lane, in three lines

- Count first: a 15-line python script prints the exact file:line; then
  `git diff <old> <new> -- harness/bin/tdt_test_visibility` names the lane in a minute. The brief's example
  strings were wrong.
- The honest fix for a docstring fact is a reword that drops the product path (precedent `c45199710`), never
  a pin bump; put the literal back and watch it red (96, 97) before you commit.
- `make verdict BASE=<lane base>`: any `tdt_test_visibility` change is in the `[lake]` declared list so
  verdict exits 2 UNKNOWN by design — `make verify-changed BASE=<base>` is the lane answer, and committing
  the worklog moves the census, so re-derive and re-quote §6 before the final `verify-changed`.

## 9. Honest numbers

- Saved **~1 134 s** (`evidenced`: `verify-changed` 230 s / 432 s vs HEAD's measured verify-fast 1 364 s;
  the lane did not start verify-fast).
- Lost **540 s** (`evidenced`: two tool timeouts, verdict 300 s + reds 240 s; neither is a brief check).
- Lost **~600 s** (`evidenced`: the worklog census bump reddened §6; re-derive + re-quote + a 408 s
  verify-changed run to see it).
- Lost **~120 s** (`evidenced`: the slashed lane-name claim, exit 2).
- Total lost attributed: **~1 260 s** (evidenced), almost all from worklog/evidence side effects rather
  than the fix itself.

## 10. Tools I did not use, and why

- `make find` — not_found (ran `TERM=product_fact`; 0 concepts).
- `make explain` — not_found (no gate id `test_product_facts`).
- `make cost` — not_known (ran; exit 2, memory lake empty).
- `make verdict` — blocked (`BASE=8ed86c438` exit 2 UNKNOWN: `[lake]` declared-list escalation to verify-fast).
- `make reds` — blocked at first (240 s timeout); background retry exit 1 with pre-existing ledger reds.
- `make lanes` — used (claim; slashed lane name rejected).
- `make tip-audit` — used (69/70; the one red is the suite receipt, the lander's).
- `make verify-changed` — used (green at the final commit: 26 files, 387 passed, 1 skipped).
- `make land-suite` — not_run (the lander's; brief forbids it in a lane).
- `make verify-fast` — not_run (a lane never starts it; the [lake] escalation is a question for the owner).
