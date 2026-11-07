# ADR-0043: A `substack` plugin that skips paid posts

- **Status:** accepted
- **Date:** 2026-10-28
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0003, ADR-0009 (partly superseded), ADR-0010, ADR-0013,
  ADR-0014, docs/plugins.md §1 §2

## Context

The user story: *"As a user, I'd like no premium Substack posts in my feed."*

A Substack was an `rss` source tagged `substack` (ADR-0009). Its feed lists
paid-only posts as short previews, and nothing in the feed tells them apart:
every item carries the same subscribe widget (checked against live feeds,
2026-10-28). Reviewers asked for Substack to be its own source rather than a
special case of RSS, and pointed at Substack's own API, which knows each
post's `audience`.

`GET https://<host>/api/v1/archive?sort=new&offset=0&limit=50` returns the
newest posts with `slug` and `audience` (`everyone`, `only_free`,
`only_paid`, `founding`) in one request. A feed lists about 20 posts. It
works on custom domains, and through the `*.substack.com` → custom-domain
redirect.

## Decision

**Migration note:** Revision 0015 collided with the edition-notes revision. Its
Substack conversion is deferred outside the active Alembic graph pending a
separate reviewed migration; see draft ADR-0055. Existing RSS sources are not
converted by the revision-history repair.

1. **A first-party `substack` plugin** (`plugins/substack`). "Add a
   Substack" and the onboarding starters create sources of it; `rss` is for
   any other feed.
2. **Shared parsing joins the SDK.** Plugins may import only the SDK and
   never each other, so the RSS parser moves, unchanged, from the `rss`
   plugin into `app.plugins.feedparse`. `SDK_VERSION` becomes 1.2.0
   (additive). The `rss` plugin keeps `fetch` and re-exports the parser.
3. **Paid posts are skipped by default.** The plugin's schema adds
   `include_paid` (boolean, default `false`, "Include paid posts"); the
   schema-driven settings card shows it (ADR-0014). Unless it is set, after
   parsing the feed the plugin asks the archive endpoint on the host the feed
   was finally served from and keeps a post only when its `/p/<slug>` has a
   free audience (`everyone`, `only_free`).
4. **Fail closed.** A post the archive does not list is dropped. An archive
   that answers ≥ 400, or with something other than a JSON list, fails the
   run with the matching typed failure (`rate_limited`, `unreachable`,
   `auth_required`, `parse_error`): the source fails small and retries next
   run. Paid posts are never let through by guessing.
5. **Only Substack-generated feeds are filtered.** A feed without
   `<generator>Substack</generator>` passes through unfiltered: there is no
   Substack paywall to read. This covers a publication that moved off
   Substack but is still followed as one (the Platformer starter is on Ghost).
6. **Existing sources move with a data migration** (0015): every `rss`
   source tagged `substack` becomes `substack`. `config` and `config_hash`
   are kept — both plugins key a feed by `url` (ADR-0013) — so a source keeps
   its identity, settings and history. `include_paid` is absent, so paid
   posts stop from the next fetch.

## Consequences

### Positive
- Paid previews no longer fill a paper by default, and a reader who wants
  them can turn them on per source.
- Substack-specific behaviour has a home; logging in for premium content
  (a later story) can add a write-only secret to this plugin's schema
  (ADR-0014) without touching RSS.

### Negative
- **Paid posts already stored stay** until they leave the edition window.
  The pool has no exclusion mechanism and `item_versions` is append-only;
  re-marking them would need a content-hash version bump and a composer
  filter, judged not worth it for a gap that closes by itself in days.
- One extra request per Substack fetch, to an undocumented Substack endpoint.
  If Substack changes it, Substack sources fail visibly (typed failure) rather
  than leaking paid posts.
- A post that the archive lists beyond its newest 50 is dropped; feeds list
  about 20, so this does not happen in practice.

### Neutral
- `feedparse` is a verbatim move: the RSS tests pass unchanged against it.
- The `substack` plugin requires SDK ≥ 1.2.

## Alternatives considered

- **An `exclude_paid` option on the RSS plugin:** smaller, but puts
  Substack-specific requests in the generic RSS plugin, which reviewers
  rejected.
- **`GET /api/v1/posts/<slug>` per post:** one request per item instead of
  one per fetch.
- **Heuristics on the feed (body length, "subscribe" markup):** every post
  carries the same markup, and length is not a contract.
- **Keep paid posts with a marker and filter at compose time:** handles
  already-stored posts, but needs a content-hash change for every item and a
  composer change; deferred.

## References

- `plugins/substack/substack/__init__.py`, `plugins/substack/config.schema.json`
- `backend/app/plugins/feedparse.py`
- `backend/migrations/deferred/20261030_0900_0015_substack_plugin.py`
- `backend/tests/test_plugin_substack.py`, `test_migration_substack.py`,
  `test_source_settings_db.py` (end to end)
