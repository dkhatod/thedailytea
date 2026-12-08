# ADR-0088 amendment 20: role cut windows (draft)

**Draft.** A human merges this amendment with the code. It does not replace
amendment 13; it narrows the cut window the editor reads from style.

Date: 2026-11-29.

## Context

Amendment 13 sets one 4–6 minute window for every long article. A lead and a
featured story then end at the same printed length. The owner has decided that
an editor ends a lead at 2–3 minutes and a featured story at 1–2 minutes. The
floor of at least three paragraphs and about 250 words stays. The judge that
chooses the cut with the layout is a later decision and is out of scope here.

## Decision

### 1. Two windows in one style key

`styles/magazine/rules.json` keeps one `body_cut` key. `CutRule` adds two typed
fields beside the featured pair:

```
"body_cut": {
  "short_max_minutes":       3,
  "medium_max_minutes":     15,
  "min_printed_minutes":     1,
  "max_printed_minutes":     2,
  "lead_min_printed_minutes": 2,
  "lead_max_printed_minutes": 3
}
```

Both windows are inclusive. Each floor is no higher than its ceiling; either
ceiling must stay below `medium_max_minutes`. No code module states a window
number. `HOUSE_RULE` in `contracts/body_cut.py` mirrors this key for tests and
probes. `editor/cut.rule_for_role` copies the style rule with the lead pair in
the featured fields, so `choose_cut` keeps one window comparison and one cut
contract.

### 2. The lead is chosen before it is cut

`make_plan` chooses the lead from the selected features before any body cut.
That item takes the lead window. Every other article takes the featured window.
Long articles without a break in their role's window become rows with the
existing `limit.cut.no_break` reason.

After demotions, the editor chooses the lead again from the features that
remain. If the lead changed, the editor recuts at most the old and the new lead,
each at its new role's window. There is no second recut and no loop. Each recut
that finds no break demotes its article with the same structured refusal. The
lead is then chosen once more from what remains. If that choice moves to an
article that was not recut, it keeps its featured cut: the one-recut bound wins
over a perfect role match in this rare case, and the reason says so. The plan
states one `cut.lead_reassigned` reason, with `{from, to}`, on the final lead
feature. The style states the reason sentence; no module holds reason prose.

The desk path carries no `Feature.cut` at selection time. When `_with_direction`
fills a cut there, it reads the same role from `plan.lead` and uses the same
`rule_for_role` helper. There is no second cut authority.

### 3. The critic reads the role's floor

`critic/rules/cuts.py` checks the lead against `lead_min_printed_minutes` and
every other feature against `min_printed_minutes`. The printed minute still
comes from one ledger number, and flow may only shorten a cut to an earlier
legal break in the same window.

## Consequences

- A lead can print up to three minutes; a featured story can print up to two.
  A long article with no break in its role's window prints as a row rather than
  a teaser.
- `CutRule` gains two fields. `cut_id` folds every `CutRule` field into its
  fingerprint, so a role change gives the cut a new id.
- The old 4–6 boundary remains in test data only, under the name
  `LEGACY_WINDOW_RULE`, for the historical twin assertions.

## Verification

The house style and `HOUSE_RULE` must state the same four window numbers. The
real 14-minute twin must end at a featured break under the featured rule and at
a later break under the lead rule. A one-item day must cut its lead at the lead
window. A demoted pre-lead must produce one recut and one
`cut.lead_reassigned` reason. The cut critic must use the lead floor for the
lead and the featured floor elsewhere. All reason codes must have style
sentences.
