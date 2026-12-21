# ADR-0088 amendment 38: the curated walk composes templates only where they can change the paper

**TL;DR:** the curated walk composes the template family only where the material opens on a second template that can change the page; the family is restored behind the eligibility gate (`flow/template_offers.py::template_offers`), not skipped and not unconditional.

- **Status:** tracked draft, proposed to the owner; **not merged**. Gated tier
  (`harness/harness.toml` doc trigger `backend/app/curated/`): the owner merges it with the code.
  **Reopened 2026-12-19:** the corpus falsified the 16 December premise ("0 wins"); the family is
  composed behind an eligibility gate (`flow/template_offers.py::template_offers`), not never and not
  unconditionally.
- **Date:** 2026-12-16, amended 2026-12-19
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`) and by reference amendment 16 §1
  and §12 (the one-judge walk and its counted-composition budget).
- **Related:** `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` (probe,
  data and the re-run at `8c4d8e04f` under `after/`); the 19 December audit
  `harness-local/agent-workflow/records/studies/curation-quality-audit-2026-12-19.md` (top
  finding 1, lane `curation-quality-regression-audit-1`, base `746ebe584`); `docs/decisions.md`
  ("a budget is an input, never a percentage of work performed", 14 December 2026); `docs/composition-engine.md` §3;
  `backend/app/curated/flow/settle/arrange.py`, `flow/candidate_walk.py`, `flow/deskflow.py`.

## Context

Amendment 16 §1 makes the template family one of the candidates the curated walk composes:
`search.templates` in `flow/candidate_walk.py`, called once from `arrange.walked`. The study
`curated-prune-2026-12-16` measured it over five warm 16-source issues (pool 199,
`composer='curated'`), and a re-run at base `8c4d8e04f` on a fresh scratch DB reproduced every
number:

- **The family never won on those five issues.** 16 template candidates per issue, 80 composes per
  issue (two frames × eight desk templates × five scale steps); **0 wins in 5/5 issues** (0 of 400
  composes).
- **Every compose printed the incumbent arrangement paper.** All 400 composes printed the default
  arrangement's paper at that frame and step byte-for-byte (hash equal over the 5 steps × 16
  candidates per issue); the desk's first-fit template already is the page
  (`flow/deskflow.py::_composer`).
- **It was the largest single cost in the walk.** Re-run at `8c4d8e04f`: **17.8 s/issue = 45.1 %**
  of compose (compose p50 40.14 s, mean 39.48 s); the study at `b88af8a04` measured 22.9 s/issue =
  48.2 % (compose p50 48.10 s).

### Falsified by the corpus (19 December 2026)

The audit at `746ebe584` composed captured corpus days and found the family wins where a desk's
material opens on a second template. Pre-`d8aec9326` (`1b1fd36b5`) vs at `746ebe584`:

- **`quiet-2026-11-10` phone:** the walk chose `news@briefing_lead` (`page.template` score 0.159,
  judge `entry` 1.0, 21 primitives on the news page, `reading_order` 105, ledger print share
  0.1597). With the family skipped it fell back to `still_hero` (0.384, `entry` 0.0, 19 primitives,
  order 103, print share 0.0378) — **2 primitives and 2 reading-order entries lost**.
- **`watching-2026-11-15` a4:** the walk chose `news@display_page` (0.179, `entry` 0.5, 7 pages,
  hole share 0.402). With the family skipped it fell back to `still_hero` (0.474, `entry` 0.0,
  8 pages, hole share 0.783) — **a page and half the entry score lost**.
- **Cheap-day hashes:** baseline `883b201f2` == pre-`d8aec9326` `1b1fd36b5` **6/6**; at
  `746ebe584` **6/6 moved** (quiet phone and watching a4 pages; the other four findings-only from
  `4da91b33b`). Pre-`d8aec9326` template wins appeared in **2 of 24 captured-day desk plans
  measured** (12 of 14 corpus days; 4 plans were not composed when the all-day probe was
  time-boxed), so the Provisional clause in `docs/decisions.md` was triggered.

The study's 400 identical composes are not contradicted: `_composer` tries the walk's named
template first and **falls back to the format's first fit when the material cannot open on it**,
so naming a template the material cannot fill prints the incumbent page. Those five issues' desks
opened on one template each; the corpus days' news desk opens on a second one (a briefing lead or a
display page beside the still hero).

## Decision

1. **The walk composes the template family behind an eligibility gate.** `flow/template_offers.py`
   exposes `template_offers(style, plan, facts, cuts, frame)`: it builds the composer's own probe
   state and filler (`filler_for`) and asks the composer's own fit rule (`opens`, the 0–90 % body
   band) which templates each desk's material can open on. It returns, per desk id, the fitting
   names **other than the desk's first-fit template** (the paper the incumbent already prints).
   `arrange.walked` calls `search.templates` only when that map is non-empty and passes it as
   `offers`; `search.templates` composes one candidate per offered name × scale step. A day whose
   desks open on one template each — the five warm issues' case — spends **no** template compose; a
   day whose material opens on a second template composes only those alternatives (quiet phone: 1
   offered name vs 4 format names; watching a4: 3 vs 4; heavy-2026-11-14 phone: 3 vs 12;
   `nopictures-2026-11-13` a4: 0 vs 4). `search.templates` with no `offers` keeps the format's
   whole order for direct callers that build an incumbent by hand (`test_curated_crown.py`,
   `test_curated_budget.py`).
2. **The template family still counts in the budget denominator, once.** `arrange.walked` adds the
   blind `templates_for(seed)` format names × scale steps (4 on quiet phone, 12 on heavy phone,
   not the offered names) to `composed_calls`, keeping the allowance
   `int(composed_calls × 0.10)` and therefore `layout.candidate_budget`'s bound unchanged
   from `d8aec9326` (watching a4 bound 2 at `1b1fd36b5`, `746ebe584` and with the gate). Template
   composes record their candidate identity and cost through `offered_compose` without charging
   `composed_calls` again, so the family is charged once, not once as an offer and once as
   work performed. Pruning or gating a family must not shrink an unrelated search:
   `docs/decisions.md` (14 December 2026) rules that a budget is an input, never a percentage of
   work performed.
3. **No contract or schema change.** No reason code, field or style row is added. Findings are
   identical apart from the `params.tried` diff `4da91b33b` already established on cheap days; the
   pages are identical to pre-`d8aec9326`. A department still prints the template its page is
   built in and states `page.template`.

## Consequences

### Positive

- **The corpus wins are restored.** `quiet-2026-11-10` phone prints `news@briefing_lead`
  (`entry` 1.0, 21 primitives, order 105); `watching-2026-11-15` a4 prints `news@display_page`
  (`entry` 0.5, 7 pages). After the gate all six cheap-day plans are identical to pre-`d8aec9326`
  apart from `params.tried` (the cheap-day hash check reports findings-only on 6/6).
- **Most of the skip's saving is kept, and it is kept where it mattered.** Cheap-day hash check
  (6 plans, three runs each): pre-`d8aec9326` **3.4–3.7 s**, `746ebe584` skip **0.9–1.1 s**, gated
  **1.1–1.4 s**. On the two-day/four-plan probe (`quiet-2026-11-10`, `watching-2026-11-15`,
  both frames): pre **3.16 s**, skip **1.09 s**, gated **1.69 s** (single runs). The gate costs
  **0.08 s over 28 calls** (all 14 corpus days × 2 frames; 0.5–4.8 ms per call).
- **No blind 80 composes return.** A day whose desks have no second fitting template composes
  none (`nopictures-2026-11-13` a4 offers `{}` against 4 format names). The five warm issues of
  the study, whose 400/400 composes printed the incumbent page, offer none by the same rule;
  their exact DBs are not in this worktree, so that saving is carried by construction and the
  corpus probe, not re-timed here.

### Negative

- **The probe can offer a template the real compose then declines, never the reverse.** The probe
  holds the desk's unpaired ids and an empty `drawn` set, while the real compose may have claimed
  a still on the cover or paired an item; a template can thus pass the probe and still fall back to
  the first fit (a wasted compose, never a lost win). A template the real compose picks differently
  without a fitting alternative cannot exist: `_composer`'s only other branch is the fallback to
  the first fit.
- **A future second-template win outside the corpus is not predicted from evidence.** The gate runs
  wherever the material opens on a second template, so such a win is found by the same search; a
  day with no second fitting template has no candidate to win by `_composer`'s own definition.
- **Pins still need refreshing, in the repin lane, not here.** `backend/tests/page_hashes.json`
  has six entries that differ from this tree only in `findings` (`params.tried` from
  `4da91b33b`); `page_compositions_baseline.json`'s two refetched nights were already stale
  before this change (audit cluster 2). Hand to `curated-oracles-repin-1`; this lane adds the
  corpus oracle `backend/tests/test_curated_template_wins.py` (red at `746ebe584`: 2 failed,
  1 passed; green after) and keeps `test_curated_walk_templates`'s no-candidate firewall.

### Neutral

- The rule `floor(N × 0.10)` itself is unchanged; this amendment keeps `N` from shrinking because
  a family was gated. Making the budget a configured input (the 14 December ruling's full form)
  remains a separate change.

## Alternatives considered

- **Keep the 16 December skip** (no template search): rejected — the corpus measured real lost
  wins on two days; re-pinning the hashes would have hidden the regression.
- **Revert `d8aec9326` unconditionally**: rejected — it restores the blind family (16 candidates ×
  steps per issue on the five warm issues whose 400 composes printed the incumbent paper); the
  gate composes only fitting alternatives and costs 0.5–4.8 ms to decide.
- **Evaluate each template at one step only** (the incumbent's settled step): rejected for now —
  it is cheaper still, but it can miss a win at another scale step and leaves the same blind
  candidate count; the eligibility gate preserves the full scale walk on the candidates that can
  change the page.
- **Delete the template machinery entirely** (`flow/page_templates.py`, `TEMPLATE_ORDER`, first fit):
  rejected — departments still print templates and state `page.template`.
- **Reuse the incumbent paper for template candidates instead of composing them**: rejected — the
  oracle cache is a separate, larger lever; a template candidate must compose to change a page.

## References

- Study: `harness-local/agent-workflow/records/studies/curated-prune-2026-12-16.md` and
  `.../data/curated-prune-2026-12-16/after/` (this lane's before/after runs and `compare.py`).
- Audit: `harness-local/agent-workflow/records/studies/curation-quality-audit-2026-12-19.md` top
  finding 1 (lane `curation-quality-regression-audit-1`, base `746ebe584`, audit `14acb4ad`).
- Probe: `records/studies/data/curated-prune-2026-12-16/probe_prune.py` (monkeypatch in the probe
  process only); fresh scratch DBs `dailytea_cpt_1216` / `_b`, seeded from dev `dailytea`
  read-only and migrated to `000000000042`.
- `docs/decisions.md`: "a budget is an input, never a percentage of work performed" (14 Dec 2026).
- Tests: `backend/tests/test_curated_template_wins.py` (corpus oracle, red-first),
  `backend/tests/test_curated_walk_templates.py` (gate wiring + no-candidate firewall).
