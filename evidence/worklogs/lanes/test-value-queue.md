# test-value-queue — work log

**Wall clock:** 2026-12-16T08:26:57-05:00 → (open)   **Commands:** 2   **Guarded seconds:** unknown
**Tip at start:** bca8fb2f4   **Tip at end:** see `git log -1`   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-16T08:26:57-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git reset --hard land/final5", "exit": 0, "why": "base moved to 5b03b700fd while work started"}
```

## 1. Where I started, and why there

`land/final5` already carried P2's two halves under `scripts/test_taxonomy.py`:
`harness/report/test-taxonomy-queue.json` (417 rows: 149 redundant, 268 unproven) with a
`PINNED` ratchet in `scripts/test_taxonomy.py` (history 22 → 34 → 208 → 417, never a fall).
`make test-value --report` printed classes and rows but no queue mode; `--prune-candidates`
ranked value-free rows without rule/replacement.

## 2. The recon that paid, and the recon that did not

Paid: `grep` of `docs/test-taxonomy.md` + `PINNED` showed the queue and ratchet already existed,
so the missing proof pieces were (a) a `--deletion-queue` view on `test-value` and (b) a first
pin fall. AST body hashing across `backend/tests` found the only body-identical test group in the
tree: three copies of `validate_layout(DEFAULT_LAYOUT)` (two queued rows + one non-queued).
Did not pay: diffing function bodies by name; names differ so the first hash found 0 duplicates.

## 3. Decisions, and what decided them

- Rendering went in `scripts/value_report.py` (formatting owns rendering; `test_value.py` was at
  684/700 lines). `test_value.py` only gains a flag and dispatch (692 lines, budget ceiling 700;
  no entry in `scripts/size_budgets.json`).
- Deleted one exact duplicate rather than forcing a count fall on a weak `subset` row: 149 of
  149 queued redundant rows are `subset`, none `twin`, and 201/417 rest on one mutant. The
  duplicate's replacement is `test_the_default_preset_is_valid`; a third copy remains.
- The deleted test was in `KNOWN_UNASSERTED`; removing it from that frozen census is required
  for `test_the_suite_can_fail.py`.

## 4. Dead ends, with their price

Searching for a twin pair in the queue: none (all 149 redundant are `subset`). Searching for
duplicate bodies with the full-function hash: 0; body-only hash found the group.

## 5. What I could not find

No twin pair in the committed queue; no already-lowered pin in history (22→34→208→417 only).

## 6. Where I waited

On the nodeid collection (`value_signals.collect`, 0.9 MB) to regenerate the committed queue
after the deletion; the queue file itself is committed and the ratchet reads it without the cache.
Regenerated queue: count 416, pinned 416, redundant 148, unproven 268, weak_evidence 201, cuts
416/215/83/19; `test_taxonomy --check` green, 184 owning tests passed.

## 7. What I would delete, and what I would keep

Deleted `test_layout_height.py::test_a_legacy_block_without_a_height_still_saves`. Kept the
other two identical copies because one is the default-preset test and one carries the legacy
docstring; one deletion proves the descent without removing the behaviour entirely.

## 8. What I would tell the next lane, in three lines

The deletion queue is committed in `harness/report/test-taxonomy-queue.json`; `make test-value
ARGS=--deletion-queue` is the live view (rule, evidence, replacement). The pin is 416 after the
first deletion; regenerate with `make test-taxonomy ARGS=--queue` only when collection exists.
Do not treat a `subset` row as a twin: 201 of 416 rest on one mutant of another file.

## 9. Rebase onto current `land/final5` (16 Dec, continuation)

Fetched: `origin/land/final5` = `ec681a919` (12 commits ahead of the cut base `5b03b700fd`).
Rebased the 3 commits; two conflicts-free, the third (`chore(walls)`) conflicted only in the
generated `scripts/tip_stamps.json` — resolved by taking the base bytes and re-reading at the new
tip with `make walls-refresh` (bytes dropped as empty, certificates re-recorded in the new commit).

Re-derived at the rebased tip `369634e09` (before the final commit):
- `uv run python scripts/test_taxonomy.py --queue` + `--check`: **green**, count 416, PINNED 416
  (redundant 148, unproven 268; weak_evidence 201; cuts 416/215/83/19). Base's new tests
  (`backend/tests/test_curated_cover_census.py`, `scripts/tests/test_adoption.py`) added **no**
  queued row; the only JSON diff after regeneration was the `generated` stamp, so the committed
  queue is byte-equivalent.
- `evidence/projection/census.py`: re-derived (value_report.py 261 → 311 lines, render
  `render_deletion_queue` 33; test_taxonomy 694 → 696; test_value 684 → 692; tip-audit consumer
  37/23/2/10/2) and `docs/projection-layer-design.md` numbers updated to match;
  `test_projection_census.py` 10 passed.
- Deleted duplicate: `backend/tests/test_layout_height.py::test_a_legacy_block_without_a_height_still_saves`
  is still gone on the rebased tip; base did not touch `test_layout_height.py` or `assertions.py`.
  Pin before `ec681a919` = 417, after = 416.
- `make walls-refresh`: sabotage red 36/38 guards (2 BASELINE RED), knob-proofs green 17/17,
  scenarios green 49 cases, parity red 2 pre-existing (`test_a_suppression_is_the_house_pattern_or_carries_a_reason`
  on `scripts/tests/test_view.py`, `test_no_file_under_scripts_gained_a_raw_runner` on
  `scripts/tests/suppression_ratchet.py` — both files untouched by this lane, red on the base).
- `make tip-audit ARGS=--require-tip`: 60/60, 0 red, 0 of 4 walls stale.

## 10. Pass 2 — the queue lost its cost signal; chains; rebase onto `45e0668f2` (16 Dec)

Blind review finding 1: the committed queue at `60bc3a900` was regenerated in a worktree whose
`.cache/` had no shared lake, so all 416 rows carried `seconds: null`, `signals.cost.present` went
`true -> false` and known durations dropped 92 -> 0 while the pin still held and the page still
claimed dearest-first ranking. Fix:
- `scripts/test_taxonomy.py`: `--memory` argument (passed to `test_value.measure` instead of the
  hard-coded default), and `--queue` refuses (exit 2, nothing written) when the cost signal is
  absent; `check()` calls `signal_gaps()` (new), which reds when `signals.cost.present` is not
  true or 0 rows carry a duration. Moved `signal_states` to `test_taxonomy_report.py` (it builds
  Signal objects from `value_signals`) to keep `test_taxonomy.py` under its 700-line ceiling.
- Red-before: on the committed 60bc3a900 file, `test_taxonomy.py --check` printed
  `RED the committed queue records signals.cost ABSENT ...` (exit 1) and the new owning tests
  failed (`test_a_queue_built_without_the_cost_signal_reds`,
  `test_the_committed_queue_carries_measured_durations`).
- Regenerated with `--lake .cache/tdt-visibility/visibility.duckdb --memory .../memory.jsonl`
  from `/Users/dkat/Documents/cs/tea-pgstack`: **214 of 416 rows priced** (was 0/416), cost
  `present: true`, 135 272 lake rows / 3 112 tests with a duration; dearest-first 4.10 s, 1.82 s.
  `--check` green; 0/416 -> 214/416 durations.

Finding 2: `value_report.render_deletion_queue` marks `replacement: <nodeid> (itself queued)`
when the named replacement is also a queue row (`_replacement_line`). **12 rows** in the
committed queue print the mark (not 4 — the committed queue holds 12 chains, including one of
depth 3 in `test_picture_scope_published_forms.py`). Test:
`test_a_replacement_that_is_itself_queued_is_marked` (red before, green after).

Finding 3: rebased onto `land/final5` `45e0668f2` (pin-collapse + parity fixes landed); conflicts
in STATE.md, `docs/projection-layer-design.md`, `evidence/projection/census.json`,
`scripts/tip_stamps.json` resolved by taking the base bytes and re-deriving.
- `uv run pytest scripts/tests/test_value_report.py scripts/tests/test_taxonomy*.py
  scripts/tests/test_test_value*.py scripts/tests/test_projection_census.py -q`: **74 passed**,
  exit 0.
- `uv run python scripts/test_taxonomy.py --check`: green, exit 0.
- `uv run python scripts/rederive.py`: census re-derived (value_report 320L, test_taxonomy 631L,
  test_taxonomy_report 568L, tip-audit consumers 40/24/3/10/3); doc numbers updated;
  `test_projection_census.py` 10 passed.
- `ruff check .` 0, `ruff format --check .` 0, `pyrefly check` 0 errors,
  `check_sizes.py --changed land/final5` 8 files 0 over budget.

## Pass 3 (16 Dec): the two over-claiming doc sentences, rebased onto 941748db6

Blind review: trustworthy with the stated gap — two doc sentences claimed more than the artifacts.

Measurement at the rebased tip (`scripts/test_value.py --deletion-queue --kill-maps
harness/report/sources/kill-map` with the shared lake/memory): **503 rows = 148 redundant + 355
unproven**; the committed queue holds **416 = 148 + 268**; the 87 difference is unproven rows the
taxonomy's detector gate drops. Of the 12 `(itself queued)` chains in the committed queue, **9**
end at another queued `unproven` row with `replacement: none named`; only **3** end at a named
keeper.

Fixes:
- `docs/test-taxonomy.md`: `--deletion-queue` shows every redundant/unproven row from the live
  measurement *before* the taxonomy's detector gate (503 today → 416 committed: 148 + 355 live,
  the 87 extra unproven rows dropped by the gate).
- `docs/test-value.md`: `(itself queued)` marks a replacement that is itself in the queue; the
  chain is followed by reading that row (9 of today's 12 end at a queued `unproven` row with no
  replacement named, not a named keeper).

Rebase onto `origin/land/final5` `941748db6`: conflicts in STATE.md (took the lane side) and
scripts/tip_stamps.json (took the base stamps, then refreshed). Census re-derived because the
base added a tip-audit record row: `tip-audit` 40/24/3/10/3 → **41/24/3/10/4**, §6 sum
`80 + 74 + 41 + 43 = 238 file mentions`. `make walls-refresh` at `4271cf148`: sabotage green
38/38 (95.8 s), knob-proofs 17/17 (48.2 s), scenarios 49 cases (4.3 s), parity 76 passed (9.2 s).

Checks (all exit 0 unless noted):
- owning tests (`test_value_report.py`, `test_taxonomy*.py`, `test_test_value*.py`,
  `test_projection_census.py`): **74 passed** (one intermediate run caught the stale census
  doc row — §6 still quoted 40/records 3 — fixed to 41/4, then 74 passed).
- parity trio: **76 passed**.
- `make test-taxonomy ARGS=--check`: green.
- `ruff check .` 0, `ruff format --check .` 0, `pyrefly check . <PYREFLY_EXCLUDES>` 0 errors
  (plain `pyrefly check .` without the Makefile's `harness-local/**` exclude reads untracked
  local review shots).
- `scripts/check_sizes.py --changed land/final5`: 17 changed files, 0 over budget, 0 over ceiling.
- `make tip-audit ARGS=--require-tip`: **60/60, 0 red, 0 of 4 walls stale**.
- `python scripts/report.py --check`: matches the tree.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
