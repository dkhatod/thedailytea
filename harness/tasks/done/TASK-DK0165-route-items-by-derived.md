# TASK-DK0165 — Route items by derived origin and kind tags

Split out of TASK-DK0164 (2026-11-07). That task keeps composition and claiming;
this one owns the source-tag vocabulary, item-kind routing, the collision
conversion and its dry run. ADR-0052 holds the reasoning for both.

## Definition

Owner decisions:

- Sources carry default **origin** and **kind** tags: `#substack` for Substack,
  `#video` for video.
- `#video` selects **standalone video items only**, including from a mixed source.
  An embedded video inside an article does not become a separate item.
- A flat selector list keeps **OR**. AND is an **explicit group** whose terms must
  all match. `#substack` plus `#video` in a flat list means all Substack items
  plus standalone videos from any source.
- A reader **may narrow** a source to a subset of the kinds its plugin declares.
  Widening is refused.
- Source tags are **editable fields**, not read-only chips. The stored plugin
  identity and declared kinds stay the validating facts, so an edited tag routes
  selection without making the paper assert a capability the plugin lacks.
- Defaults apply to **existing** sources as well as new ones, while custom tags
  are kept. Saved selection results may change; the owner accepted that.
- A custom tag that collides with a kind word is **converted into a renameable
  source label** with a one-time notice, so an old section keeps its set.
- Before any backfill: a deterministic **per-user dry run** that names each
  affected selector and counts items before and after.

## Done so far

- `backend/app/composition/kinds.py` — the kind vocabulary, derived from
  `DEFAULT_LOOKS` and the facet adapters, so the matcher and the seeding cannot
  drift. `backend/tests/test_dk0164_kind_vocabulary.py` fails when an installed
  plugin declares a kind outside it. It caught real drift on the first run:
  `anime_episode` and `photo` were printable but were not kind words.
- `backend/app/services/compose.py` — `Feed.groups`, `groups` parsing in
  `_feed_of`, and `_selects`, which resolves each term per candidate: origin and
  channel words match the source, kind words match the item's own kind and only
  where the source offers it.
- `backend/app/services/layouts.py` — `feed.groups` is validated; a bare string,
  an empty group, a non-name term and a non-list are refused with exact field
  paths.
- `backend/app/services/source_tags.py` — the pure planner: declared kinds added,
  a colliding kind word becomes `video-label` (numbered when taken), other custom
  tags untouched, output ordered by alias and stable under input order.
- `backend/app/services/source_tag_report.py` and
  `GET /v1/sources/tag-dry-run` — the read-only report. It plans the edits, then
  compares every stored section and block selector against the composer's own
  matcher on that paper's own pool, reporting gained and lost aliases with item
  counts before and after.
- Evidence: `test_dk0164_kind_vocabulary.py`, `test_dk0164_tag_routing_spec.py`,
  `test_dk0164_tag_collision_probe.py`, `test_dk0164_feed_groups_layout.py`,
  `test_dk0164_source_tag_dry_run.py`, `test_dk0164_tag_report_db.py`,
  `test_dk0164_tag_dry_run_api.py`.

`make verify-fast` passed on the last change (1153 tests, svelte-check clean).

## Open

1. The editor and settings UI: nothing writes `feed.groups`, and no surface shows
   the derived tags as editable fields.
2. An explicit **apply** path for the plan. Nothing writes today; the report is
   read-only by design.
3. The one-time notice that tells a reader their colliding tag became a label.
4. Reserved-name enforcement on save, and the legacy pass-through for tags that
   already exist.
5. Plugin contract for kind seeding, and the narrowing validation that refuses
   widening.
6. Frontend surfacing of the report; then the full gate, which this task has not
   run.

## Verification

**`make verify-fast` passed on the last change (EXIT=0):** ruff, Pyrefly,
import-linter, backend and harness fast tests (**1153 passed**, 6 skipped, 481
deselected — the new API test is `slow`), svelte-check (0 errors, 0 warnings),
`check`, and `scrub`. `make docs-openapi` regenerated `openapi.json` and the
TypeScript client for the new route.

That gate covers this task's files. Do not reuse it after a code change: run
`make verify-fast` again, and `--full` once frontend work lands.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
