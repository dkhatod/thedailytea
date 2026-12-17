# product-facts-red — work log

**Wall clock:** 2026-12-16T23:29 → ~00:15 (46 min)   **Commands:** ~25   **Guarded seconds:** known for the receipted runs; unknown for interactive probes
**Tip at start:** 8ed86c438   **Tip at end:** see `git log -1`   **Files touched:** 4 (selector_closure.py, STATE.md, scripts/tip_stamps.json, this worklog)

## LOG

```jsonl
{"t": "~23:29", "stamp": "observed", "why": "lane start: git coworktree add -b lane/product-facts-red /tmp/wt-pfr origin/land/final5 at 8ed86c438"}
{"t": "~23:32", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_product_facts.py -q", "exit": 1, "why": "base red: {'harness/bin/tdt_test_visibility': (96, 99)}"}
{"t": "~23:35", "stamp": "observed", "cmd": "python3 /tmp/count_pf.py (PRODUCT_FACT per file over the three roots)", "exit": 0, "why": "48 core / 2 bin top / 99 tdt; selector_closure.py 9 of 99"}
{"t": "~23:36", "stamp": "observed", "cmd": "make lanes CLAIM=harness/bin/tdt_test_visibility/selector_closure.py LANE=product-facts-red", "exit": 0, "why": "claim (a slashed lane name is rejected, exit 2)"}
{"t": "~23:47", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_product_facts.py -q", "exit": 0, "why": "green after rewording the 3 new facts (counts 48/2/96)"}
{"t": "~23:48", "stamp": "observed", "cmd": "mutation: restore `evidence/` literal -> pytest test_product_facts.py; revert", "exit": 1, "why": "red (96, 97) on the literal; green again after revert"}
{"t": "~23:52", "stamp": "observed", "cmd": "uv run pytest harness/tests -q", "exit": 0, "why": "1092 passed, 1 skipped, 225.12 s (was 1 failed at base)"}
{"t": "~23:54", "stamp": "observed", "cmd": "make check-sizes-changed BASE=8ed86c438", "exit": 0, "why": "1 changed file, 0 over budget; selector_closure.py 687/700"}
{"t": "~23:55", "stamp": "observed", "cmd": "uv run python scripts/static_delta.py --base 8ed86c438", "exit": 0, "why": "PASS — 0 introduced, 0 pre-existing, 0 fixed"}
{"t": "~23:56", "stamp": "observed", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 8ed86c438", "exit": 0, "why": "no seam touches detected"}
{"t": "~23:57", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins unchanged; scenarios wall stale at e9f11feed, re-read 49 cases 4.8 s"}
{"t": "~23:59", "stamp": "observed", "cmd": "make tip-audit", "exit": 1, "why": "69/70; only red = suite receipt stale (the lander's, per brief)"}
{"t": "~00:06", "stamp": "observed", "cmd": "make verify-changed BASE=8ed86c438", "exit": 0, "why": "25 test files selected, 377 passed, 1 skipped, 230 s"}
{"t": "~00:11", "stamp": "observed", "cmd": "make verdict BASE=8ed86c438", "exit": 2, "why": "UNKNOWN: selector_closure.py is in the [lake] declared list -> escalates to verify-fast (not run in a lane)"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md`, created `/tmp/wt-pfr` from `origin/land/final5` = `8ed86c438`
(fetch first; already at the brief's tip), and read `test_product_facts.py`. The brief's premise about
*where* the 3 new facts were was **false**: it guessed `cost.py`/`selection_runs`/`verify_selection`/`cut`
strings. Counting, as the brief itself said to do, put them in `selector_closure.py` docstrings added by
`lane/blind-selection-edges-pass2` — a lane the brief did not name. The brief's rule text and pin numbers
were right (96, grown to 99).

## 2. The recon that paid, and the recon that did not

- Paid: a 15-line python script over the three roots counting `PRODUCT_FACT` gives 48 / 2 / 99 and prints
  per-file counts; `selector_closure.py` alone had 9 matches with 84 new lines between `480625e49` and
  `c0ca5ef29`.
- Paid: a per-commit counter over first-parent history of `harness/bin/tdt_test_visibility` showed 96 at
  `480625e49` → 99 at `c0ca5ef29`; `git log 480625e49..c0ca5ef29 -- selector_closure.py` named the two
  commits (`fad2a7933`, `ab9dbecf1`) and the merge (`c0ca5ef29`, land-q60, blind-selection-edges-pass2).
- Paid: `git show c45199710` showed the precedent honest fix — a docstring/comment was **reworded**
  (`backend/app/config.py` → `app.config.Settings`) and the count fell 147 → 146; the pin was lowered, not
  the regex widened.
- Bought nothing: `make find TERM=product_fact` (0 concept matches), `make explain ARGS=test_product_facts`
  (no such gate id), `make cost CMD='pytest harness/tests' ARGS='--cap 2000'` (exit 2, memory lake empty),
  `make reds` (timed out, 2 × ≥240 s), `make verdict` with the default base (compared against
  origin/main's merge-base: 1 257 changed files, 300 s timeout).

## 3. Decisions, and what decided them

- **Reword the docstrings; do not add an adapter key and do not move a pin.** The three strings are prose
  examples of the `[[visibility.data_edges]]` seam; the code already reads that table from
  `harness/harness.toml` (`[visibility]`), so no runtime path was hard-coded. Example: `evidence/` prefix
  dropped to `(a projection's \`census.json\`, say)`; `scripts/impact.py` → `the impact graph`;
  `scripts/tests/test_blind_inventory.py` → `the blind-inventory pinning test`. Reverse cost: 3 lines.
- **Leave the 6 pre-existing matches in `selector_closure.py` alone** — the brief excludes anything beyond
  the offending facts, and the count stays 96.

## 4. Dead ends, with their price

- `make verdict` with no `BASE`: 300 s and exit 2, because it used the origin/main merge-base (1 257 files
  changed); reran with `BASE=8ed86c438` in ~2 min. Always pass the lane base.
- `make lanes ... LANE=lane/product-facts-red` → exit 2: lane names reject `/`; `product-facts-red` is the
  accepted form.
- `make reds` never returned: killed at 240 s (first attempt was hidden behind the 300 s verdict timeout);
  not one of the brief's checks, so left unfinished rather than re-run unbounded.

## 5. What I could not find

- What `make cost` needs to price `pytest harness/tests`: in a fresh worktree the memory lake
  (`.cache/tdt-visibility/memory.jsonl`) is empty and 81/81 files are `UNKNOWN`, exit 2. The command that
  fills it (`make cost CMD='...' ARGS=--record` / `scripts/mem_profile.py`) was not run. I used the full
  suite's own measured wall clock (225.12 s) instead. A useful tool printout: the lake path with "run
  `make cost ... --record` once, ~N s".

## 6. Where I waited

- `make verdict` default base: 300 s (tool timeout). `make reds`: 240 s (tool timeout, twice counted as
  one wait). `uv run pytest harness/tests -q`: 225.12 s, run alone as the brief required.

## 7. What I would delete, and what I would keep

- **Delete:** the second home for the pin counts in `docs/harness/FRAMEWORK.md` §11 prose (147 / 146
  quoted beside the test's own docstring and constants). The test is the owner; the prose drifts silently
  when a lane edits one and not the other. (I kept it accurate: the count is 96 = 48 + 2 + 96 sum 146.)
- **Keep:** the two-direction assertion in `test_product_facts.py` (`grown` / `fell`) and its `(pinned,
  measured)` dict — it named the exact directory and both numbers in one line. Also keep
  `scripts/rederive.py`: after the fix it named the one stale wall (scenarios) at the new sha and re-read
  it green in 4.8 s.

## 8. What I would tell the next lane, in three lines

- Count first: a 15-line python script over the three roots prints the exact file:line; then
  `git diff <old> <new> -- harness/bin/tdt_test_visibility` names the lane and commits in a minute. The
  brief's example strings were wrong.
- The honest fix for a docstring fact is a reword that drops the product path (precedent `c45199710`),
  never a pin bump; put the literal back and watch it red (96, 97) before you commit.
- `make verdict BASE=<lane base>`; any `tdt_test_visibility` change is in the `[lake]` declared list so
  verdict is exit 2 UNKNOWN by design — `make verify-changed BASE=<base>` (25 files, 230 s) is the lane's
  answer, and `pytest harness/tests -q` (225 s alone) is the brief's.

## 9. Honest numbers

- Saved **~1 134 s** (`evidenced`: `verify-changed` run `20261217T044434-31dd4ac87f` 230 s vs HEAD's
  measured verify-fast 1 364 s; the lane did not start verify-fast).
- Lost **540 s** (`evidenced`: two tool timeouts, `make verdict` 300 s + `make reds` 240 s), both from
  verbs not in the brief's checks.
- Lost **~2 min** on the first `make lanes` claim with a slashed lane name (`evidenced`: exit 2).
- Total lost attributed: 540 s + ~120 s (`evidenced`/approx).

## 10. Tools I did not use, and why

- `make find` — not_found (ran `TERM=product_fact`; 0 concepts).
- `make explain` — not_found (no gate id `test_product_facts`; gate ids are quality gates, this is a unit test).
- `make cost` — not_known (ran with `CMD='pytest harness/tests' ARGS='--cap 2000'`, exit 2: memory lake
  empty, 81/81 files unknown).
- `make verdict` — blocked (`BASE=8ed86c438` exit 2 UNKNOWN: selector_closure.py is in the `[lake]`
  declared list and escalates to verify-fast, which a lane never runs).
- `make reds` — blocked (timed out at 240 s; not completed).
- `make lanes` — used (claim; slashed lane name rejected).
- `make tip-audit` — used (69/70; the one red is the suite receipt, the lander's).
- `make verify-changed` — used (green, 25 files, 377 passed, 1 skipped).
- `make land-suite` — not_run (the lander's; brief forbids it in a lane).
- `make verify-fast` — not_run (a lane never starts it; the [lake] escalation is a question for the owner).
