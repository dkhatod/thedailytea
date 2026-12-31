---
governs: backend/app/core/retention.py backend/migrations/versions/ backend/app/plugins/ backend/app/services/reader_plan.py frontend/src/lib/curated/page-plan.ts frontend/src/lib/curated/page-plan-wire.ts scripts/ext.py scripts/ext_recipe/
verified: 2026-12-31
---

# Extension seams

Make the right things additive; reserve only what is cheap now and painful to retrofit. Plugin mechanics live in [plugins](plugins.md). Admin content reads are scoped to the active admin session; the baseline has no `audit_log` table.

Derived values carry explicit versions so future changes are scoped backfills, not silent reinterpretations: `item_versions.{canonical_url_version, content_hash_version}`, `papers.schedule_schema`, and editions' `plan_schema_version` / `renderer_version`.

## Source plugin front door

| Command | What it does |
|---|---|
| `make ext ARGS="list"` | Lists every source plugin with identity and setting fields |
| `make ext ARGS="new source <id> --dir <plugins-dir>"` | Atomically scaffolds a plugin from `scripts/ext_recipe/source` (`--dir plugins` for first-party) |
| `make ext ARGS="check [<folder>]"` | Checks one folder or the whole repo offline |

Run `uv run python scripts/ext.py <mode>` directly when you need distinct exit codes (`0` clean, `1` findings, `2` NOT MEASURED). The checked example `backend/tests/fixtures/plugins/recipe_demo` is generated from the recipe and verified by `scripts/tests/test_ext.py`.

**What `check` enforces** (via `backend/app/plugins/manifest.py`):
- Folder name equals manifest `id`; `README.md` heading matches manifest name.
- `<id>/__init__.py` exports `async def fetch(ctx, config)` (2 positional args, no extra required params).
- `config.schema.json` declares at least one top-level `"readOnly": true` identity field (non-secret, required or defaulted).
- Imports stay inside the plugin SDK (`app.plugins.{sdk,feedparse,feedpages,fullstory,recipe}`), relative siblings, and non-DB libraries.
- Direct HTTP calls (`httpx`, `requests`, `aiohttp`, `urllib3`, `http.client`, `urllib.request`) are flagged as `direct_http` (use `ctx.http`; exception-only refs like `httpx.HTTPError` pass). Static check only — not a runtime sandbox.
- Repo mode also checks recipe→example drift and this page. Every finding prints a typed code (`missing_manifest`, `forbidden_import`, `direct_http`, `manifest_missing_identity`, etc.) and a fix.

## Live seams

| Idea | Current owner / seam | Additive next step |
|---|---|---|
| Retention registry | `backend/app/core/retention.py` (`RETENTION_REGISTRY`, `PIN_RULES`, `RETENTION_CLASSES`, `RETENTION_MODES`) | Register pin/pointer edge for any new kept table ([data model](data-model.md) §8) |
| Module import boundaries | `pyproject.toml` `[tool.importlinter]` (16 contracts) | New modules bring their own routes/services/repos/jobs and communicate by IDs and jobs |
| Extension packages | `backend/app/services/extension_catalog.py`, `GET /v1/extensions` ([extensions](extensions.md)) | Needs contract owner, permissions, trust tier, and second-consumer proof |
| Source behaviour | `backend/app/curated/facts/adapters/` (`Capabilities`) | Declare flags on the adapter — never a source name in engine code |
| Style / desk packs | `backend/app/curated/packs/<id>/pack.json`, `make compose-ext` ([composition packs](composition-packs.md)) | Additive data-only pack folder (`tokens.json` override limited to `colour`/`type`/`space`) |
| New item kinds | Open envelope (`type`, `schema_version`, `payload`) in `plugins/*/plugin.toml` | Unknown types render via generic fallback; events use `payload.starts_at` |
| Source settings & identity | JSON Schema Draft 2020-12 (`config.schema.json`) | Settings, write-only secrets (`secret: true`), and identity keys (`readOnly: true`) are schema data |
| Capabilities & preview | `[capabilities]` in `plugin.toml`, optional `search()` / `match_url()`, `POST /v1/sources/preview` | Catalogue, preview, URL detection, and unsupported states follow without backend maps |
| Connected accounts | Manifest `[auth]` + `connection_id` | Provider sits behind the account service; plugin receives only per-call `access_token` |
| Catalogues & collections | Side tables pinning item versions under retention registry | No new core table; keep positions in entries |
| Summarizer | Name-only interface | Cache per item version/provider; fall back to first-sentence extraction |
| Sharing | Feature module + revocable token route | Pin an item version; no workspace exposure |
| Models folder | `MODELS_DIR` (instance-level) | Downloads stay operator-controlled |
| Reader features | Frozen edition + `services/reader_plan.py` → `ReaderPagePlan` (`frontend/src/lib/curated/page-plan-wire.ts`) | Layer over frozen bytes; see [boundary](#reader-extension-boundary) |

## Reader extension boundary

Frozen editions are immutable: manifest v1 (`ROLES = {"plan", "wire"}`), stored `PagePlan`, wire bytes, and per-coding ETags never change.

- **Frozen bytes:** Adding, changing, or removing a reader feature leaves stored plans, wire bytes, and ETags unchanged.
- **Notebook returns:** Resolve via existing highlight version, block, and range (scoped by origin edition); absent/ambiguous locations open the article with an explicit unavailable location rather than guessing a page.
- **Static fallback:** Unknown or unavailable overlays degrade to the static reader.
- **No storage in this slice:** Persistent layers need a retention registry entry, owner-scoped queries (`404` for foreign resources), erase ordering, and a publication digest review.

## Deliberately not reserved

API tokens for third-party clients, public/unauthenticated edition links, social login, outbound email (`Mailer` name only), and browser code upload for plugins. Plugin code installation is operator-only.
