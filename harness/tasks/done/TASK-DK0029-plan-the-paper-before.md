---
id: TASK-DK0029
title: Plan the paper before it is generated
status: ABANDONED
created: 2026-10-18
subproject: composition
depends_on: TASK-DK0028
---

## Goal

A generation request carries what the reader actually chose: how far back to
look, the type, and where things sit. Today the window is per-section layout
data with a `7d` default and no way to say "give me a month" without editing
layout JSON.

## Non-goals

- No new table and no migration: the window is a compose argument, the rest is
  layout the profile already stores.
- No second place for type: `type_spec` stays the composer's alone.
- No reader change: the paper keeps printing whatever the composer decided.

## Definition

- **What a professional would add that the request did not ask for:** the
  request is *recorded on the edition*. A paper that covers 30 days must say so,
  and the same record lets a later compose explain why it saw what it saw. The
  edition already freezes layout, geometry and type; the window belongs beside
  them so a paper is reproducible after the setting changes.
- **Raw material:** `backend/app/services/compose.py` (the window is
  `section.get("window", DEFAULT_WINDOW)` per section, `_window_delta` parses
  `Nh|Nd|Nw|today` and rejects over 366 days), `backend/app/core/papers.py`
  (`DEFAULT_WINDOW = "7d"`), `compose.py`'s request shape, and the measured
  editions where 104 items fell outside 7 days against 1 printed.
- **Methods:** TDD against the compose service: a request-level `window`
  overrides each section's own, an absent one keeps today's per-section
  behaviour, and an unparseable or over-366-day value answers 422 rather than
  being silently clamped. Then expose it through the compose API schema and the
  SvelteKit route, and render the covered period in the dateline.
- **What, other than the agent, shows it is right:** the database. For one real
  corpus, compose twice — 7d and 30d — and diff `edition_items` counts and
  `edition_cuts.cut_window_count`; the second must print strictly more and the
  first edition's counters must not change.
- **The request restated:** "when I plan a paper, I choose how far back it looks;
  a week is the default, and the paper tells me which period it covered."

## Plan

1. Compose request gains an optional `window`; per-section windows still win
   when the request is silent (so nothing changes for existing callers).
2. `_window_delta`'s validation is reused, not duplicated: one parser, one set of
   errors.
3. The frozen edition records the requested window so the dateline and a later
   audit can state it.
4. Planning surface for type and placement is a separate slice: the layout
   editor writes `layout`, and this task only makes the window a first-class
   argument so that slice has something to post.

## Blockers

Needs a decision at implementation time: whether a request-level window overrides
every section or only those that name none. The former is simpler to explain; the
latter preserves per-section intent (a weather brief at 24h inside a monthly
paper).

## Terminal Status

NOT_STARTED

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
