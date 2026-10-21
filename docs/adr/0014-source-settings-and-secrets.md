# ADR-0014: Source settings from the plugin config schema, and write-only secrets

- **Status:** accepted
- **Date:** 2026-10-21
- **Deciders:** Andy Chang
- **Related:** TASK-AC0002, docs/adr/0013-rss-extraction-settings-and-config-identity.md,
  docs/plugins.md §1 §4 §7, docs/data-model.md §4

## Context

The user story: *"As a user, I would like to be able to modify a source's
settings."* Acceptance:

- A settings form is generated from the plugin's config schema, plus a JSON
  editor with live validation.
- Secret fields are write-only; the app never shows a stored secret.

ADR-0013 added two RSS settings with a hand-written endpoint
(`PATCH /v1/sources/{id}/extraction`) and two hand-written checkboxes. That
does not scale past one plugin. Three things were also missing:

1. **The API could not see plugin schemas.** docs/plugins.md §7 says the
   worker writes each manifest to the `plugins` table "so the API can build
   the settings UI", but nothing wrote that table, and
   `PluginManifest.config_schema` held the `[config]` TOML table (a file
   name), not the parsed schema.
2. **Nothing validated a config** against `config.schema.json`.
3. **Secrets had a column (`sources.secrets_encrypted`) and a key
   (`SECRETS_KEY`) but no code.**

## Decision

**The plugin's `config.schema.json` is the contract** for a source's
settings: it drives the form, the JSON editor's live validation, and the
API's validation of every save.

1. **Schema loading.** `load_manifest` parses the schema file named by
   `[config].schema`. A schema that is not valid JSON, not an object schema,
   not valid JSON Schema (Draft 2020-12), or that marks a non-string field
   secret, skips the plugin at load with `bad_config_schema` (never fatal,
   §7). `PluginManifest.config_schema` is the parsed dict.
2. **The catalog.** At start-up the worker upserts each loaded plugin's
   manifest, schema included, into `plugins`. The API reads the schema from
   there; it never imports plugin code. A plugin with no catalog row answers
   `503 settings_unavailable` ("start the worker").
3. **Two annotations on top-level properties:**
   - `"secret": true` (named in docs/plugins.md §1): a string, write-only.
   - `"readOnly": true` (standard JSON Schema): identity. Shown, never
     changed. RSS `url` is read-only, so `config_hash` (ADR-0013's identity
     subset) can never change through an edit. A plugin's identity fields
     must be read-only.
4. **API.**
   - `GET /v1/sources/{id}/settings` →
     `{id, name, plugin_id, config_schema, config, secrets: {name: {set}}}`.
   - `PUT /v1/sources/{id}/settings` with `{config, secrets}`. `config` is
     the whole non-secret document (replace, not merge). A read-only field
     left out keeps its stored value; a changed one is `read_only`. In
     `secrets`, a string sets a value, `null` clears it, a name left out
     keeps it.
   - The check runs on config and secrets together, so a required secret is
     satisfied by one already stored.
   - Errors are `422 invalid_settings` with `errors: [{field, code}]`. `code`
     is a JSON Schema keyword or `read_only`, `secret_in_config`,
     `not_a_secret`. **Errors never carry the offending value**, because it
     can be a secret (§13). The `jsonschema` library's messages echo the
     value, so they are not used.
   - Another user's source is 404, as everywhere.
5. **Secrets at rest.** One JSON object per source, encrypted with Fernet
   (`cryptography`) into `sources.secrets_encrypted`. The key is SHA-256 of
   `SECRETS_KEY`. Secrets never travel in the `Source` dataclass; a separate
   repository read fetches them. Ingest decrypts and merges them into the
   config handed to the plugin that declared them; nothing else receives
   them. A source with secrets and no usable key fails as `auth_required`
   without calling the plugin.
6. **Frontend.** `/sources/{id}/settings` renders one form control per
   top-level property, and a JSON view of the same config; editing either
   updates the other. `ajv` validates the JSON live against the schema minus
   secret fields, with the API's `{field, code}` shape, and disables Save
   while invalid. Secrets appear only as password inputs ("Stored. Leave
   blank to keep it."). Without JavaScript the page still works: the form
   posts and the API validates.
7. **ADR-0013's endpoint is replaced.** `PATCH /v1/sources/{id}/extraction`,
   `extraction_patch` and the `/home` checkboxes are removed; RSS's
   `full_text` and `include_images` are now two fields of its schema. Their
   semantics (ADR-0013 §§2–4) are unchanged.

## Consequences

### Positive

- A new plugin gets a settings page by shipping a schema. No API or
  frontend change.
- Saved configs are valid against the plugin's schema. ADR-0013's note that
  the schema was "UI-hint only" no longer holds.
- A stored secret cannot reach a response, a log line, or a validation error.

### Negative

- Changing `SECRETS_KEY` makes stored secrets unreadable (`secrets_unreadable`
  on the settings page, `auth_required` at ingest). There is no key rotation
  yet.
- The API depends on the worker having started once since a plugin was added
  or its schema changed.
- Three new dependencies: `jsonschema`, `cryptography` (backend), `ajv` +
  `ajv-formats` (frontend).
- Two validators (jsonschema, ajv) must agree. The API is the authority; the
  client is a convenience, and the codes map one to one.

### Neutral

- No migration: `plugins` and `sources.secrets_encrypted` already existed.
- No real plugin declares a secret yet. The path is proven by the test-only
  `secretdemo` plugin (`backend/tests/fixtures/plugins`).
- Schema `default`s are not written into `config`; a missing key means "the
  plugin's default", as before.
- The shared response cache (docs/plugins.md §5) does not exist yet. When
  it lands it must bypass sources with secrets, as §5 already says;
  `SourceRepository.get_secrets` is the check.

## Alternatives considered

- **API imports plugin manifests from disk:** rejected. docs/plugins.md §7
  already names the `plugins` table as the API's source, and the API would
  need `PLUGINS_DIR` access it otherwise never has.
- **PATCH (merge) instead of PUT (replace):** a JSON editor edits the whole
  document, and deleting a key ("use the default") cannot be said in a
  merge patch without null-means-delete rules.
- **Secrets inside `config`, masked in responses:** one forgotten mask leaks
  a secret. Keeping them in a separate column, read by a separate method,
  makes the safe path the only path.
- **Hand-rolled validators on both sides:** less code to depend on, but two
  partial implementations to keep in sync, and weaker coverage of JSON Schema.

## References

- docs/plugins.md §1 (manifest, `secret`), §4 (secrets write-only), §7 (catalog)
- docs/adr/0013-rss-extraction-settings-and-config-identity.md
- `backend/app/core/sources/settings.py`, `backend/app/core/source_secrets.py`
- `frontend/src/lib/settings/schemaForm.ts`, `frontend/src/lib/settings/validate.ts`
