# perf-edition-open-1 — work log

**Base:** 685f8aefd6a652c5be1bd22eebfbdf2b73d11fea (r13) · **Branch:** lane/perf-edition-open-1
**Scope:** GET /v1/editions/{id} edition detail read (scout opportunity 1)

## Reframe and ambition

The warm reader path is not slow because of transfer or layout. The edition detail route was
reading and JSON-decoding the complete stored `composer_plan` and every `page_plan` JSONB document
only to return one integer, `owed_pictures`, and one index-row number, while running four sequential
queries. The goal is that opening an edition does not make the API pay for facts the response does
not send: work should scale with the pictures printed, not with the full plan bytes.

## What changed

- Added `app/repositories/edition_detail.py`: EditionDetailReadRepo reads the edition row, its
  items, and the plan picture candidates from the stored JSONB with `jsonb_path_query` `strict`
  predicates instead of transferring the plans to Python. The edition query also folds the two
  `read_clearings` lookups and derives `plan_index_rows` with the same strict-int rule as
  `composer_record.plan_index_rows`.
- Added `app/services/edition_detail.py`: assembles the same `EditionDetailResponse` from the
  compact reads; kept entry-image picture walking, `quiet_sections`, generations, notes and
  response exclusion unchanged.
- `app/services/picture_page_need.py`: extracted `owed_from_pictures`; `printed_owed` now
  delegates to it. The owed rule is unchanged: any printed occurrence not missing/absent counts;
  duplicates cannot mask an unmarked occurrence; empty/whitespace addresses are skipped; facts are
  read live at the current version per request.
- `app/api/v1/editions.py`: get_edition delegates to the service; the route stays thin and shrinks
  by ~100 lines.
- No public response fields, reason codes, scoping, append-only data, schema, dependencies or
  harness settings changed.

## Paired local probes (same scratch fixture, warm, in-process ASGI)

Fixture: three synthetic editions seeded on a disposable Postgres at Alembic head, using plan
documents copied from the local dev DB (8, 60 and 263 items; two page plans each; generic synthetic
items/session). Facts store empty and isolated. Identical fixtures and requests before and after.

| items | plan text bytes read before | compact candidate rows / bytes after | plan fetch+decode + walk before (ms) | extract SQL + owed after (ms) | route p50 before | route p50 after | drop |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 503,314 | 8 rows / 4,078 B | 7.64 + 1.98 | 4.22 + 0.10 | 14.433 ms | 8.662 ms | -40% |
| 60 | 2,435,823 | 79 rows / 25,320 B | 29.40 + 8.00 | 11.72 + 0.35 | 50.042 ms | 19.805 ms | -60% |
| 263 | 18,071,090 | 156 rows / 99,918 B | 186.56 + 48.38 | 73.91 + 0.79 | 264.255 ms | 95.777 ms | -64% |

Route p50 is the median of three alternating base/after rounds (50 measured requests each, warm) on
this machine at load average ~8; paired base/after controls (old-style fetch+decode+walk) were
10.05/10.83, 46.01/42.54 and 250.62/267.00 ms, confirming the same load across arms.

- Route SQL statements touching editions/items/clearings/page plans: **4 -> 3** (edition+clearings
  +index, items, plan pictures). No full plan columns are returned to Python by the new reads.
- Response SHA-256 and weak ETag were **byte-identical** for all three editions before/after:
  - 8: sha256 `77254ccd…7d06`, etag `e28a623b…1a4`, owed 6
  - 60: sha256 `e2d8e040…8a`, etag `8118afb5…074`, owed 42
  - 263: sha256 `171324d7…923`, etag `741eb76f…935`, owed 84
- Plan work accounted for 70% (8), 92% (60), 95% (263) of baseline route p50; above the 5% stop line.

## Red -> green and equivalence tests

New file `backend/tests/test_edition_detail_compact.py` (slow DB tests):

- **Red before:** query-count assertion failed on the baseline: `4 == 3` with the legacy four
  statements. **Green after:** the same edge fixture passes with exactly 3 statements.
- The fixture covers: missing-on-one-occurrence plus unmarked duplicate, boolean-vs-string
  `missing`, `unmeasured_reason: absent`, whitespace/empty/non-string urls, nested arrays/objects,
  nested picture-inside-picture, a node carrying both picture dict and `type: picture/src`, page
  primitive `missing/unmeasured_reason` flags dropped by the bare-src branch, entry images, live
  facts changes and stale facts version.
- Parity against the reference `printed_owed` and `plan_index_rows` (including bool/float/string
  rejection, first-valid selection, non-array `pages` -> None).
- Folding `read_clearings` preserves values and defaults both to 0 when rows are absent.
- Scaling test: a 600 KB filler edition returns the same candidate rows/owed and the same 3
  statements as its tiny twin, and the edition read mapping contains no full plan keys.

Commands and results:

- `TEST_DATABASE_URL=postgresql://localhost:5432/perf_edition_open_test uv run --no-sync pytest
  backend/tests/test_edition_detail_compact.py backend/tests/test_picture_page_need.py
  backend/tests/test_edition_read_path.py backend/tests/test_edition_plan_wire.py
  backend/tests/test_edition_preview_curated.py -q --no-header` -> **41 passed**.
- `ruff check` / `ruff format --check` / `pyrefly check` on the five changed files -> green.
- `python scripts/import_contracts.py --base 685f8aef…` -> green.
- `python scripts/check_sizes.py --changed 685f8aef…` -> 5 files, 0 over budget, 0 over ceiling.
- `python scripts/check_comments.py --changed 685f8aef…` -> 0 unmarked comments added.

## Honest limits

- Probes are local, warm, in-process ASGI measurements against a disposable scratch database; no
  production telemetry, SvelteKit/network/browser TTFB, full benchmark refresh, or Atlas calls were
  measured. The three fixtures use plans copied from the local dev DB into scratch and generic
  synthetic items, not a frozen 60-item production pool.
- SQL extraction still traverses the stored JSONB server-side (263-item extraction 68.9 ms p50), so
  work is not perfectly invariant to plan bytes; the win is eliminating the multi-megabyte plan
  transfer into Python and its decode/walk, and removing one round trip. Atlas's 60 detail reads
  would compound this win but were not part of this lane.
- `owed_pictures` remains in the public response and is still computed live; the frontend reader
  ignores it today, but the API contract and tests require it. No publish-time cached scalar was
  added, so facts changes remain reflected immediately.
- No push or merge to main; rollback is the service/repository addition plus route delegation.


## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=postgresql://localhost:5432/perf_edition_open_test uv run --no-sync pytest backend/tests/test_edition_detail_compact.py backend/tests/test_picture_page_need.py backend/tests/test_edition_read_path.py backend/tests/test_edition_plan_wire.py backend/tests/test_edition_preview_curated.py -q --no-header", "exit": 0, "why": "reported 41 passed in the existing log"}
{"t": null, "stamp": "none", "cmd": "ruff check && ruff format --check && pyrefly check on the five changed files", "exit": 0, "why": "reported green in the existing log"}
{"t": null, "stamp": "none", "cmd": "python scripts/import_contracts.py --base 685f8aef…", "exit": 0, "why": "reported green in the existing log"}
{"t": null, "stamp": "none", "cmd": "python scripts/check_sizes.py --changed 685f8aef…", "exit": 0, "why": "reported 5 files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "python scripts/check_comments.py --changed 685f8aef…", "exit": 0, "why": "reported 0 unmarked comments added"}
```

## 10. Tools I did not use, and why

- `make explain` — not_known: the lane's existing log records the scope from the brief.
- `make cost` — not_run: no repeated expensive command recorded.
- `make verdict` — not_run: no merge verdict recorded.
- `make lanes` — not_used: isolated lane, no shared-checkout claims recorded.
