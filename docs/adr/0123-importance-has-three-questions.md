# ADR-0123: Importance has three questions: what matters, how much room, what form

- **Status:** accepted by the owner (2 Dec 2026, DECISIONS-LOG D208). **Built after Edition 1.** The owner's priority
  is that every source prints beautifully on the ADR-0122 foundation first. Story threads and the attention budget wait in
  the backlog. Two defects this ADR found are print defects, and they ship in Edition 1: a lettered cover plate, and the
  front matter that repeats itself.
- **Date:** 2026-12-02
- **Related:** ADR-0088 amendment 10 (the edited paper; it rejected clustering "until the lexical match is shown to fall
  short"), ADR-0114 (candidate forms), ADR-0117 (the edition holds), ADR-0121 (the page negotiates with its material),
  ADR-0122 (the page can draw anything), design §13 "Story threads".

## Context

The cover art pass on the night of 1 December 2026 asked three questions: what matters tonight, how much room it earns,
and what form its material offers. The engine answers all three with one number per item. `editor/order.py`
`eligible_leads` sorts by `weight × art_capacity(picture)`. As a result:

- Thirteen items about Nvidia and Jensen Huang came from hnrss, theverge, platformer and YouTube (BBC, Vox). The paper
  showed them as thirteen unrelated items. The edition led with a single essay instead.
- An honest picture multiplies a story's rank, against amendment 10 ("a picture must not make a story important").
- The cover plate was the essay's own title card, so the headline printed twice.
- The contents page measures the day in minutes, while the pages give room by shape and cap. Two currencies tell two
  stories.

## Decision

1. **What matters is the salience of a thread.** A thread is a set of items that tell one story. The editor states it
   as a fact: its members, the reason each one joined, its independent sources and its desks. Salience is computed from
   the editor's weight, convergence (independent sources × desks) and the reader's affinity. Each term is a style row.
   A thread of one item is the normal case.
2. **How much room is one attention budget.** Salience becomes a share of pages, a position and a size. The edition
   states the budget per thread and per desk, and the contents draws the same currency.
3. **What form comes from the material's offers** (ADR-0121): a portrait with a print-size mask, a calm region for
   type, several strong pictures, or no picture at all. **A picture chooses the form, never the rank.**
4. **The cover is a family of forms** (ADR-0114), chosen by the leading thread's offers: the thread portrait (the
   figure in front of the masthead, ADR-0122), the quiet picture (type in the picture's calm region), the day in strips,
   the colour of the day, and type-led. Each form states its reason.

## Consequences

- Gaps G28 to G35 (`harness-local/agent-workflow/EXTENSIBILITY-GAPS.md`) are the work list.
- A new fact, the calm region of a picture, serves both the cover and the YouTube feature title.
- The method that detects threads is an offer. The model study (ML1) chooses it, and amendment 10's rejection is
  reopened by this evidence.
