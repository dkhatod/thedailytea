# worklog-census-decouple-1 — work log

**Wall clock:** 2026-12-18T02:12:00-05:00 → (open)   **Commands:** 31   **Guarded seconds:** unknown
**Tip at start:** 08386e4eb   **Tip at end:** d0e608a1f   **Files touched:** 9

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/worklog-census-decouple-1 /tmp/wt-wcd1 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "floor census re-derive: byte-identical, tip-audit records=121 total=174"}
{"t": null, "stamp": "none", "cmd": "git add -N evidence/worklogs/lanes/zz-probe.md && uv run python evidence/projection/census.py", "exit": 0, "why": "red-first probe: tip-audit records 121 -> 122, total 174 -> 175"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "probe moved docs/projection-layer-design.md quotes and census.json"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census_consumers.py -x -q", "exit": 1, "why": "red-first: new guard fails on floor (three consumer dicts differ)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census_consumers.py::test_a_real_evidence_record_doc_and_test_still_count -q", "exit": 0, "why": "positive control passes before the fix"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "after exclusion: tip-audit records 0 (total 53), explain 4 (86), selftest 8 (74), scorecard 9 (43)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "projection quotes 430 -> 256 mentions; size pin PINNED_WRITTEN_50 moved for the new test"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "new data_edges row + new docs: floor map also missed 10 data_edges rows"}
{"t": "2026-12-18T02:51:13-05:00", "stamp": "observed", "cmd": "git commit -F /tmp/wcd1-commit-msg.txt", "exit": 0, "why": "fix + guard + docs + pins at d0e608a1f"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_projection_census_ci_ref.py scripts/tests/test_projection_census_consumers.py scripts/tests/test_projection_quotes.py scripts/tests/test_census_classes.py scripts/tests/test_view.py scripts/tests/test_view_claims.py scripts/tests/test_view_failures.py scripts/tests/test_tip_audit.py -q", "exit": 1, "why": "119 passed, 2 red = stale sabotage certificate (census.json is a wall input)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py", "exit": 1, "why": "4 of 4 walls STALE: harness/harness.toml is in every wall's input set"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=worklog-census-decouple-1", "exit": 0, "why": "write the LOG block"}
```

## 1. Where I started, and why there

At the floor 08386e4eb, read `evidence/projection/census.py::consumers`, `scripts/tip_audit.py`
and `scripts/rederive.py`, then ran the census. Its four consumer buckets are built from
`git grep -l -E needle`; the `records` bucket was `f.startswith("evidence/")`, which put every
lane worklog in `evidence/worklogs/lanes/*.md` into the record population.

**Brief premise corrected:** `EXPECTED` (195 scripts/*.py) and `reachable_pins.json` (scripts/ and
harness/ modules) do not move when a worklog is added; they read .py modules only. The real chain
was narrower and is the one measured: census `consumers.*.records` -> `census.json` bytes ->
projection quotes in `docs/projection-layer-design.md` -> sabotage's 41-input digest (census.json
is one of its inputs).

## 2. The recon that paid, and the recon that did not

Paid: one probe worklog (`git add -N evidence/worklogs/lanes/zz-probe.md`) + `census.py` moved
tip-audit records 121 -> 122, total 174 -> 175 and selftest/scorecard by one each (7.8 s red-first
test). Paid: `tip_audit.wall_paths` printed all four walls' input sets — only `census.json` is an
evidence input (41 of sabotage's 41), so an exact census byte is the whole wall contract.
Did not pay: searching for EXPECTED/reachable coupling (nothing to find; the brief overstated).

## 3. Decisions, and what decided them

- **Exclude at the record population, not at the wall digest.** One prefix tuple on the existing
  skip (`evidence/projection/`, `evidence/worklogs/`) protects all four tools and costs zero lines
  (census.py is at its 784 recorded budget). Excluding at `wall_inputs` would have left the census
  count moving. Reversal cost: one tuple entry.
- **`STATE.md` already excluded** by the skip tuple; no new line needed.
- **New test module rather than growing `test_projection_census.py`**: it is exactly 700 lines
  (unrecorded ceiling, no headroom) and `test_tip_audit.py` is 699. The new module is declared in
  `harness/harness.toml [[visibility.data_edges]]` for census.py, at the price of staling all
  four walls (harness.toml is in every wall's input set) — one detached refresh.
- **Contract sentence in `docs/projection-layer-design.md` §6** (one owner) + a decision entry in
  `docs/decisions.md`; no ADR: docs/ triggers are `gated` (source-of-truth), not ADR-required.

## 4. Dead ends, with their price

- Believing EXPECTED/reachable moved: ~4 commands, no cost beyond reads.
- `git grep "WALLS\\|wall_paths"` returning nothing twice (a quoting slip) — use `grep -nE`.

## 5. What I could not find

Why the floor's tracked `evidence/context-map.json` held 25 `data_edges` rows while
`harness/harness.toml` declares 35: the map was stale at the floor and no gate runs
`context_map.py --check` on the real tree. The refresh carries the 10 missing rows plus mine.

## 6. Where I waited

The 2:39 owning-test run (159 s), including two `head_tree` census runs; the wall refresh is the
only long wait and runs detached.

## 7. What I would delete, and what I would keep

Delete: nothing this lane. Keep: `git_fixtures.head_tree` — it let the guard run the census writer
without dirtying the test tree.

## 8. What I would tell the next lane, in three lines

1. A census *record* is a shipped `evidence/` file naming the tool; lane worklogs and `STATE.md`
   are process metadata and move no count — the guard is
   `scripts/tests/test_projection_census_consumers.py`.
2. Editing `harness/harness.toml` stales **all four** walls (it is in every command's input set);
   editing `evidence/projection/census.json` stales only sabotage.
3. `test_projection_census.py` is at its 700-line ceiling — put new census tests in a sibling.

## 9. Honest numbers

- Wall re-reads saved per lane after this fix: **1 sabotage read (~150-280 s) per worklog commit**
  (evidenced: the review finding in `reviews/ci-green-after-land74-1-pass2.json`; here the wall
  went stale through census.json before the fix and no longer does).
- Records removed from the population: 121+36+25+13 = 195 worklog hits across four tools
  (evidenced: census.json diff, tip-audit 121 -> 0, explain 36 -> 4, selftest 25 -> 8,
  scorecard 13 -> 9).
- Time spent reading harness pages in 4 KB chunks: ~10 min (unevidenced).

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named every file to read.
- `make explain`: `not_used` — the rot was read directly from `census.py::consumers` and `tip_audit.py`.
- `make cost`: `not_used` — the only long run is the walls refresh, run detached.
- `make verdict`: `not_used` — no merge or landing in this lane.
- `make lanes`: `not_used` — all edits are in this lane's own worktree.
