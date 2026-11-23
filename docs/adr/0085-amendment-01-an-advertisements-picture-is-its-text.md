# ADR-0085 amendment 01: An advertisement's picture is the same class as its text

> **Expired on 23 November 2026** by the ADR sweep, after the owner retired the previous
> composition direction on 13 November 2026 (`docs/curated-edition-design.md` §13).
> Its 6:1 banner rule came from the retired `image_rules.py`; the curated engine has its
> own picture rules. Its stated status below is historical.

- **Status:** **expired** (was **proposed** 2026-11-11). The owner's earlier rulings — *"remove 'Also from this publisher'"* and *"it has a
  powered by chargebee ad"* — establish the **promotion** decision (ADR-0085); they do **not** establish approval of this
  specific **banner** rule. So the record is proposed and waits for the owner.
- **Code ahead of the record, stated plainly:** `image_rules.py` already excludes a banner by shape ≥ 6:1 **and** position (an
  item's head, or a sponsor run), and the register row `excluded.sponsor-banner` is `exercised`. **A gated path running ahead of
  an accepted record is a debt, not a licence** — it needs the owner's word before it is settled.
- **Date:** 2026-11-11
- **Deciders:** Dhruv Khatod
- **Amends:** ADR-0085 (a publisher's promotion is not the paper's content)
- **Related:** TASK-DK0331, ADR-0079, ADR-0084 §2

## Context

ADR-0085 removed the publisher's promotional **text** from a closing run. `long-read` A4 page 9
showed the other half of the same advertisement: the item opened on `Plaid-Mock--1100x100---21-.png`
— **1100×100, eleven times wider than tall** — a banner over the story's head. The sponsor-run
exclusion reads prose (`promo_evidence` inspects paragraphs and headings), and
`divider_evidence` demands a *named* divider, because "shape and repetition are not evidence of
intent". So no rule asked whether a **picture** is an advertisement, and the ad printed as the
story's first row.

The same page also printed `I.` — a section numeral — as body copy at 15px, and the paragraph
under it read as if it were floating: nothing anchored it.

## Decision

**A picture is an advertisement by two facts, and neither is enough alone.**

1. **Shape.** Its aspect is at least **6:1** (`image_rules.BANNER_ASPECT`). The size is the
   measured shape, or the size the source states in the file's own name
   (`page_bounds.image_size`, which the picture rules already trust — the banner has no entry in
   the shape store and its name says `1100x100`).
2. **Position.** It sits over an item's **head** (before its first block of words) or inside a
   **sponsor run** the detection already claimed.

The exclusion is recorded: `excluded.sponsor-banner {block, aspect, at}`, `at` = `item-head` or
`sponsor-run`. A 16:9 plate at a head prints — ratio 1.78 — and that control is the one a
shape-only rule fails.

**A section numeral is a subhead by two facts, and its second fact is that it *is* the numeral.**
`segments.MARK_NUMERAL.fullmatch` (the engine's own spelling) **and** the block is alone — the
whole block, no sentence around it. Then `kind: heading`, set at ADR-0084 §2's subhead step.
`"I. was not there."` fails the first fact and stays a paragraph. The second fact is **not** a
section boundary: `I.` at page 9 row 3 is at no boundary the engine records, so a boundary test
would pass this example by luck and fail on a numeral mid-page.

**Where this lives.** The picture rules moved out of `segments.py` into `image_rules.py` first,
as its own commit, verified by `sha256` of the rebuilt plans (`5c023716…`, `3e74fb06…` identical
before and after; a later rebuild differs only because `contract.py`/`folding.py` are being edited
by another writer). The rule was then added there, not to the paging code: `segments.py` stood at
1056 lines against a 1057 budget.

## Falsifiers

1. An 11:1 banner at an item's head → `excluded.sponsor-banner` with `{block, aspect: 11.0,
   at: "item-head"}`; page 9 row 0 no longer prints.
2. A 16:9 plate at the same head → **prints**; the story's own plate is still page 9 row 1.
3. `"I."` → `kind: heading` on page 9 row 3; `"I. was not there."` → stays a paragraph.
4. Deleting either fact reddens one direction: without the shape test, every head picture is
   claimed; without the position test, every wide picture anywhere is.

Tests: `backend/tests/test_composition_banners.py`, the two numeral cases in
`test_composition_subheads.py`.

## What this does not decide

- **Whether a panorama is an advertisement.** A 6:1 photograph of a landscape would be claimed at
  a head; the position test limits the blast radius, and a panorama opener is not a shape this
  paper prints today. If it becomes one, this ratio is the number to revisit.
- **Whether the shape store should measure banners.** The filename fact worked and needed no
  new machinery; measuring the asset is the better long-term source, and it is the shape pass's
  decision.
- **What a banner looks like in the reader.** It does not print at all; a page that loses its
  opening picture prints its words, and nothing says an ad was removed (the record does).
- **Subhead numbering itself** — whether a numeral should be kept, styled or dropped is ADR-0084
  §2's open question, not this one's.
