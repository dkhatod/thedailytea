# STATE — lane/test-value-queue

**Base:** `941748db6` (`land/final5`, rebased 16 Dec pass 3). **HEAD:** see `git log -1`. **Unpushed.**

**Next:** land-gate/merge by the owner. Verified at the rebased tip (all below exit 0):

    uv run pytest scripts/tests/test_value_report.py scripts/tests/test_taxonomy*.py \
        scripts/tests/test_test_value*.py scripts/tests/test_projection_census.py -q   # 74 passed
    make test-taxonomy ARGS=--check      # green (cost signal present, 214/416 rows priced)
    make tip-audit ARGS=--require-tip    # 60/60, 0 stale
    uv run ruff check . ; ruff format --check . ; uv run pyrefly check   # 0 / 0 / 0
    uv run python scripts/check_sizes.py --changed land/final5   # 8 files, 0 over budget

**Pass 2 fixed the two blind-review findings.** (1) The committed queue had been regenerated
without the shared lake: all 416 rows `seconds: null`, `signals.cost` ABSENT (92 -> 0 durations).
Regenerated with the shared `--lake`/`--memory`
(`/Users/dkat/Documents/cs/tea-pgstack/.cache/tdt-visibility/visibility.duckdb`,
`.../memory.jsonl`): **214 of 416 rows carry a duration**, cost present, ranked dearest-first
(4.10 s, 1.82 s, ...). `test_taxonomy.check` now reds when `signals.cost.present` is not true or
0 rows carry a duration; `--queue` refuses (exit 2) if cost is ABSENT; `--memory` added to
`test_taxonomy.py`. (2) `render_deletion_queue` marks a replacement that is itself queued as
`(itself queued)` (12 rows in the committed queue; the brief said 4).

**Pass 3 fixed the two over-claiming doc sentences and rebased onto `land/final5` `941748db6`.**
(1) `docs/test-taxonomy.md` now says `--deletion-queue` shows the live rows *before* the taxonomy's
detector gate (503 today -> 416 committed: 148 redundant + 355 unproven live; the 87 extra are
unproven rows the gate drops). (2) `docs/test-value.md` now says `(itself queued)` marks a
replacement in the queue and the chain is followed by reading that row (9 of today's 12 end at a
queued `unproven` row with no replacement named, not a named keeper). Census re-derived on the
base: tip-audit consumer row 40/24/3/10/3 -> 41/24/3/10/4 and §6 sum 237 -> 238. Walls re-read
at `4271cf148` (all four green: sabotage 38/38, knob-proofs 17/17, scenarios 49 cases, parity 76
passed); tip-audit 60/60, 0 stale at the tip.

**What changed.**

- `scripts/test_value.py --deletion-queue` (parsed in `test_value.py`, rendered by
  `value_report.render_deletion_queue`) prints only `redundant` and `unproven` rows with rule,
  evidence and the named replacement candidate (or `none named`); load-bearing/declared/unmeasured
  are never queued. Nothing is deleted by it.
- One genuinely redundant test deleted from `backend/tests/test_layout_height.py` (the legacy
  height test) as a body-identical duplicate of `test_the_default_preset_is_valid` in
  `backend/tests/test_layout_service.py`
  (both `validate_layout(DEFAULT_LAYOUT)`; a third copy remains in `test_layout_look_width.py`).
  Its `KNOWN_UNASSERTED` census entry was removed. `PINNED` in `scripts/test_taxonomy.py` fell
  `417 -> 416`; the committed queue must match.
- Docs updated: `docs/test-value.md` (queue mode), `docs/test-taxonomy.md` (first pin fall);
  after the rebase `evidence/projection/census.json` and `docs/projection-layer-design.md`
  re-derived (value_report.py 311 lines, `render_deletion_queue` 33, census test 10 passed).

**Queue regenerated.** `harness/report/test-taxonomy-queue.json` now carries count 416, pinned 416,
redundant 148, unproven 268 (`weak_evidence` 201, cuts 416/215/83/19). Re-collection read 9111
nodeids, so the denominator's `judged_tests` moved 8885 -> 9111 independently of the deletion; the
queue count moved only by the deleted row.
