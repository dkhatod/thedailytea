# Operating the engine

How to see, probe, and extend a composed paper. Check code changes with [tooling](tooling.md).

## The ways to see a paper

| Command / route | What it is | What it proves | What it does not prove |
|---|---|---|---|
| `uv run python scripts/page_png.py --day <day> --pages <n,n>` | One page composed by this checkout, shot through the real reader | The page a reader sees from this code; missing pictures named | Whole edition, chrome, or a night outside the corpus |
| `uv run python scripts/edition_reel/reel.py run` | Offline reel: composes/reuses each night's bundle, diffs plans against previous reel (`warm` fills cache first) | Compose, visual surface, and what moved since last reel | Nights outside corpus or uncached pictures |
| `uv run python scripts/probes/engine_ab.py --day <day> [--also-desk-free] [--pin <step>]` | One day composed two ways, pages shot side by side | Visual safety plus compose time and peak RSS delta | Landed default, second day/frame, or uncached pictures |
| `/papers/<slug>/editions/<number>` | Signed-in product reader | Drawn paper including frame split and article overlay | Storage or scope (see [auth and API](auth-and-api.md)) |
| `GET /v1/editions/{id}/plan?frame=a4[&page=n]` | Reader plan API (projected wire) | Drops judge fields, slices pages, returns `404` for foreign readers | Visual rendering |
| `/dev/curated?fixture=<name>&pictures=proxy` | Walking skeleton (`PagePlanView`, no session/chrome) | Drawing alone, including picture/cut-out proxies | Product behavior (`404` outside `dev`) |

## Corpus day resolution

One owner — `scripts/edition_reel/day_input.py::select_day` — resolves `--day`/`--days` for `page_png.py`, `reel.py`, `loop.py`, `engine_ab.py`, and `refetch_predating.py`:

- Pass an exact stem (`live-2026-11-16`, `day-2026-12-02@<hash>`) or an unambiguous bare date shorthand.
- Ambiguous names list their choices and exit nonzero; resolution never writes, warms, fetches, or renders.
- Missing pictures print the exact recovery command (`reel.py warm --corpus <dir> --measured <dir> --days <stem>`). `warm` is the network step; `run` is the offline proof.

## Layout invariants

`uv run python scripts/layout_invariants.py --fixtures` runs the canonical layout-invariant calibration (synthetic clean corpus + known-defect witnesses + a4/phone frame parity) in about a second with no database, network or compose. `--offline [--day <suffix>]` composes the committed fixture editions offline and judges the fresh plans; `--bundle <station-bundle>.json` judges a stored bundle's plans and reports any missing declared frame. The report is machine JSON (`--json-out`) plus a one-screen summary; exit 0 pass, 1 blocker/calibration, 2 unmeasured. The invariant register and threshold owners are in [composition engine](composition-engine.md#layout-invariants-and-the-canonical-harness); the CI static job (through verify-static-changed when a curated/style/harness file changes) and the pre-review capsule run `--fixtures`, not a copy of the checks.

## Workers, retry and stale publication

| Mechanism | Rule / bound | Owner |
|---|---|---|
| Fair claims | At most 1 running job per user by default, least-recently-served first, `FOR UPDATE SKIP LOCKED`; `MAX_JOBS_PER_TICK = 32` | `services/job_claims.py` |
| Lease & publish fence | Compose snapshots inputs, builds plans outside the DB, then locks paper/job rows `FOR UPDATE` to publish and enqueue ingest atomically | `services/compose_publication.py` |
| Stale retry | `stale_publish` (`stale_inputs` / `lease_lost`) retries at most **3 times** | `services/compose_publication.py` |
| Retryable errors | `rate_limit`, `dependency`, `unavailable` retry with jitter `min(5m, 15s × 2^(attempt-1))` within a 1-hour deadline | `core/job_retry.py` |
| Terminal states | Permanent errors → `failed`; exhausted/deadline-expired → `dead` (`deadline_exceeded`) | `services/job_completion.py` |
| Request replay | `job_requests` keeps canonical digest + `{job_id}` for 24 h (`409 job_in_flight` / `409 idempotency_key_mismatch`) | `api/v1/jobs.py` |
| Backpressure | Full global queue → `503 queue_saturated`; per-caller pending cap → `429 rate_limited` (both with `Retry-After`) | `api/v1/jobs.py` |
| Health snapshot | `uv run python -m app.ops jobs health` (read-only JSON; no pruner job runs yet) | `services/worker_health.py` |

- Job failures store typed `jobs.error {code, category, retryable, reason?}` under 4,096 bytes (`services/job_failures.py::failure_error`); unknown stored codes are hidden from lists.
- Cancellation locks the owned job row, refuses terminal jobs and any job with a `publication_requests` row, and serializes with the publish fence and ingest store.

The Postgres queue and publication storage design behind these contracts is [jobs and publishing](jobs-and-publishing.md).

## Extending and checking

- Add style data (section, cover family, bid term, face, mood, page part) in `backend/app/curated/styles/magazine/*.json` ([style authoring](style-authoring.md)).
- Ship a new desk or style pack under `backend/app/curated/packs/` and check with `make compose-ext ARGS="check <id>"` / `preview <id>` ([composition packs](composition-packs.md)).
- Engine additions follow [extension seams](extension-seams.md). Extension tests carry `parameter` (data change alone moves the paper) and `second_consumer` (second desk/source reuses it with data alone); enforced by `scripts/check_comments.py`.
- Core contract check: `uv run pytest backend/tests/test_curated_compose_plans.py backend/tests/test_curated_one_judge.py -q`.
- A plan test, a plan-API test, and a reader screenshot prove different boundaries — a passing suite does not prove pages look right.
