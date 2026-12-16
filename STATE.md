# STATE — lane curated-prune-templates

**Lane:** `lane/curated-prune-templates` @ base `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-cpt` · **Branch:** `lane/curated-prune-templates`.

**Next command:** re-run the probe at this base on a fresh scratch DB (never dev `dailytea`;
cap with `perl -e 'alarm shift; exec @ARGV' 150`), then implement the template-family skip in
`backend/app/curated/flow/arrange.py::walked` preserving `composed_calls` budget accounting.

## What exists

- Recon: `search.templates` in `flow/search.py` is called once from `arrange.walked`;
  `arrange.walked` counts every compose in `composed_calls`; budget = `int(composed_calls*0.10)`
  feeds `axes.trials(allowance=budget)` -> `layout.candidate_budget` finding.
- Branch base identical in `curated/` and `curated_compose.py` to study base `b88af8a04`.

## Open

- Probe re-run (before/after) and accounting decision (keep bound 10 vs bound 2).
