# Operating the engine

How to see, probe and extend a composed paper. Commands listed here are the engine's proof owners; check a change with [tooling](tooling.md).

## The ways to see a paper

| Command | What it is | What it proves | What it does not prove |
|---|---|---|---|
| `uv run python scripts/page_png.py --day <day> --pages <n,n>` | One page of one night, composed by this checkout's engine, shot through the real reader. | The page a reader would see from this code, missing pictures named. | Whole edition, chrome, or a night not in the corpus. |
| `uv run python scripts/edition_reel/reel.py run` | Offline reel: composes or reuses each night's bundle, shoots two sheets per night, diffs plans against the previous reel. `warm` fills the picture cache first. | Compose, visual surface and what moved since the last reel. | A night outside the corpus or pictures absent from the cache. |
| `uv run python scripts/probes/engine_ab.py --day <day> [--also-desk-free] [--pin <step>]` | One day composed two ways, every page shot, pairs side by side. | Whether an engine, style or pin change is safe as pages a reader sees, and its composition/second/peak cost. | The landed default, a second day/frame, or uncached pictures. |
| `/papers/<slug>/editions/<number>` | The signed-in product reader with edition payload and plan URL. | The paper as the reader draws it, including frame split and article overlay. | Storage or scope (see [auth and API](auth-and-api.md)). |
| `GET /v1/editions/{id}/plan?frame=a4[&page=n]` | Reader plan API: projected wire of the stored plan. | The wire drops judge fields, slices pages and gives another reader 404. | That it draws; the reader draws the bytes. |
| `/dev/curated?fixture=<name>&pictures=proxy` | Walking skeleton: a plan file drawn by `PagePlanView`, no session or chrome. | Drawing alone, including picture/cut-out proxies. | Product behaviour: 404 outside `dev`. |

## Corpus day resolution

One owner, `scripts/edition_reel/day_input.py::select_day`, resolves every `--day`/`--days` for `page_png.py`, `reel.py`, `loop.py`, `engine_ab.py` and `refetch_predating.py`. Name an exact eligible stem (`live-2026-11-16`, `day-2026-12-02@<hash>`), or a bare date/unique shorthand; an exact stem wins in declared root order, a bare date must match exactly one eligible day in scope, and ambiguity lists the choices and exits nonzero. Resolution reads directories only and writes, warms, fetches or renders nothing. A missing bundle or absent picture is named rather than silently empty, and the missing-picture message prints the exact recovery command `reel.py warm --corpus <dir> --measured <dir> --days <stem>`; `reel warm` is the network step and `run` is the offline proof. Freeze the pool for comparisons before claiming a speed difference.

## Workers, retry and stale publication

The worker tick claims fair bounded batches across users (at most one running job per user by default, least-recently-served first, `FOR UPDATE SKIP LOCKED`) and runs each claim on its own session; each user is served once per tick, so a slow job delays its own user, not every other user. Execution may be retried after a crash and stale lease, while one job id has at most one committed publication. The compose job passes the owned user and holds a worker lease fenced on `(job_id, worker, attempt)`; the final transaction holds the paper and job rows `FOR UPDATE` and enqueues ingest with the domain write in one transaction. A stale publication is the internal job error `stale_publish` carried through `backend/app/services/job_failures.py::failure_code` / `failure_result` with structured reason `{"kind": "publication", "code": "stale_inputs", "params": {"attempts": n}}` or `{"kind": "publication", "code": "lease_lost", "params": {}}`; the job retries stale work at most 3 times. The after-plan picture pass reads in a short session and then decodes and fetches outside any transaction, so no stale work is published after a changed section, zone, lease or intervening issue. Job failures persist typed `jobs.error {code, category, retryable, reason?}` through `backend/app/services/job_failures.py::failure_error`; `job_requests` is the 24-hour idempotent replay baseline (no pruner or replay/cancel writer yet).

## Extending and checking

- Add style data (section, cover family, bid term, face, mood, page part) through `backend/app/curated/styles/magazine/*.json` — examples in [style authoring](style-authoring.md). A net-new desk or style variation can ship as a data-first pack under `backend/app/curated/packs/`: `make compose-ext ARGS="check <id>"` and `preview <id>` ([composition packs](composition-packs.md)). Engine additions use [extension seams](extension-seams.md).
- The extension test convention: tests for an extension carry `parameter` (change data alone changes the paper) and `second_consumer` (another desk/source uses it with data alone); `scripts/check_comments.py` and the land gate enforce the marker. The curated contract tests live under `backend/tests/test_curated_*.py`; run `uv run pytest backend/tests/test_curated_compose_plans.py backend/tests/test_curated_one_judge.py -q` for the core.
- Green means the named probe ran and its output was read. A plan test, a plan-API test and a reader screenshot prove different boundaries; a passing suite does not prove pages look right.
