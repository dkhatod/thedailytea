---
id: TASK-DK0270
title: "A closing label is evidence about a boundary, not authority to omit"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every block the platform adds to a newsletter item — "Leave a comment", "Share", "Subscribe now", a promo blurb — gets
a **disposition of its own, with the evidence that earned it**, and no other block in the same run is touched by that
evidence. Material the classifier cannot place is preserved and marked, never omitted.

## Non-goals

- **Blanket exclusion of a `closing` segment.** Rejected by review: the segment runs from a marker to the next
  recognised boundary, so it carries ordinary prose and pictures. In `long-read` item 0 the first closing segment is
  blocks **5–6**, and block 6 is the wetlands picture printed on A3.
- The front region (blocks 1–5). Same reason, plus a separate decision that is not exclusion: see `TASK-DK0273`.
- Section marks ("1 — Sacred margins"): `TASK-DK0274`.
- Re-freezing the snapshot, and any change to item versions.

## Definition

**Reading.** The manager read `boundary.closing` firing seven times as seven proofs that each block in blocks 43–49 is
furniture, and proposed excluding the whole segment. Review reproduced the flaw with a synthetic article —
`opening prose → "Share" → substantive prose → image → heading` — where the segmenter labels all of it closing. A label
about **where a boundary is** was turned into an **authority to omit**, and it would have deleted a picture a reader is
meant to see. The seven-block tail is not seven independent proofs either: the longer recommendation-shaped headlines in
it need their own evidence.

**Assumptions.** (1) The exclusion machinery is right and sufficient (`segments.excluded()` → `contract.exclusions` →
`body.excluded-and-printed` / `body.omitted`); what changes is *who earns a place in it*. (2) The anchored vocabulary
(`CLOSING_MARKER`, `feedparse.AD_MARKER`) is the only vocabulary, and it stays single-copy. (3) Source accounting must
reconcile every block: `source = printed + excluded`, and a block that is neither is a finding, not a silence. (4) ADR-0068
is *proposed*: it treats dropping suspected chrome as a decision needing its own evidence, so it points the same way.

**Ambition.** Goal beyond the goal: the paper stops printing the platform's own furniture, and the record can defend the
removal of any individual block — which is the difference between an omission and an editorial judgment. What a top
practitioner would do: keep the disposition *per block* and test the **correctness of the disposition**, not only the
arithmetic of reconciliation.

**Rewritten ask.** Give each block the evidence it needs and nothing it does not: a block is excluded only when a
narrow, per-block rule names it (an anchored marker, a platform UI label, a promo line the vocabulary can prove), and
everything else in a labelled run is **preserved** — printed if it prints today, or carried as
`exclusion.unresolved` with the reason stated. Reconcile the whole item either way, and assert the three
counterexamples from review: ordinary prose after a prompt, an editorial picture after a prompt, and legitimate
content after a prompt with no heading.

**Reopened on review, 2026-11-11 (P1).** The per-block rule treats a prompt-shaped *prefix* plus length ≤ 80 as proof of
furniture, so it excluded ordinary story sentences that its own parent printed — reproduced by the manager and by the
reviewer through `build_intent`:

```
"Share prices fell 12% after the announcement."          -> excluded.closing-furniture   (printed before)
"Check out the old oak at the edge of the village."     -> excluded.closing-furniture   (printed before)
"In her natural habitat | Getty"                         -> excluded (caption, item-26 b8)
"Regrettable circumstances | Getty"                      -> excluded (caption, item-26 b11)
```

So the disposition needs a **confidence**, and only `certain` may omit: a whole-block equality against a closed UI-prompt
vocabulary excludes; a shape match (prefix, pipe list, bare phrase) is `exclusion.unresolved` and **prints**. A shape
that locates a boundary is not evidence strong enough to delete its block.

**A witness cannot take its expectations from the thing it checks (review audit, 2026-11-11).** The first version of
`test_no_rebuilt_plan_prints_a_prompt` derived its excluded set from the plan's own exclusion records and then checked that
those blocks were not printed: consistent with itself, blind to both directions (a prompt that was *not* excluded, and an
excluded block that was not furniture). The witness is now a **literal expected-disposition table**, hand-written from the
frozen material, asserted against the plan — plus the inverse assertion that every excluded block's text is in the closed
vocabulary.

**Scope of the regression, stated honestly.** The prose exclusion was reproduced through `build_intent`/`surface_plan`, and
the parent revision printed the paragraph: that is a **regression in the composition slice**. It is not a statement about how
often it happens in real feeds, and not a claim about the production path. The two captions were exercised by composing
item-26 as the lead; they were not observed disappearing in the multi-item reader.

**Reopened again on review (P1, second round).** Separator count is not evidence of navigation: at `7b26246`,
`Paris · France · 1944`, `The sea | The sky | The shore` and `YouTube | Apple | Spotify` are all `certain`, and the first
two are excluded. A dateline and a caption have the shape of a navigation strip. **A shape-only separator line is
`ambiguous` unless a second, independent fact establishes what the parts are** (known platform names, or link evidence
showing every part is a target). Not another veto list.

**The inverse assertion was still circular.** `test_the_plan_matches_hand_written_dispositions` asks the production
`prompt_evidence` whether each excluded block is certain — the same predicate that excluded it. It is a consistency
check, and it is labelled as one now; the witness is the hand-written table, which gained cases in both directions
(a genuine navigation strip, a dateline, a caption, a three-part heading).

**Falsifiers** (write them before the fix; each must fail first):

1. Synthetic payload, `opening prose → "Share" → substantive prose → image → heading`: the prose and the image are
   **printed** (or carried as unresolved, never silently excluded); only the "Share" block is excluded, and its row
   names the marker that earned it.
2. `long-read` item 0, blocks 5–6: block 6 (the wetlands picture) still prints; block 5 ("Give a gift subscription") is
   either printed or explicitly unresolved — and the plan says which, with a code declared in the module's tuple.
3. The tail: each of the seven blocks gets its **own** disposition row. Two of them (the recommendation-shaped
   headlines, blocks 47–49) must be reported as unresolved or as sponsor copy with the evidence named — the marker alone
   is not enough.
4. Accounting: `body.omitted` empty, `body.excluded-and-printed` empty, and the number of dispositions equals the number
   of blocks in the run.
5. **The shape counterexamples print.** `Paris · France · 1944` and `The sea | The sky | The shore` are
   `exclusion.unresolved` and print; `YouTube | Apple | Spotify | RSS | NPR` still leaves, with the second fact named.
6. **The prose counterexamples print.** `Share prices fell 12% after the announcement.` and `Check out the old oak at the
   edge of the village.` are `exclusion.unresolved` and appear on a page — with `Share`, `Subscribe now`, `Leave a
   comment` and `Give a gift subscription` still excluded, so the fix does not stop finding furniture.
6. **Both captions print**: item-26 blocks 8 and 11.
7. **The identity is truthful**: the page carrying the wetlands picture (item-0 block 6) states that item's identity, not
   `closing matter`.

## Evidence plan

- **Consumer and outcome:** the contract's exclusion rows; a reader meets no platform UI and keeps every picture.
- **Plausible failure:** a segment-level heuristic reported as per-block proof, which omits material while the counts
  still reconcile.
- **Falsifier:** the three review counterexamples above, plus the per-block disposition count.
- **Valid case that must pass:** `long-read` block 43 ("Leave a comment") is excluded and named; `sparse`'s single page
  keeps printing.

## Plan

1. Add a per-block disposition pass after the segmenter: for each block in a `closing` (or `sponsor`) run, decide
   *marker/UI/promo → excluded with this evidence* or *other → preserved, and say why*.
2. Record the unresolved ones as `exclusion.unresolved` rows (new code, declared in the module's tuple) so they print or
   are named, never neither.
3. Rebuild, then assert the four falsifiers and the plan's per-block rows.

## Progress

- 2026-11-11: opened, then **paused mid-flight** when review showed blanket exclusion would delete the wetlands
  picture; the rule was replaced by this per-block disposition. The agent that was implementing the blanket rule was
  stopped before committing.

## Recall

- ADR-0068 (proposed): dropping suspected chrome is its own decision, with its own evidence.
- `docs/studies/composition-decisions.md`: the decision-surface audit — a rule with no consumer is not a rule.

## Artifacts

- <fill: plan JSON, manifest record, falsifier outputs>

## Claims

<!-- Each claim: a sentence, then the evidence. No claim without a command. -->

## Blockers

- Was blocked by the blanket rule being wrong. Unblocked by this rewrite; the rebuild waits for the two in-flight
  changes (`pagination.py` split fix, `segments.py`) so one rebuild covers both.

## Terminal Status

- IN_PROGRESS

## Verification

- `uv run pytest backend/tests -k "composition or segment" -q`
- `uv run python scripts/slice/build.py` then the per-block disposition check against `plan-a4.json`

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
