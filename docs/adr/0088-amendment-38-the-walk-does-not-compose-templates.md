# ADR-0088 amendment 38: the curated walk does not compose the template family

- **Status:** tracked draft, proposed to the owner; **not merged**. Gated tier
  (`harness/harness.toml` doc trigger `backend/app/curated/`): the owner merges it with the code.
- **Date:** 2026-12-16
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`) and by reference amendment 16 §1
  and §12 (the one-judge walk and its counted-composition budget).
- **Related:** `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` (probe,
  data and the re-run at `8c4d8e04f` under `after/`); `docs/decisions.md` (14 December 2026: "a
  budget is an input, never a percentage of work performed"); `docs/composition-engine.md` §3;
  `backend/app/curated/flow/settle/arrange.py`, `flow/candidate_walk.py`, `flow/deskflow.py`.

## Context

Amendment 16 §1 makes the template family one of the candidates the curated walk composes:
`search.templates` in `flow/candidate_walk.py`, called once from `arrange.walked`. The study
`curated-prune-2026-12-16` measured it over five warm 16-source issues (pool 199,
`composer='curated'`), and a re-run at base `8c4d8e04f` on a fresh scratch DB reproduced every
number:

- **The family never wins.** 16 template candidates per issue, 80 composes per issue (two frames
  × eight desk templates × five scale steps); **0 wins in 5/5 issues** (0 of 400 composes).
- **Every compose prints the incumbent arrangement paper.** All 400 composes printed the default
  arrangement's paper at that frame and step byte-for-byte (hash equal over the 5 steps × 16
  candidates per issue); the desk's first-fit template already is the page
  (`flow/deskflow.py::_composer`).
- **It is the largest single cost in the walk.** Re-run at `8c4d8e04f`: **17.8 s/issue = 45.1 %**
  of compose (compose p50 40.14 s, mean 39.48 s); the study at `b88af8a04` measured 22.9 s/issue =
  48.2 % (compose p50 48.10 s).

## Decision

1. **The walk does not compose the template family.** `arrange.walked` no longer calls
   `search.templates`; it walks arrangements, crowns and the style-declared axes.
   `search.templates` stays for a caller that builds an incumbent directly (`test_curated_crown.py`),
   and `search.templates_for` stays for the crown's cast desks. A department still prints the
   first-fit template its material opens on and states `page.template`.
2. **The offer still counts in the budget denominator.** `arrange.walked` adds the template
   offer's would-be composes (offered names × scale steps) to `composed_calls`, keeping the
   allowance `int(composed_calls × 0.10)` and therefore `layout.candidate_budget`'s bound
   unchanged. Pruning a never-winning family must not shrink the editorial axes' budget: the
   five-issue re-run kept the same 10 axis trials per issue (50 composes, identical to before),
   and `docs/decisions.md` (14 December 2026) rules that a budget may not be inferred from what
   work happened to run.
3. **No contract or schema change.** No reason code, field or style row is added. Findings are
   identical apart from the `edition_id`-derived `binding` hashes (below).

## Consequences

### Positive

- Measured at base `8c4d8e04f` over five warm issues (before → after, fresh scratch DBs cloned from
  one seed and one fetch, pool 199): **156 → 76 composes per issue (-80)**; compose p50
  **40.14 → 25.03 s** (-15.11 s, -37.6 %) at a higher per-compose cost during the after run
  (214 → 251 ms per compose, load average ~11-13). A paired edition-7 run back-to-back at the
  same load (base then changed, cloned DBs `dailytea_cpt_1216c`/`_d`): compose **51.77 → 24.95 s**
  (-26.82 s, -51.8 %), 156 → 76 composes, with the template family measuring 23.26 s of the base
  run; its `edition_items` (77 rows), normalized findings and non-derived plan bytes are identical
  (229 `edition_id`-derived leaves, 0 other).
- **The paper is unchanged.** `edition_items` identical on all five issues (77 rows each, same
  order); every page-plan leaf identical apart from `edition_id`-derived hashes (229 leaves per
  issue: cut-trace number keys, `cut_id`, and the `binding` hash, which hashes the editorial
  plan's own `edition_id`); findings identical apart from those `binding` values; the editorial
  axis trials unchanged (10/issue, 50 composes).

### Negative

- If a later day or profile is one where a template candidate would change the printed paper, the
  walk will not find it: cross-day and cross-profile safety are unmeasured. Falsifier: a paper on
  a second day or profile where a template candidate wins; then re-open the family behind a
  measured gate (e.g. only when a template can change the paper) rather than restoring the
  unconditional search.

### Neutral

- The rule `floor(N × 0.10)` itself is unchanged; this amendment only keeps `N` from shrinking
  because a family was pruned. Making the budget a configured input (the 14 December ruling's
  full form) remains a separate change.

## Alternatives considered

- **Delete the template machinery entirely** (`flow/page_templates.py`, `TEMPLATE_ORDER`, first fit):
  rejected — departments still print first-fit templates and state `page.template`; only the
  whole-paper search over them is the dead cost.
- **Skip the family and drop its composes from `composed_calls`** (control: budget 10 → 2, 8 of 10
  editorial axis trials lost): rejected — a reason parameter a reader sees
  (`layout.candidate_budget`) and an unrelated search would shrink as a side effect of a cheaper
  compose, which `docs/decisions.md` rules out.
- **Reuse the incumbent paper for template candidates instead of skipping them**: rejected — the
  oracle cache is a separate, larger lever; this lane's smallest honest change is to stop offering
  a family that never changes the paper.

## References

- Study: `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` and
  `.../data/curated-prune-2026-12-16/after/` (this lane's before/after runs and `compare.py`).
- Probe: `records/studies/data/curated-prune-2026-12-16/probe_prune.py` (monkeypatch in the probe
  process only); fresh scratch DBs `dailytea_cpt_1216` / `_b`, seeded from dev `dailytea`
  read-only and migrated to `000000000042`.
- `docs/decisions.md`: "a budget is an input, never a percentage of work performed" (14 Dec 2026).
