---
governs: backend/app/services/extension_catalog.py backend/app/api/v1/plugins.py frontend/src/routes/extensions/
verified: 2026-12-30
---

# Extensions: packages and capability contracts

One user-facing noun is **Extensions**. A source plugin and a composition look are different
capability contracts, not two plugin systems. The **package** is the distribution unit; each
**capability** keeps its own kind, contract version, permissions, trust tier, install policy and
status.

## Model

A package has `id`, `name`, `version`, `owner`, `license`, `compatibility`, optional
`description` and `preview`, and one or more `capabilities`. Each capability has:

| Field | Meaning |
| --- | --- |
| `kind` | `source` (fetches and ingests external material) or `style` (data-only visual vocabulary). Unknown kinds fail closed with `422 unsupported_capability`. |
| `contract` | The owning contract and version: `source-plugin@1` or `style-pack@1`. A mismatch fails closed with `422 unsupported_capability`. |
| `entry`, `assets` | The entry point or style directory and its owned assets. |
| `permissions` | Least privilege by kind: `source` may claim `network` and `secrets`; `style` may claim only `layout`. A permission outside the kind fails closed with `422 invalid_capability`. |
| `trust_tier`, `install_policy` | Owned by the kind, never self-asserted: `source` is `operator_code` / `operator_only`; `style` is `data_only` / `user_safe`. |
| `status`, `used_by` | `enabled` or `disabled` per capability; the user's live papers that currently use it. |

A package may combine capabilities, for example a feed and its look, but installing or enabling
one capability never grants another's permissions. `toggle_capability` changes one capability's
status on a copy and leaves its siblings, permissions, package version and frozen editions
untouched.

## Read model and API

`GET /v1/extensions` returns the signed-in user's catalog as a list of packages with capabilities
and `used_by` paper names, scoped by `user_id` through the profile and source repositories.
Source packages are derived from the loaded `plugins` catalog and manifest config schemas; the
bundled `magazine` style is a style package whose version, schema version and assets come from
the style owner. A source's read-only quality tier and capability card live in
[plugins](plugins.md#quality-card); the catalog does not grade packages. A package with an
unknown or mismatched capability is refused rather than silently skipped. The existing `GET /v1/plugins` setup-card read stays as its source-form
projection, not a second extension page; it also carries each loaded source plugin's
manifest-derived `capabilities` descriptor (URL extraction, connect, setup input, identity keys,
name search, preview, auth kind and requirements) for source add/preview surfaces. Preview and
name search load built-in and `PLUGINS_DIR` plugin modules on demand through the plugin host with
bounded timeouts and no database handle.

## UI proof

`/extensions` is the single Extensions page and the primary navigation links to it. It has two job filters, **Sources** and
**Looks & Layouts** (links with `?job=sources` and `?job=looks`, readable without JavaScript),
and cards show package identity, compatibility, each capability's job, permissions in plain
language, trust tier, status and the user's paper usage. `?paper=<id>` adds that owned paper's
context and marks what it uses; a foreign or unknown paper is a 404. Internal names such as
contract versions, entries and assets stay in the API and author docs, not on the card.

Paper pages remain the contextual pickers: Sources on a paper picks source capabilities, Looks
and Sections on a paper pick composition choices, and both can read this same catalog's status,
permissions and `used_by`. The existing paper pickers are not rewired in this read-model slice.

## What is not built yet

There is no package install/update/remove endpoint, no persistence for a disabled capability, no
operator allowlist/admin page and no community marketplace or untrusted code execution. The
loaded plugin catalog is still operator-installed only; data-only style packages are the safer
tier. Install, schema and API changes need their own product decision record.
