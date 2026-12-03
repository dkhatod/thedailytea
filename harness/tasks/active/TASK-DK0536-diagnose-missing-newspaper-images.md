---
id: TASK-DK0536
title: "Diagnose missing newspaper images"
owner: "Dhruv Khatod"
branch: ""
base: "0353721abd359e6a0e677152bc6bb75c4573efed"
status: NOT_STARTED
subproject: "composition"
depends_on: []
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

A story whose source states a picture prints that picture, whatever a run's budget happened to
reach: picture facts are keyed by the picture's address and are resolved at read time, an
unmeasured picture is owed work a compose pays, and a feed's own `<media:content>`,
`<media:thumbnail>`, image `<enclosure>` and `<itunes:image>` are read as pictures. Done means
the local pool's debt is zero, a formerly `skipped` row prints a measured picture, and The
Guardian's items carry the pictures its feed states.

## Non-goals

Do not change the composed page's shape, the number of pages a paper prints, the cut-out serving
route, or the style rows. Do not add a database table or a migration. Do not fetch an article
page for a picture.

## Definition
- **Assumptions and readings:** "images not showing" is one class of defect, not many: facts
  stored on a row that is never re-measured. The three symptom groups (skipped pictures, feed
  elements, empty frames) are three faces of it. The demo paper on the local database is the test
  material; the production invariants (append-only versions, repo scoping) are not relaxed.
- **Questions asked:** the owner chose "fix it properly, no demo clock" over the narrow visible
  fix, and asked for the root cause rather than the third symptom patch.
- **Beyond the ask:** derive the debt from the pool instead of adding a queue table, so the work
  list cannot disagree with the data; state the feed-element choice as a structured reason; keep
  the curated engine's purity by resolving in a service.
- **Raw material:** the pool on the local database (175 latest versions; 52 `skipped`), The
  Ankler's re-ingest (20 seen, 0 new versions, 15 still skipped), The Guardian's raw feed XML
  (`<media:content>` beside `<media:credit>`), `backend/app/services/picture_sizes.py`'s budgets
  (`MAX_QUALITY_PER_RUN = 24`, `MAX_SUBJECTS_PER_RUN = 8`).
- **Method and tools:** TDD at each seam; the app's own services (`saved` scripts call
  `pay_owed`, `run_ingest`, `ComposeService`) rather than SQL writes; `harness capture` for the
  findings; ADR-0127 for the decisions the doc triggers gate.
- **Independent proof:** the pool's owed count before and after; the picture count on a
  re-ingested real source; the gate (`make verify-fast`); a compose whose edition prints the
  pictures the store supplied.
- **Rewritten ask:** make a picture's facts belong to the picture rather than to the row that
  measured it, pay the pictures a run skipped, read the pictures a feed states, and prove it on
  the real pool and the real gate.

## Budget

One lane, no new dependencies, no migration. The measurement models already installed are the
only expensive part and stay budgeted.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the curated composer (`build_facts`) and the ingest store; the reader
  prints the result.
- **Plausible failure:** the store answers for an address the page does not print, or the debt
  list re-pays the same pictures for ever (found and fixed during the run: the selection now
  consults the store).
- **Falsifier:** a `skipped` payload must print a measured picture after the pass
  (`test_the_skipped_row_prints_the_measured_picture`), the debt must reach zero in one run of
  rounds (`pay_owed` on the demo pool), and The Guardian's pictured items must rise on a re-ingest.

## Plan

1. ADR-0127: facts belong to the address; debt is derived; the feed element policy.
2. `picture_facts_store` + write on decode + resolve in `CuratedComposeService`.
3. `picture_owed`: `owed_address`, `owed_rows`, `measure_owed`, `pay_owed`, wired into a manual
   compose before it prints.
4. The feed picture policy in `plugins/feedparse.py`, with the reason on the payload.
5. Speed: a manual compose stops refreshing (only a first edition waits for its sources).
6. Prove on the real pool, capture the lessons, gate.

## Progress

- 2026-12-02: root cause measured (52/175 `skipped`, permanent: The Ankler re-ingest wrote 0
  versions; 32/175 items had no picture at all while the feed stated one). Leaf fixes landed
  first (cut-out address ordering, first-edition budget) and are recorded as captures.
- 2026-12-02: generation timed. A manual compose was 95 s: refresh 20 s + owed pictures 0-34 s +
  compose 74 s. `cProfile` of the compose: `compose_plans` 61 s (`best_at` 58.8 s) and
  `editorial_set` 39 s (5712 `printed_cut` calls) — CPU-bound Python, ~600 M calls. Parallel frames
  were rejected as a design: `compose_plans` passes the print frame's `printed_cut_ends` into the
  later frame (`cut_ends=words`), so a4 must finish before phone starts and the style declares
  exactly those two frames. The 20 s refresh was dropped for every compose but a first edition.
- 2026-12-02: ADR-0127 written; store, resolver, debt pass and feed policy implemented with
  tests; the demo pool's debt paid from 51 to 0; The Guardian 20/45 → 45/50 pictured with 15
  stating `picture.from_feed`; edition 6 composed after the fix.

## Recall
### 2026-12-02T22:44:42+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts

- `docs/adr/0127-a-picture-fact-belongs-to-its-address.md`
- `backend/app/services/picture_facts_store.py`, `picture_facts_resolve.py`, `picture_owed.py`
- `backend/app/services/picture_sizes.py` (adopt the probed form first; remember facts)
- `backend/app/plugins/feedparse.py` (the feed picture policy)
- `backend/app/services/curated_compose.py` (resolve before `build_facts`),
  `backend/app/worker.py` (pay the debt before a manual compose; first-edition budget)
- tests: `test_feed_picture_policy.py`, `test_picture_owed.py`, `test_picture_forms.py`,
  `test_first_edition_worker.py`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| A picture a run skipped still prints a measured picture | `uv run pytest backend/tests/test_picture_owed.py` | 11 passed, including `test_the_skipped_row_prints_the_measured_picture` | The row itself is unchanged: the page prints because the store answers. A reader that reads payloads directly (the API's raw item endpoint) still sees `skipped`. |
| The feed's own picture elements become the item's picture | `uv run pytest backend/tests/test_feed_picture_policy.py` | 10 passed (media:content widest, thumbnail, image enclosure, itunes:image, body wins, `include_images: false`) | Offline fixtures only; the live proof is the re-ingest row below. |
| A real feed's pictures arrive on a real re-ingest | `run_ingest` on the local `theguardian` source | items with a picture 20/45 → 45/50; 15 state `picture.from_feed`; 25 new versions | One source, one run. The BBC/NPR feeds were not re-ingested here. |
| The pool's measurement debt is finite and drains | `pay_owed` on the demo pool, 8 rounds | owed 51 → 33 → 25 → 17 → 9 → 1 → 0, `failed: 0` | The compose path pays 8 per compose, so a large backlog takes days. Not proved on a thousand-item pool. |
| No schema, migration or scoping change | `git diff --stat backend/migrations backend/app/repositories` | empty | Nothing beyond this row. |
| A first edition waits for its sources instead of composing after the fastest | `uv run pytest backend/tests/test_first_edition_worker.py` | 3 passed; live: 6/6 sources, 180 s, 28 items, 10 pages | A source slower than the 300 s ceiling is still cut; the ceiling is a constant, not a measured policy. |
| A normal compose no longer waits for a fetch | `uv run pytest backend/tests/test_first_edition_worker.py` | 3 passed, including `test_only_a_first_edition_waits_for_a_fetch` | Measured as a 20 s saving on this machine; the compose itself (74 s) is unchanged. |
| Parallel frames would speed a compose | `cProfile` of one compose + `compose_plans`'s `cut_ends=words` | rejected: a4 decides the words phone prints, and the style declares two frames | Nothing beyond this row: no engine work was done, so the 74 s stands. |
| The gate is green on the final revision | `make verify-fast` | see Terminal Status | The full suite (`verify-full`, Playwright) was not run. |

## Blockers

None.

## Terminal Status

READY_FOR_REVIEW.
