---
governs: backend/app/core/retention.py backend/migrations/versions/ backend/app/plugins/
verified: 2026-12-23
---

# Extension seams

Make the right things additive; reserve only what is cheap now and painful to retrofit. Plugin mechanics are in [plugins](plugins.md). Admin content reads are scoped to the active admin session; the baseline has no `audit_log` table; re-add audit only with a real writer and retention policy.

Derived values carry their version: `item_versions` has `canonical_url_version` and `content_hash_version`; `papers` has generated `schedule_schema`; editions carry `plan_schema_version` and `renderer_version`. A future change to one rule is a backfill scoped by version, not a silent reinterpretation of every stored row.

## Live seams

| Idea | Current owner / seam | Additive next step |
|---|---|---|
| Retention registry | `backend/app/core/retention.py` `RETENTION_REGISTRY` (enforced against the baseline migration and live catalog by tests) | A new kept table registers its pin or is refused; retention is policy only, no job runs. |
| Module import boundaries | `pyproject.toml` `[tool.importlinter]` contracts | A new module brings its own routes, services, repositories and job kinds registered at startup, and talks to the rest through IDs and jobs. |
| Source behaviour | `backend/app/curated/facts/adapters/` declares `Capabilities` | A channel/grouping/row behaviour is a flag in the adapter, never a source name in an engine file. |
| New item kinds | Open item envelope (`type`, `schema_version`, `payload`); types in `plugins/*/plugin.toml` | Add a type/schema version; unknown types render through the generic fallback. An event carries `payload.starts_at` (`app.core.itemtime`). |
| Source settings | JSON Schema in `config.schema.json`; `data_class` and `timeout_s` manifest fields | New settings and write-only secrets are schema rows, not code. |
| Source identity | Top-level `"readOnly": true` fields in the plugin's `config.schema.json` (the only keys feeding `config_hash`; no core plugin map) | An operator plugin declares its identity fields in its schema; `POST /v1/sources/plugin` follows it with no backend edit. A schema without identity is refused at manifest load (`missing_identity`); a broken catalog row is `422 plugin_identity_missing`. |
| Connected accounts | Manifest `[auth]` + `connection_id` | Add a provider behind the account service; plugin sees only a per-call `access_token`. |
| Catalogues and collections | Feature module + side tables pinning item versions under the retention registry | No new core table; keep positions in entries. |
| Summarizer | Name-only interface | Cache per item version/provider; fall back to first-sentence extraction. |
| Sharing | Feature module + revocable token route | Pin an item version; no workspace exposure. |
| Models folder | `MODELS_DIR`, instance-level like plugins | Suggestions/downloads stay operator-controlled. |

## Deliberately not reserved

API tokens for third-party clients, public or unauthenticated edition links, social login, outbound email (a `Mailer` name only), and browser code upload for plugins. Plugin code installation is operator-only; end users configure declarative sources. Code plugins never install from the web.
