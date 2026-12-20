# ADR-0088 amendment 16: one judge of the edition's shape

**TL;DR:** one judge of the edition shape; this draft is proposed, not merged.

- **Status:** tracked draft, proposed to the owner; **not merged**. Gated tier: the owner merges
  it with the code. It supersedes the untracked
  `harness-local/agent-workflow/evidence/one-judge/ADR-0088-amendment-16-DRAFT.md` in the main
  checkout; that copy is left untouched.
- **Date:** 2026-11-28
- **Deciders:** the owner (rulings cited below); proposal by the ONE JUDGE design lane
- **Related:** ADR-0088 and amendments 10, 11, 15;
  `harness-local/agent-workflow/evidence/composition-audit/DECISIONS.md` rows #1, #7, #8, #15, #17;
  `docs/curated-edition-design.md` §2, §7.1, §15; `flow/settle/arrange.py`, `critic/rhythm.py`;
  `harness-local/agent-workflow/art-exploration-method.md` §12.
- **Merge order:** after amendment 15. The J5 build carries this tracked draft with its code;
  the owner accepts or amends it before merge.

## Context

The paper is "composed from the material, never forced" (EDITION-VISION, north star). Four
reader-visible choices are still first-match rules or omitted readings: the form route and rung
(`editor/route.py:150-165`), the cover family (`flow/furniture/covers.py:141-165`), the lead's
four-minute floor (`editor/order.py:275-315`, `editor/constants.py:71`), and the page sequence
(`critic/rhythm.py:376` computes `flatness`, `score` at `:624` omits it; the brief's `:643` is a stale anchor). The owner ruled that a
FormRoute form is an existing layout and that the critic becomes the one judge of arrangement,
template, form, cover and sequence.

A fifth fact constrains the mechanism: form marks are stamped on plan primitives **after** the
arrangement search (`flow/compile_form_marks.py:136-152`, `services/curated_compose.py:258`). At this
base a form does not change the composed boxes, so today's rhythm score cannot tell two forms
apart. A design that merely tries two forms and calls the existing judge would keep the first
form every time.

## Decision

1. **One composed candidate, one judge.** The arrangement search composes candidates from
   admissible sets and keeps the best by one score. A candidate names the per-desk arrangements,
   per-desk templates, crowns, one editorial plan variant (form and lead decisions made once by
   the editor) and one admissible cover layout. Axes are tried **one at a time** from the
   incumbent and kept only on a strict rank improvement; no product of dimensions is composed.

2. **Admissible sets with reasons.** `editor/route.py::select_routes`,
   `editor/edition_plan.py::eligible_leads`, `editor/plan_set.py::make_plan_set` and
   `flow/furniture/covers.py::covers_for` emit every choice their existing rules allow, each with
   `{kind, code, params}` reasons. The first-match functions remain wrappers for callers that
   need one answer. A new reason code gains a sentence in the style's `words.json` and a
   contract test, as the gated tier requires.

3. **The lead is the strongest piece from any section.** The ≥4-minute floor is removed as a
   hard gate (owner decision 4, `EDITION-VISION.md:15`; amendment 10 §6d: "Length does not decide
   the lead"). Length stays a fact the cover reading and the reason use. Commerce still cannot
   lead. The editor emits the eligible set; the critic chooses among full plan variants.

4. **The cover is judged by cover checks, not by body checks.** The front-matter spread stays
   exempt from rhythm's dominance and fill rules, because a designed cover keeps air by intent
   (`critic/rhythm.py:154,426`; design §15 "Known limits"). `critic/cover_reading.py` reads the cover
   primitives and findings on the composed plan: the composer stated the layout and lead, one
   lead primitive dominates the cover (or the cover is a rundown), and the cover's picture is not
   printed again in the body. Air is never failed.

5. **The edition is a score.** `critic/sequence.py` reads the judged pacing series and page
   shapes. A cost rises for more than two loudness peaks, for adjacent pages with the same shape
   and loudness, and for a flat series (`Rhythm.flatness`). It is a stated reason with scalar
   params, never a failure that throws away a passing spread.

6. **One rank, fixed order.** The existing keys keep their positions. `critic/rhythm.py::score`
   appends form, cover and minus sequence cost; `flow/settle/arrange.py::_rank` still inserts the
   edition's cost second. Rank: pass share → cost → entry → clarity → cast → holes → zigzags →
   counterpoint → form → cover → sequence. No clearer page is bought with a looser one
   (design §15:1083-1084). The winner reason names the runner-up and the rank key that decided.

7. **Form marks reach the judge.** The candidate's form marks are applied to its plan before it
   is scored. `critic/form_reading.py` reads one monumental, one crossing when called for, one resolved
   fill or stated fallback, and one kicker. The five capabilities keep their one editor
   authority (amendment 15); the critic measures the printed record and does not choose a form
   element.

8. **No contract-shape change.** Plan variants are editor-internal records; reasons use the
   existing `{kind, code, params}` contract. The curated schema stays at 6. Stored editions and
   item versions stay immutable; a new plan states its own reasons.

9. **Cost gate.** Composing the new axes stays inside `+10 %` of the measured `plan()` median
   (`24.982 s` at the pinned base; `evidence/engine-audit/REPORT.md:177-184`). Trials score plans
   at the incumbent's pinned step, never drawings or browser renders. The S8 pages `< 10 s`
   target is unaffected. If a long day exceeds the gate, a data-derived lead screen with a
   stated median cuts the eligible set before composition; no printed slot count and no setting
   is introduced.

### J5 build decisions (one judge, the taste door)

10. **Candidate axes are style data.** `Style.judge_axes` declares each axis's name, source
    (`plan_variant`, `cover_layout`, `treatment`), reader key and checks. `flow/axes.py` is one
    source registry: no flow or critic module names a department. A next department adds style
    rows, words and a StudyCheck config; a new fact kind still needs a capability with two
    callers. `contracts/judge_axis.py` holds `AxisSpec` and `CheckPredicate` because `style.py`
    is at its size ceiling; `Style` re-exports both.
11. **The judge reads the composed plan.** `critic/checks.py` resolves a closed page-fact
    vocabulary and appends one key per declared axis after the ten existing keys. Lead no longer
    borrows cover's key: form keeps 8, cover 9, sequence 10, new axes take 11+. A check failure is
    a `{kind, code, params}` reason, not prose.
12. **Budget is counted compositions.** The allowance is `floor(N × 0.10)` extra compositions
    across the two ledger passes, split across the remaining style-ordered axes. Candidates are
    deduplicated by `Candidate.identity()` over the printed paper (plan, arrangements, templates,
    crowns, cover and treatments, plus the cover finding the critic reads), then each trial is
    composed at the incumbent's pinned scale step. `layout.candidate_budget` names the bound and
    the omitted candidates; a day with no admissible alternative states `layout.no_alternative`.
13. **D3 stays strict.** A first-tier key may not worsen, the axis's own key must strictly
    improve, cost stays within +10 % and sequence may not worsen. A tie is not a decision.
    New reason codes: `layout.candidate_budget`, `layout.no_alternative`, `critic.check_failed`,
    each with a `words.json` sentence and a contract test. `active_space`, `balance` and
    `type_on_art` are registered check *candidates* with sentences; none is enabled or gated.
    Balance is reported, never a verdict (owner ruling).

## Consequences

### Positive
- The reader can ask why one form, cover, lead and pace won and get a code-backed answer.
- A second fitting form can be composed and judged; it is no longer declared away by style order.
- Cover and sequence are measured on the same plan the reader sees, without a second pipeline.
- Existing one-choice days keep their paper: an axis with one admissible choice changes nothing.

### Negative
- More candidates are composed on rich days; the cost gate can force a lead screen.
- The cover checks are shallow readings and can tie where an art director would discriminate.
- `arrange.py`'s searches move into a new module; one private test helper changes with them.

### Neutral
- The renderer, the five capability records and the closed primitive vocabulary do not change.
- No new reader setting is added.

## Alternatives considered

- **A scored route table without composing.** Rejected: it scores declarations, not the composed
  paper, and form marks do not change declarations into geometry (§Context).
- **Un-exempt the cover from rhythm.** Rejected: a designed cover's air fails a body fill rule.
- **Raise the lead floor's minutes or keep it.** Rejected: it contradicts owner decision 4 and
  amendment 10 §6d; kept only as an explicit owner deviation in decision D1 of the design.

## References

- `harness/harness.toml:101,103-106` (gated tier; new reason codes need a contract test).
- `harness-local/agent-workflow/evidence/one-judge/DESIGN.md` (typed interfaces, falsifiers, cost,
  build lanes, decisions awaiting approval).
- `docs/composition-engine.md` (reasons are `{kind, code, params}`, never prose).
