# Work log — curated-template-wins-fix-1-pass2

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
```

**Lane:** `curated-template-wins-fix-1-pass2` · **Started:** `29943ebb6` (`lane/curated-template-wins-fix-1`)
· **Worktree:** `/tmp/wt-ctwf1p2` · docs-only pass-2 closing the two blockers in
`reviews/curated-template-wins-fix-1.json`; no production code changed.

## Blocker 1 — stale symbol names

* `docs/composition-engine.md` §3 named the gate's helpers as `_filler`, `_opening`. The gate calls
  `flow/template_offers.py::filler_for` and `opens` (`pour_page._filler` is unrelated; ADR-0088 am38
  already named them correctly). Now says `filler_for`, `opens`.
* `backend/app/curated/flow/search.py` docstring said `offers` is `deskflow.template_offers`;
  `deskflow` has no `template_offers`. Now `flow/template_offers.py::template_offers` (the module
  `search.py` already imports it from).

## Blocker 2 — budget-denominator wording

* ADR-0088 am38 Decision §2 said the denominator adds "(offered names × scale steps)". The code
  (`flow/arrange.py:152`) and this lane's test (`test_curated_walk_templates.py:81`) add
  `sum(len(names) for names in templates_for(seed).values()) * len(steps)` — the **blind**
  `templates_for(seed)` format names × steps (4 on quiet phone, 12 on heavy phone), not the gated
  offers. ADR now states that, with the two measured counts.
* Mirrors corrected to the same truth: `docs/composition-engine.md` (candidate-budget denominator
  clause), `docs/decisions.md` (19 December correction entry), and the
  `test_curated_walk_templates.py` docstring (comment only, no assertion change).

## Followups (recorded, no code change)

1. **Telemetry stage omitted** — `arrange.walked` calls `search.templates` between the
   `compose.arrangements` and `compose.crowns` timed blocks with no `timed(on_stage, ...)`
   wrapper, so stage totals exclude template time; `test_telemetry_stages.py` still asserts seven
   active families. Owner: lane/telemetry owner.
2. **Size cliffs at 100 %** — arrange 279/279, deskflow 663/663, search 344/344, templates 249/249;
   the next flow edit to any reddens `check_sizes`. Owner: next flow lane / land-79 train owner.
3. **`evidence/context-map.json` not in `land_train.DERIVED`** — merging this lane with land-79
   candidates conflicts there and the train stops (foreign); add it to rederive/land_train.DERIVED
   or regenerate at train tip. Owner: manager + land-79 train owner.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the blocker sites were named by line and grep found the remaining mirrors.
- `make explain`: `not_used` — the red gates were the two review Python one-liners, both reproduced.
- `make cost`: `not_used` — docs-only pass; `git diff --stat` is 5 files, 22 insertions, 18 deletions.
- `make verdict`: `not_used` — no test red; static gates only.
- `make lanes`: `not_used` — all edits are in this lane's own worktree.
