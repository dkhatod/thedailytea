# ADR-0044: A reader's own Substack login brings paid posts in full

- **Status:** accepted; "on without a login: free previews" is superseded by
  ADR-0070 (a preview is stored and never printed)
- **Date:** 2026-11-05
- **Deciders:** Andy Chang (review: Dhruv Khatod)
- **Related:** TASK-AC0004, ADR-0043 (the `substack` plugin), ADR-0014
  (write-only secrets), ADR-0013, docs/plugins.md §4 §5

## Context

The user story: *"As a user, I'd like to be able to use an API key to
extrapolate more information from a source,"* using the backend's secrets
manager, an API key or a session cookie from the user's login. The first
source chosen is Substack: a reader who pays for a publication should get
its paid posts in full, not the preview (Dhruv: "people to login with their
acct to get premium substack articles delivered").

Substack has no API keys. A signed-in reader is identified by a session
cookie, `substack.sid`. `GET https://<host>/api/v1/posts/<slug>` answers an
anonymous request for an `only_paid` post with a short preview in
`body_html` (it just stops; there is no marker), and a paying subscriber's
session with the whole post in the same field.

The secrets machinery already exists (ADR-0014): a schema field marked
`"secret": true` is stored encrypted, never returned, and decrypted at ingest
into the config of the plugin that declared it. No plugin used one yet.

## Decision

1. **One optional secret on the `substack` plugin:** `session_cookie`
   ("Substack login (session cookie)"). The reader pastes the `substack.sid`
   value from their own signed-in browser; `substack.sid=<value>` is
   accepted too. We never ask for or handle a Substack password.
2. **It composes with `include_paid`; no new toggle.** Off: paid posts are
   skipped (ADR-0043). On without a login: free previews. On with a login:
   after the feed and the archive, each paid post (`audience` not free) is
   read again from `/api/v1/posts/<slug>` and its body rebuilt from
   `body_html`. Free posts keep their feed body. With `full_text` off,
   nothing is read: a summary was asked for.
3. **The body is rebuilt by the SDK:** `feedparse.with_body_html` runs the
   same conversion as a feed body (`article_blocks`: block set, ad pruning,
   image rules) and recomputes the card's picture and summary. SDK 1.3.0
   (additive); the plugin requires `>=1.3`.
4. **Where the login may go:** only in a `Cookie` header, only on post
   requests, only to the host the feed was finally served from. Never in a
   URL, an item, a log line or a failure detail. `httpx` drops a hand-set
   `Cookie` header on every redirect, so it cannot follow one to another host.
5. **The login is checked before any post is read.** A post read with a
   wrong or expired login is *not* refused: Substack answers 200 with the
   anonymous preview (checked live with a fake cookie, 2026-11-05), so the
   reader would never learn the login stopped working. The account endpoint
   `GET https://<host>/api/v1/user/profile/self` does answer 401 "Please sign
   in" (checked with no cookie and a fake one). Only its status is read; the
   profile is not parsed or kept. 401/403 there, or on a post read, fails the
   run as `auth_required` ("substack login rejected"): the source's health
   shows it needs a new login, and the rest of the paper still builds. A 5xx
   from the check says nothing about the login, so the post reads go ahead.
   Any other problem with one post (5xx, timeout, unreadable JSON, empty
   body) keeps that post's preview.
6. **Budget.** At most 4 post requests at once; the plugin's `timeout_s` is
   60 (a signed-in fetch is feed + archive + up to ~20 posts).

## Consequences

### Positive
- A paying reader gets what they pay for, in the same paper, with no new
  settings beyond one field.
- The first real user of ADR-0014's secrets; `with_body_html` lets any plugin
  that can fetch a fuller copy of a post reuse the feed conversion.

### Negative
- **Unverified without a subscription:** that the account check answers 200
  and the full `body_html` is served to a real subscriber's cookie,
  including on custom domains, has to be confirmed with a real account. A
  login the custom host does not accept fails visibly (`auth_required`); a
  login accepted but not entitled to a post leaves that post a preview.
- The cookie is a credential for the reader's whole Substack account. It is
  encrypted at rest and write-only, but a reader following several Substacks
  pastes it into each source (account-level secrets are a separate story),
  and it expires: the source then fails as `auth_required` until replaced.
- Up to ~20 extra requests per signed-in fetch, plus the login check.
- Two more undocumented Substack endpoints (`/api/v1/posts/<slug>`,
  `/api/v1/user/profile/self`). If they change, signed-in sources fail
  visibly or fall back to previews; they never leak paid posts to anyone.

### Neutral
- No schema or migration change; no API change (the settings API already
  carries secrets).
- There is still no shared response cache. When one lands it must bypass
  sources with secrets (docs/plugins.md §5): a subscriber's posts must never
  be served to another reader.

## Alternatives considered

- **Email + password login on the user's behalf:** we would handle a
  password and drive a login flow; rejected.
- **A separate "Use my login" toggle:** a second switch for one behaviour;
  "include paid posts" plus a stored login already says it.
- **Upgrade from the post page HTML instead of the API:** heavier, and the
  page's markup is not a contract either; the API is what Substack's own
  app reads.
- **Generic API-key support on RSS first:** no concrete source asked for it;
  ADR-0014 already gives any plugin a secret field when one does.

## References

- `plugins/substack/substack/__init__.py`, `plugins/substack/config.schema.json`
- `backend/app/plugins/feedparse.py` (`with_body_html`)
- `backend/tests/test_plugin_substack.py`, `test_rss_body.py`,
  `test_source_settings_db.py` (end to end)
