# floor-land-check-sizes-base — work log

**Wall clock:** 2026-12-17T11:04:38-05:00 → (open)   **Commands:** 18   **Guarded seconds:** ~170 s walls + ~124 s verify-changed
**Tip at start:** 4be8047f5   **Tip at end:** 37a101bbd   **Files touched:** 13

## LOG

```jsonl
{"t": "2026-12-17T11:04:38-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~10:40", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 4be8047f5", "exit": 2, "why": "reproduce q67 refusal at HEAD==BASE"}
{"t": "~10:41", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 4be8047f5 --base 4be8047f5", "exit": 0, "why": "reproduce the intended vacuous green"}
{"t": "~10:50", "stamp": "derived", "cmd": "git coworktree add -b lane/floor-land-check-sizes-base /tmp/wt-fcsb origin/land/final5", "exit": 0, "why": "lane worktree at 4be8047f5"}
{"t": "~10:55", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_land_check_sizes.py -q", "exit": 1, "why": "red first: 3 failed (argv lacked --base; real HEAD==BASE sizes exited 2)"}
{"t": "~11:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_check_sizes.py -q", "exit": 0, "why": "green after land_check --base fix"}
{"t": "~11:05", "stamp": "observed", "cmd": "make verify-changed BASE=4be8047f5", "exit": 2, "why": "first run: 4 tip_audit wall failures (stale certificates, pin reachable 305 vs 304)"}
{"t": "~11:10", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 1, "why": "census land_check 583->589; reachable live 304->305, manual row land_gate healed"}
{"t": "~11:15", "stamp": "observed", "cmd": "make walls-refresh / rederive on clean tree", "exit": 0, "why": "walls re-read: sabotage red 46/47 baseline (blind pin 18 vs healed land_gate)"}
{"t": "~11:25", "stamp": "observed", "cmd": "uv run python scripts/sabotage.py --strict-coverage", "exit": 2, "why": "BASELINE RED blind-inventory-pin-ratchet after blind_pins lowered 18->17 (anchor drifted)"}
{"t": "~11:40", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls-refresh after anchor fix: sabotage 47/47 green at 29cdcd85c"}
{"t": "~11:50", "stamp": "observed", "cmd": "make verify-changed BASE=4be8047f5", "exit": 0, "why": "green: 345 passed, 0 failed, 1 skipped; static 8.4 s + tests 113.1 s"}
```

## 1. Where I started, and why there

The brief's premise was exact: `scripts/land_check.py:410` built the sizes stage as
`(python, "scripts/check_sizes.py", "--changed", base)` with no `--base`. I reproduced the
refusal at `4be8047f5` in a clean tree (`--changed 4be8047f5` -> exit 2 "name a base to measure the
branch") and the intended green with `--base 4be8047f5` (exit 0 "vacuous: nothing changed").
`scripts/land_train.py` does not exist on this tree (`find` found nothing; only `land_check.py`
and `land_gate.py` match `scripts/land*.py`), a brief target to note, not a reason to stop.

## 2. The recon that paid, and the recon that did not

- Paid: `git grep -- "--changed" scripts/` found **four** other callers with the same missing flag:
  `land_gate.py` (`GATES`), `quick.py` (`stage_sizes`), `ops_queue.py` (`branch_gates`), and the
  Makefile targets `check-sizes-changed` and `verify-static-changed`. `verdict_sources.SIZES_COMMAND`
  already spelled `--changed {base} --base {base}`; the floor was the odd one out.
- Paid: `scripts/check_sizes.py` docstring item 6 and `lane_base` docstring: the refusal at empty
  diff with no `--base` is deliberate ("nothing measured"), and "the gate's floor and the lane's base
  are one ref" — so the caller fix is the honest one, not a check_sizes loosening.
- Paid: `scripts/size_budgets.json` showed `test_land_check.py` has no recorded row (ceiling 700);
  the new test file keeps `test_land_check.py` at 550 lines and `test_check_sizes_write_tree.py`
  at 49 lines (so it stays under the 50-line no-budget rule).
- Did not pay: assuming the wall warnings were mine; `test_tip_audit.py`'s four reds were stale
  certificates from my Makefile edit (all four walls list Makefile as an input) plus the reachable
  pin, and they resolved through `rederive.py` + `make walls-refresh`.

## 3. Decisions, and what decided them

- Fix `land_check.py` caller, not `check_sizes.py`: docstring item 6 explicitly refuses the
  no-base/no-claim/no-diff form; the floor has a base and must name it. Reversibility: one arg.
- Fix every other caller that passes a base to `--changed` without also passing it to `--base`:
  `land_gate` (`--changed {base} --base {base}`), `quick.stage_sizes`, `ops_queue.branch_gates`,
  Makefile `check-sizes-changed` via `$(if $(BASE),--base $(BASE))` (preserves the documented
  no-BASE refusal, fixes `BASE=<tip>` at HEAD==BASE), Makefile `verify-static-changed`
  (`--changed "$$base" --base "$$base"`). All are one-line argv changes; the floor's argv remains
  one owner in `land_check.run_checks`.
- New test file `scripts/tests/test_land_check_sizes.py` instead of growing the 550-line
  `test_land_check.py`: the brief allows it and the existing stubbed test never saw argv.
- Delete the healed `scripts/land_gate.py` rows (reachable manual + blind pin 18->17 + sabotage
  anchor 17): importing `land_gate` in the new test made it reachable/non-blind; the repo rule is
  "a row is deleted when its module heals", never add a row to quiet a count.

## 4. Dead ends, with their price

- Believed the `check_sizes --changed 4be8047f5` refusal could be fixed in `check_sizes.py` by
  treating an empty diff as green; reading the docstring (item 6) showed the refusal is the contract
  for a caller with no base. Cost: ~2 minutes, avoided weakening the refusal test.
- Believed the four `test_tip_audit.py` failures might be pre-existing on base; `_moved` showed
  all four walls moved only `Makefile` (and `quick.py` for parameter-proofs), i.e. my diff.
  Cost: ~3 minutes; fixed by re-reading exactly those walls.
- Hit `BASELINE RED blind-inventory-pin-ratchet` after lowering the blind pin; the sabotage entry
  hardcodes `"pinned": 18,`. Cost: one 143 s sabotage run + one 127 s refresh to find and fix.

## 5. What I could not find

`scripts/land_train.py` named in the brief does not exist on this tree. A `git grep` for callers
is the only inventory of `check_sizes --changed` users; there is no single constant all callers
import (verdict_sources owns the string for verdict, the Makefile/quick/ops_queue hand-spell it).
A tool that printed "every caller of `scripts/check_sizes.py --changed` and whether it passes
`--base`" would have made step 1 one command.

## 6. Where I waited

- `make verify-changed BASE=4be8047f5`: 113 s first run (red), 124 s second run (green) — the
  selection ran 21 files including the 10 s `test_blind_inventory.py` and 5 s tip-audit checks.
- `make walls-refresh` / `rederive.py` on a clean tree: 170 s (sabotage 116-137 s, parameter-proofs
  42 s, scenarios 4 s, parity 8 s), twice more for the blind pin and catalogue anchor.

## 7. What I would delete, and what I would keep

Delete: the hand-spelled `--changed <base>` in quick/ops_queue/Makefile could instead import one
helper from `verdict_sources.SIZES_COMMAND` — the duplication is what let three callers miss the
`--base` flag for so long.
Keep: `check_sizes.py`'s refusal when there is truly no base, claim or diff — it is what made this
defect visible instead of a silent vacuous green.

## 8. What I would tell the next lane, in three lines

- At an empty diff (`HEAD == BASE`), `check_sizes --changed <base>` refuses exit 2; pair it with
  `--base <base>` — the floor's sizes stage, `land_gate`, `quick`, `ops_queue` and the Makefile
  now all do.
- Adding a test file that imports a previously-unreachable script heals two pins (reachable manual
  row, blind pin count) and can move a sabotage anchor; run `rederive.py` on a clean tree and fix
  the pins before `make verify-changed`.
- A Makefile edit moves all four wall certificates (sabotage, parameter-proofs, scenarios, parity);
  `rederive.py` on a clean tree re-reads exactly the stale ones and signs them.

## 9. Honest numbers

- Red-first tests: `scripts/tests/test_land_check_sizes.py` (5 tests) failed on the old argv and
  pass on the fix; real HEAD==BASE through `run_checks` printed `size: green (vacuous: nothing
  changed)` exit 0 (evidenced: commit `5913dd489`, test run).
- `uv run python scripts/check_sizes.py --changed 4be8047f5 --base 4be8047f5` -> exit 0; without
  `--base` at an empty diff -> exit 2 (evidenced, transcript above).
- `make verify-changed BASE=4be8047f5`: 345 passed, 0 failed, 1 skipped, 124.2 s (evidenced, run
  `20261217T160200-e04dc8d7d2`).
- `static_delta --base 4be8047f5`: PASS, 0 introduced / 0 pre-existing (evidenced).
- Walls: sabotage 47/47 BITE green at `29cdcd85c`, parameter-proofs 17/17, scenarios 49 cases,
  parity 76 passed (evidenced, `tip_stamps.json`).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief already named the files; `git grep` was the exact inventory).
- `make explain` — not_used (read the docstrings and existing tests directly).
- `make cost` — not_used (each child was bounded and short; no wide gate run).
- `make verdict` / `make reds` — not_used (no unattributed red appeared after the wall refresh).
- `make lanes CLAIM=...` — not_used (claims were registered with `make lanes CLAIM=... LANE=...` at
  the start; output showed no owner conflict).
- `make land-suite` / `verify-fast` / `verify-full` — not_run (forbidden in a lane; the suite
  receipt red in `tip-audit --require-tip` is the lander's).
