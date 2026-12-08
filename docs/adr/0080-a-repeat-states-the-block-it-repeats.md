# ADR-0080: A repeat states the block it repeats, and a page cannot invent the association

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11). The code is `7ff1ff5`; `backend/app/composition/` is a **gated**
  doc trigger, so acceptance and code land together.
- **Date:** 2026-11-11
- **Deciders:** reviewer (the defect and its falsifier), agent (`aafa63dd`, the fix and the measured round), owner (the rule)
- **Related:** `backend/tests/test_composition_split_devices.py`; `backend/app/composition/intent/pagination.py`
  (`Fitted.repeats_from`, `_repeats_for`, `merged_repeats_from`); ADR-0079 (a trailer block is decided on its own text)

## Context

A pull quote is a *repeat*: a sentence the reading flow already prints, set large. The paginator places it beside the
block it repeats and charges the page for its height.

`split_at_boundaries` cut a page that straddled a material boundary and handed `page.repeats` to **every** group it
created. In the rendered `long-read` A4 slice the same pull quote printed on pages 2 and 3: attention spent twice, height
charged twice, and the second occurrence was never decided — the split copied a record rather than asking what it meant.
A plain deduplication would have fixed the count and left the quote on the wrong page, which is why the reviewer's
falsifier asked for **placement**.

## Decision

**A repeat carries the block it repeats, and a page that cannot say what a repeat repeats does not get to place it freely.**

1. `Fitted` carries `repeats_from`: one source block per repeat entry, in the same order. The paginator states it whenever
   it places a device.
2. `split_at_boundaries` keeps a repeat only on the group whose blocks contain its source. A group that keeps none prints
   none. The height charge follows, because the page's use is recomputed from the repeats it kept.
3. A page whose sources are **unstated** (an empty tuple — a hand-built page, or `scripts/slice/build.py:plan_fit()`)
   keeps its repeat on the **first** group and records `device.source-unstated`. Silence would be the mistake; a record is
   the answer, even when the record says "this page does not know".
4. **The association is not serialized.** `repeats` stays `[[name, height]]` in the plan, the ledger and the browser. The
   source is the paginator's reason for *where* a repeat prints, not a fact the page states about itself; a serializer
   that published it would invite a consumer to treat it as layout.
5. A fold that merges two pages merges their sources; when either side cannot state them, the merge yields none rather
   than pair a name with the wrong block (`merged_repeats_from`).

## Evidence

Measured in isolated worktrees at the same commit, one Chrome, one static server, so the patch is the only variable:

| | before | after |
|---|---|---|
| consecutive-page violations, 4 snapshots × 2 shapes | **1** (`long-read` A4: `pull_quote` on pages 2 and 3) | **0** |
| `long-read` A4 pages carrying a device | 3 (2, 3, 6) | 2 (2, 6) |
| page 3 `used_px` | 609.1 | 484.5 |
| page 3 in the DOM snapshot | `pull` true, `repeat_cost {pull_quote: 124.6}` | `pull` false, `repeat_cost {}` |

The 124.6px difference is exactly the repeat's cost: the charge moved with the quote. The DOM is bound to the plan
(`plan_sha256 == dom_plan_sha256`), so this is the browser's page, not an inference from the plan. No page count changed;
`device.source-unstated` fires in none of the eight plans, so the record costs a real edition nothing.

## Consequences

- **A device occurrence now has a cause.** `TASK-DK0272` is the other half: the witness must reject a second occurrence
  that carries no decision of its own, which is what the split did.
- **One construction site stays unstated by design**: `plan_fit()` rebuilds a `Fitted` from a plan and feeds
  `stated_pages`, never a split or a fold. Rule 3 is what makes that harmless, and a test holds it.
- **A defect found on the way, named and not fixed**: `paginate()`'s `break.balanced` rebuild (`pagination.py` ~806–826)
  constructs its two pages without `pictures` or `repeats`, while the charge keeps the repeat's height. It fires in none
  of today's plans, and it is a different seam.
