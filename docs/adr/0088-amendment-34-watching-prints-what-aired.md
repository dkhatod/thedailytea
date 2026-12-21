# ADR-0088 amendment 34: Watching prints what aired, and the route seeds per desk

- **Status:** accepted (manager, under the owner's grant of 1 December 2026; DECISIONS-LOG D17)
- **Date:** 2026-12-01
- **Amends:** ADR-0088 (`docs/adr/0088-the-curated-engine.md`), and by reference amendment 25
  (release batches) and amendment 23 (one judge, one whole-plan route)
- **Related:** `docs/curated-edition-design.md` §13 "Watching prints what aired";
  `docs/composition-engine.md` (reason codes); ORDER.md C5 (desk character as data)

## Context

The 1 December morning proved the paper could not print its own material. The day held six
episodes that had aired by the morning — *The Apothecary Diaries Season 3* E7–E9 and
*Black Clover Season 2* E7–E9 — the Watching desk claimed all six, and **no page printed one
of them**: the desk printed 22 AniList show cards (kind `article`, "1 min read") and 12
videos, and the episodes sat in More's source lines. The evidence is
`harness-local/agent-workflow/evidence/integration-health/REAL-DAY-WATCHING.md`, and the
measurement is the falsifier in `backend/tests/test_curated_watching_aired.py`.

Two engine rules caused it, and neither was a style value:

1. `editor/order.py::capped_rows` cut the rundown to its row cap **by selector weight**. An
   episode states no length, so `fit` is silent, and its airing is old, so `freshness` is
   silent: it scored zero and lost to every card. What the reader's world did last night was
   worth nothing against a listing of what it might do.
2. `editor/route.py::seed_decision` returned `decisions[0]`. The style lists `anime.grid`
   before `news.front`, so the day the episodes printed, the anime form would have taken the
   whole edition: `art.route` would name a form whose recipe draws one department as the whole
   paper (`flow/form_compose.py`), and the A4 frame refused
   (`T is 41.92 px, wider than the 0 px measure`) or the paper became one page.

## Decision

1. **An episode that aired by the morning holds its rundown row.** `editor/batches.py` states
   the one fact and the one cut: `morning(day)` (06:30, the reader's clock) and
   `aired_by(item, day)` (`kind == "episode"` and the item's own `when.at` at or before it).
   `capped_rows` keeps those rows ahead of the cap, beside the form-refused rows it already
   keeps: the day's own material is not what a source line in More is for. The rule reads a
   typed fact and names no desk, so a second section that prints episodes gets it unchanged.
2. **One show since the last edition is one band that states its range.** The band is the
   editor's (`editor/batches.py::group_batches`), and the printed band groups what the paper
   prints, so it states no release window (`window_days=None`). The plugin's seven-day window
   remains the default for a source's backlog, and `dropped_together` keeps its own style row
   (`release_batches`): a binge drop's numeral is a style decision, not this rule's.
3. **The route seeds per desk.** `editor/route.py::seed_decisions` returns one decision per
   desk — the first matching route the style offers that desk — and `seed_decision` names the
   edition's incumbent: a route that **contributes** pages when the paper has more than one
   department (a recipe with a named composition draws one department as the whole paper, so
   it cannot own a paper of several), then the seed of the desk that holds the lead, then the
   desk that prints the most items. A one-department day may still give the whole paper to its
   form, which is how the anime look prints. Each seated seed rides its desk as the typed
   reason `route.desk` (`{route_id, form, rung, entries, incumbent}`), whose sentence is a
   style row (`styles/magazine/words.json`).
4. **What this amendment does not decide.** One `FormDirection` per decision and a composition
   that draws a desk's own pages wait for their consumer: `flow/compile_form_marks.py::apply_form_marks`
   stamps **every** form on **every** page today, and `flow/composition.py::render_composition`
   returns the drawn sheets as the whole plan. Until those two read a page's desk, a second
   form in `art.forms` would repaint the news pages with the Watching kicker and palette. The
   editor therefore emits the incumbent's form and states every other desk's seed as a reason.

## Consequences

- The 1 December paper prints the six aired episodes on its Watching pages, and the Anime route
  takes the two-show poster rung (`anime.poster`, composition `watch.diptych`) for the Watching
  desk. The edition's own form stays `news.front`, so the A4 paper still composes 15 pages.
- A day of many aired episodes prints them instead of its least valuable cards: six rows of the
  24-row rundown now belong to the day's material. The cards stay reachable in More.
- The rendered Watching pages remain a numbered list, not a cinema: the band grouping exists in
  the plan, and the page draws item rows. That is the flow's per-desk composition (item 4) and
  page-shapes' continuation pages (`flow/watch_continuation.py`), named in the exit evidence.
- `route.desk` is a new reason code, so a style that omits it fails `validate_route` with
  `route.unknown_reason_code`: the words are data, as every other code's are.
