# ADR-0079: A trailer block is decided on its own text, and a run is not a judgement

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). The code is `0ada00b` (+ `4cafb8e` for the closure rule and
  `79d35c6` for holds); `backend/app/composition/` is a **gated** doc trigger, so acceptance and code land together.
- **Date:** 2026-11-11
- **Deciders:** owner (the rule), reviewer (the counterexamples), agent (the implementation)
- **Related:** `harness/tasks/active/TASK-DK0270-closing-furniture-is-excluded.md` (retired; in git history),
  `harness/tasks/active/TASK-DK0275-a-photo-credit-is.md` (retired; in git history); ADR-0068 (proposed: dropping suspected chrome is its own
  decision); `backend/app/composition/intent/trailer.py`, `records.py`, `segments.py`

## Context

A newsletter item ends with the platform's furniture: "Leave a comment", "Share", "Subscribe now", then promotional
blurb lines. `long-read` item 0 printed all seven as a page of prose ("closing matter" on the running head).

`segments.py` had already labelled them: `boundary.closing`, seven times. The first fix — exclude the segment — was wrong,
and review proved it with a synthetic article (`opening prose → "Share" → substantive prose → image → heading`) and with a
real one: `_closing_run` extends from a marker to the next recognised boundary and absorbs whatever sits between, so the
segment at blocks 5–6 includes block 6, the wetlands picture that is byte-identical to the item's own image facet.
Wholesale exclusion took `long-read` item 0 from 12 sheets to 9 and removed the item's **only printed picture** — while
`range.picture-count` stayed green, because the picture was *excluded*, not dropped. Accounting was satisfied; the paper
was wrong.

## Decision

**A label about where a boundary is does not license omitting what lies inside it.**

1. **The boundary stays.** `_closing_run`, every `boundary.closing` extent and the anchored vocabularies are untouched by
   this decision. Changing an extent moves a seam that other findings are keyed on.
2. **The omission is decided per block.** A block inside a closing run is excluded only when **its own text** is
   prompt-shaped (`CLOSING_MARKER` / `LINK_LINE`). Its disposition carries the evidence: `excluded.closing-furniture` with
   the marker it arrived under.
3. **Every other block of the run is named, not silently kept.** It prints where it printed and is recorded as
   `exclusion.unresolved` — "this run is labelled closing; the label says nothing about this block." A reader sees the
   picture; the record says why the engine kept it.
4. **The run is not one judgement.** Blocks 43–45 and 49 leave on their own text; 46–48, the recommendation-shaped
   headlines, print as unresolved. A future rule with better evidence (link structure, per `TASK-DK0273`) may move them.
5. **A credit is not furniture.** A block carrying a credit signal (`| Getty`, `| Photo:`, `| Illustration:`) is a caption
   with attribution and is vetoed from the prompt rule. Consuming this needs `TASK-DK0275`; the principle is decided here.

## Reason codes added

| code | kind | means |
|---|---|---|
| `excluded.closing-furniture` | exclusion | the block's own text is a platform prompt; it is accounted for and not printed |
| `exclusion.unresolved` | exclusion | the block sits in a labelled run but the label is not evidence about it; it prints |

Both are declared in the module's code tuple, and a code the emitters name without a declaration is a test failure.

## Consequences

- **Page counts fall where prompts paid for sheets**: `long-read` A4 12 → 11, `image-heavy` phone 14 → 13, the others
  unchanged. The counts move by re-flow after the omission, not by deleting a page.
- **A preserved tail prints under the piece that owns it**, with no "closing matter" head. Inert in the frozen corpus;
  visible only in an invented two-item payload.
- **The witness has a new blind spot, closed by review rather than by the gate**: an omitted picture keeps
  `range.picture-count` green. The per-block disposition is the guard, and its table — every block, `printed` /
  `excluded (rule)` / `unresolved (reason)` — is the falsifier, not the arithmetic.
