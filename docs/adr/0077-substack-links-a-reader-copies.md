# ADR-0077: Every Substack link a reader copies follows the right publication

- **Status:** proposed
- **Date:** 2026-11-11
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0007, ADR-0009 (the API never fetches), ADR-0043 (the
  `substack` plugin), docs/plugins.md §2 §4

## Context

The Substack add flow understood a bare handle, a `*.substack.com` address and
a feed address. Readers copy other links, and every one of them failed
(checked 2026-11-11 against the code on `main`):

| Pasted | What happened |
|---|---|
| `https://substack.com/@name` (a writer's profile, from the website or app) | sent to the plain-feed route, so the profile page was read as a feed and failed as "not a feed" |
| `https://open.substack.com/pub/name/p/post` (the app's share link) | became `open.substack.com/feed`, a 404 |
| `https://substack.com/home/post/p-123` (a post in the app) | read as a feed: "not a feed" |
| `https://customdomain.com/p/post` (a post on a publication's own domain) | read as a feed: "not a feed" |

A profile handle is **not always** the publication's address. Substack's own
public profile (`GET https://substack.com/api/v1/user/<name>/public_profile`)
says which publication a profile writes, under `primaryPublication`
(`subdomain`, `custom_domain`). This was checked live for seven handles. Most
match their publication, but a profile and a publication are different
things, and the profile's own answer is the authority. A guessed
`<name>.substack.com` could follow a different, real newsletter.

## Decision

1. **A share link names its publication.** `open.substack.com/pub/<name>/…`
   becomes `https://<name>.substack.com/feed`.
2. **A profile is followed as itself.**
   - `substack.com/@<name>` is stored as `https://substack.com/@<name>`.
     The API never fetches (ADR-0009), so it cannot resolve the profile when
     the source is added.
   - On each fetch the `substack` plugin asks the public profile for
     `primaryPublication`. It then reads that publication's feed:
     `https://<custom_domain>/feed`, or `https://<subdomain>.substack.com/feed`.
     The archive and the login are then asked of that host, as before.
   - **Failures:** an unknown profile (404) is `not_found`, and so is a
     profile with no publication. A server error goes through `http_failure`.
3. **A Substack page that names no publication is refused, with what to
   paste.** That covers `substack.com/home/post/p-…`, the bare site, and
   `open.substack.com` without `/pub/<name>`. The message names both
   accepted forms: `name.substack.com`, or `substack.com/@name`.
4. **A `/p/<slug>` link on any domain is a Substack.** That is Substack's
   post URL shape, so the sources page sends it to the Substack route, which
   follows `<domain>/feed`. Nothing is lost if the site turns out not to be a
   Substack: the plugin passes a feed Substack did not make through
   unfiltered (ADR-0043). A custom domain's **home page** is still tried as a
   plain feed, because it could be any site.

## Consequences

### Positive
- The links readers actually copy from Substack's app and website work.
- A profile always follows the newsletter the writer calls theirs, even when
  the handle differs.

### Negative
- A profile source costs one more small request per fetch (the profile
  lookup), because the SDK cannot remember the answer between runs.
- **Duplicates are possible:** following `substack.com/@name` and
  `name.substack.com` makes two sources with the same posts. The composer's
  canonical-URL duplicate check prints each post once.
- If a writer changes their primary publication, a profile source follows
  the change. That is probably right, but it is a change the reader did not
  make.

### Neutral
- The `url` field of a Substack source is now "Feed or profile". There is no
  migration: existing sources hold feed addresses, which behave as before.

## Alternatives considered

- **Assume `@name` is `name.substack.com`:** no lookup, but wrong whenever a
  writer's handle differs from their publication. The owner chose the lookup.
- **Resolve the profile when the source is added:** the API never fetches
  (ADR-0009). The worker's check fetch cannot rewrite the stored config either.

## References

- `backend/app/core/sources/substack.py` (`normalize_substack`, `_profile`)
- `plugins/substack/substack/__init__.py` (`profile_feed`)
- `frontend/src/lib/paper/sources.ts` (`detectSource`)
- `backend/tests/test_sources_rules.py`, `backend/tests/test_plugin_substack.py`,
  `frontend/src/lib/paper/sources.test.ts`
