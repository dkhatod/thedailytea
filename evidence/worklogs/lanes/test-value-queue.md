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
