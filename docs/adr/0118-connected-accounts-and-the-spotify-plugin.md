# ADR-0118: Connected accounts, and the Spotify plugin

- **Status:** proposed
- **Date:** 2026-11-10
- **Deciders:** CBSimmons5 (review: Dhruv Khatod)
- **Related:** issue 84, TASK-C0004, ADR-0009 (the API never fetches),
  ADR-0013 (identity vs settings), ADR-0014 (secrets), ADR-0044 (a reader's
  login as a secret), ADR-0045 (AniList), ADR-0046 (YouTube),
  docs/plugins.md §2 §4 §6, docs/looks-and-arrangement-design.md (new sources,
  item 4), `docs/connect-spotify.md` (setup)

> **Numbering.** First numbered 0071 on 2026-11-10. Renumbered 0118 on 2026-12-01:
> `main` had taken 0071, and another branch had taken 0111. The scout found
> 0117 was the highest number on any branch; origin/main max is 0078.
> Renumber on merge if another ADR has taken it.

> **What is verified.** Facts marked **checked live** were fetched on
> 2026-11-10. Facts marked **to confirm** come from Spotify's published
> documentation as understood on that date and **must be re-checked in the
> Spotify dashboard and docs before the code that depends on them is written**.
> Spotify changes these rules often.

## Context

The story (issue 84): *"As a user I'd like to be able to add Spotify
sources."* The ticket adds: "check out other music APIs if they offer better
features, like lastfm, among many others."

`docs/looks-and-arrangement-design.md` already lists Spotify: "new releases
from followed artists, a playlist, recently played. Needs per-user OAuth through
the fetch layer, which is a plugin-auth design of its own." This ADR is that
design.

**Spotify's API needs credentials even for public catalog data.** Checked live:
`POST https://accounts.spotify.com/api/token` with `grant_type=client_credentials`
and no client answers HTTP 400 `invalid_client`. Spotify's public oEmbed
(`open.spotify.com/oembed?url=…`) needs no key but returns only a title, a
thumbnail and an embed iframe, never a list of releases or episodes.

**The owner's requirement:** a user must not have to register their own Spotify
developer app. They click **Connect Spotify**, sign in on Spotify's own page,
and come back connected.

**Other music APIs, checked live (2026-11-10):**

| API | Key? | What it gave |
|---|---|---|
| Apple iTunes lookup | No | An artist's albums with release dates; a podcast's episodes with dates and descriptions, and the podcast's own RSS address |
| Deezer | No | An artist's albums with release dates |
| MusicBrainz | No (a `User-Agent`, and 1 request a second) | An artist's release groups |
| Last.fm | Yes (free key) | Answers HTTP 400 "missing a required parameter" without one |

**What the team has already done.** ADR-0045 (AniList) is the precedent for a
non-RSS plugin: one source per public user, items typed `article@1`. It says an
AniList login token "as a write-only secret (ADR-0014) is its own story".
ADR-0046 (YouTube, on `feat/youtube-sources`) gives a source an optional
write-only `api_key`. ADR-0044 stores a reader's Substack login as a secret.
All three are **credentials a user types into one source**. None is an OAuth
flow, and none lets one sign-in serve several sources.

## Decision

1. **One Spotify app for the whole instance.** Whoever runs the instance
   registers it once (`docs/connect-spotify.md`) and puts its client ID and
   secret in `.env`. Users never see it. With the two settings unset, **Connect
   Spotify is not offered** (the Spotify tile says so plainly) and nothing else
   changes.

2. **A connected account is a per-user record, not a source secret.** One
   sign-in can serve several sources, and a source can outlive a token refresh.
   So the tokens live in a new user-scoped table, and a source *points at* a
   connection.
   - `connections`: `id`, `user_id`, `provider` (`spotify`),
     `external_account_id`, `display_name`, `scopes`, the **encrypted** refresh
     token, the **encrypted** access token, `access_expires_at`, `status`
     (`connected` | `needs_reconnect`), `created_at`, `updated_at`. Unique on
     `(user_id, provider, external_account_id)`. A composite foreign key to
     `users` with `ON DELETE CASCADE`, like every other tenant-owned table, so
     deleting an account removes its connections.
   - `connection_states`: one row per started sign-in: a hash of the one-time
     `state`, `user_id`, `provider`, `return_to`, `expires_at` (10 minutes).
     Single use.
   - Tokens are encrypted with the same `SECRETS_KEY` machinery as source
     secrets (ADR-0014). They never appear in a URL, a log line, an API
     response, an item or a failure's detail.
   - Every repository query takes a `user_id`, and a test asserts it
     (docs/data-model.md invariants).

3. **The flow is the OAuth 2.0 Authorization Code flow, run on the server, with
   `state` and PKCE.**
   1. The user presses **Connect Spotify**. The browser asks
      `POST /v1/connections/spotify/start`. The API stores a `connection_states`
      row and returns Spotify's authorize URL (`response_type=code`, the client
      ID, the redirect address, the scopes, `state`, and a PKCE `S256`
      challenge). The page sends the browser there.
   2. The user signs in on Spotify and approves read-only access.
   3. Spotify redirects the browser to **`<public base URL>/connect/spotify/callback`**,
      a SvelteKit route. The route passes `code` and `state` to
      `POST /v1/connections/spotify/callback` **with the user's session cookie**.
   4. The API checks the `state` (found, unexpired, unused, **bound to the signed-in
      user**), exchanges the code for tokens using the client secret, reads the
      Spotify account's id and display name (`GET /v1/me`), and stores the
      connection. The route then returns the user to `/sources` with
      "Connected as <name>".
   - An error from Spotify (`error=access_denied`, a bad or reused `state`) shows a
     plain message on `/sources` and stores nothing.
   - **The callback only works on the host the user signed in on** (the session
     cookie is per host). See "Local development" below.

4. **Scopes are read-only and as few as the sources need.** Start with
   `user-follow-read` (artists the user follows) and `user-library-read` (shows
   the user has saved). `user-read-recently-played` is left for a later
   source. Never a write scope.

5. **The worker gives the plugin a token for one fetch.**
   - A source's config carries `connection_id` and which part it reads. The
     manifest declares `[auth] provider = "spotify"`.
   - In `run_ingest`, after the secrets step, the host loads the connection
     **through the source owner's `user_id`**, refreshes the access token if it
     expires within 60 seconds, and passes `access_token` in the in-memory
     config for that call only. It is not written back to the source config.
   - The refresh runs under a row lock (`SELECT … FOR UPDATE` on the
     connection), so two fetches at once refresh once. Spotify may rotate the
     refresh token; the new one is stored in the same transaction.
   - The API still never fetches (ADR-0009). The sign-in and the code exchange
     are not source fetches: they are calls to Spotify's account service made
     by the API, and they carry the client secret, so they cannot run in a
     browser. They go through the shared fetch layer (docs/plugins.md §5) and
     its guard.

6. **One `spotify` plugin, with parts the owner chooses as settings.**
   - **New releases from followed artists.** The artists the user follows
     (`GET /v1/me/following?type=artist`, cursor-paged), then each one's
     albums and singles from the last 14 days
     (`GET /v1/artists/{id}/albums`). A cap on artists (100) and on parallel
     requests (4) keeps a fetch inside the timeout and Spotify's rate limit.
   - **New episodes of saved podcasts.** `GET /v1/me/shows`, then each show's
     newest episodes (`GET /v1/shows/{id}/episodes`).
   - **Item types:** `article@1` for now, for the reason ADR-0045 gives: the
     default preset's `feed.types: ["article"]` filter would drop a `release`.
     A release is "New from <artist>: <title>", published on its release
     date, with the cover as the image and a link to its `open.spotify.com`
     page. An episode is "<show>: <episode>", with Spotify's description as
     the body. Which of them the paper prints is the layout's decision, as the
     team agreed for YouTube (ADR-0046): the plugin keeps what Spotify gives.
   - Every item links back to Spotify (Spotify's platform rules, **to
     confirm**).

7. **Failures use the typed codes that exist** (docs/plugins.md §6), plus one
   rule that matters here:

   | What happens | Typed code | What the user sees |
   |---|---|---|
   | The refresh token is rejected (`invalid_grant`), or the user revoked access at spotify.com | `auth_required`, and the connection becomes `needs_reconnect` | "Reconnect Spotify" on the source and on the tile |
   | `401` that a refresh fixes | refreshed, retried once, no failure recorded | nothing |
   | `429` | `rate_limited`, honouring `Retry-After` | "Asked us to slow down." |
   | `403` because the account is not on the app's allowlist (development mode, **to confirm**) | `auth_required` with its own plain message | "This Spotify account has not been added to this app yet. Ask whoever runs this instance." |
   | `5xx`, timeouts | `unreachable`, `timeout` | as for any source |

   A refused request is not `unreachable` (ADR-0061, on `feat/section-matching-tags`).

8. **The page.** The Spotify tile, today "Coming soon", becomes real:
   - not connected: a **Connect Spotify** button;
   - connected: "Connected as <name>", **Disconnect**, and the sources that
     account can make, each added with one click;
   - needs reconnect: **Reconnect Spotify**.

   The tile appears through the generic plugin path (`setupPlugins`,
   `PLUGIN_GROUPS`); only the Connect, Disconnect and Reconnect states are
   new. After this lands, **`spotify.com` leaves the list of sites refused as
   "no plugin"** in `backend/app/core/sources/__init__.py` and
   `frontend/src/lib/paper/sources.ts` (the two lists must change together).

9. **Disconnect deletes the tokens** and leaves the sources, which then read
   "Reconnect Spotify". Spotify has no endpoint to revoke a refresh token on
   our side; the user can also remove the app at spotify.com/account/apps
   (**to confirm**). Removing a source does not disconnect the account.

10. **Local development uses `127.0.0.1`, not `localhost`.** Spotify only
    accepts an `https://` redirect address, or a loopback IP literal such as
    `http://127.0.0.1:5173/…` (**to confirm**; the name `localhost` is not
    accepted). Because the sign-in cookie belongs to one host, a developer
    must also open the app as `http://127.0.0.1:5173` and sign in there, or the
    callback arrives signed out. `docs/connect-spotify.md` says how.

11. **Settings:** `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` (a secret), and
    `PUBLIC_BASE_URL` (an origin, with no path), from which the redirect address
    is built as `<PUBLIC_BASE_URL>/connect/spotify/callback`. All three must be
    set for Connect to be offered. Built in the first PR; documented in
    `docs/auth-and-api.md` (instance config) and `docs/connect-spotify.md`.

## Consequences

### Positive
- A user connects once and gets every source Spotify can make for them, with no
  developer account of their own.
- The connection record is reusable: any later plugin that needs a sign-in (an
  AniList login, YouTube history) can use it instead of a per-source secret.
- The pattern keeps the worker as the only thing that fetches content (ADR-0009).

### Negative
- **Spotify limits who can connect (to confirm).** A new app starts in
  *development mode*: only accounts the operator adds by hand in the Spotify
  dashboard can sign in, up to a small cap. Opening Connect to every user
  requires applying to Spotify for extended access. This is outside our
  control and may take time or be refused. It is fine for the team and testers.
- A new table, a migration, an OAuth surface (a CSRF and token-handling risk),
  and a new seam. This is why the change needs an ADR and review.
- The instance operator must register a Spotify app and keep its secret safe.
- Some endpoints that third-party recommendation features used are closed to
  new Spotify apps (**to confirm**); the endpoints chosen here (followed
  artists, an artist's albums, saved shows, a show's episodes) are not among
  them as far as is known.

### Neutral
- A second sign-in cookie problem exists only in development (see 10).
- Spotify's developer terms (attribution, what may be done with content) bind
  the instance operator. They are listed in `docs/connect-spotify.md`.

## Alternatives considered

- **Each user registers their own Spotify developer app (a per-source
  `client_id` and `client_secret`, like YouTube's `api_key`).** Rejected by the
  owner: too much for a reader to do, and it does not give a "followed
  artists" list without OAuth anyway.
- **Client Credentials only (no user sign-in), a source per artist or show
  from a pasted link.** Works without OAuth but still needs the instance's
  client ID and secret, gives no "artists I follow", and needs the user to find
  each link. Kept as a **fallback** if Spotify's limits block Connect: it
  reuses items 1, 6 and 7 of this decision.
- **Keyless Apple or Deezer data, matching a pasted Spotify link by name
  (using oEmbed's title).** No credentials, but the match is fuzzy and can pick
  the wrong artist, and it has no tie to the user's account. Kept as the
  second fallback.
- **Last.fm "your week in music".** A different feature (listening history, not
  new releases), and it needs an instance key too. Worth its own ticket.
- **Reading Spotify's web or embed pages.** Fragile, and against Spotify's
  terms. Rejected.
- **The user pastes an access token.** Tokens expire in about an hour. Rejected.

## Open questions (settle before or in the first PR)

1. Spotify's **current** redirect-address rules, development-mode account cap,
   and any developer-terms limits (all marked "to confirm" above).
2. ~~Whether `PUBLIC_BASE_URL` already exists under another name.~~ Settled: it
   did not exist; the first PR adds it.
3. ~~Where the connection routes live, and whether this is a **spec**-tier doc
   trigger.~~ Settled: `backend/app/api/v1/connections.py`. Per
   `harness/harness.toml` the migration, repository and API paths are **gated**
   (an ADR and review, which this is), not **spec**; no seam entry is added.
4. How many artists a real account follows, to size the cap in item 6.
5. How this fits with the YouTube plugin's per-source key (ADR-0046), if the
   team later wants one sign-in model for every plugin.

## Rollout

Three pull requests, each its own task:

1. **Connected accounts** (TASK-C0005, built): the two tables and migration, the routes, the
   encrypted storage, token refresh with its lock, the settings, and tests
   against a faked Spotify (`httpx.MockTransport`, as the rest of the suite
   fakes the network). No Spotify code yet.
2. **The `spotify` plugin** (TASK-C0006, built): the manifest and schema, the
   host change that passes the token, and contract tests with the faked
   Spotify. A source can only point at its owner's connection (adding someone
   else's is a 404, and a row written that way still fails `auth_required`).
3. **The page** (TASK-C0007, built): the Connect, Connected, Reconnect and
   Disconnect states in the Spotify tile, the `/connect/spotify/callback`
   route, and `spotify.com` leaving the refused list (a pasted Spotify link now
   says to connect an account), with Playwright against the fake API and a
   faked provider.

Decisions made while building the last two, which the text above did not fix:

- **One source per connected account**, not one per artist or show. Its parts
  (new releases, new episodes) and their windows are settings, as for AniList.
  `connection_id` is the source's identity (`IDENTITY_KEYS`).
- **The page adds the source without the "check it with one fetch" step** that
  other plugins use. That step reports any `auth_required` as "not a feed",
  which would be the wrong sentence for an account Spotify has not allowed
  (development mode). The source is kept and its row says how its first fetch
  went; "Reconnect Spotify" appears on the tile when the account needs it.
- **The browser is only ever sent to `accounts.spotify.com`.** The Connect
  action refuses any other address the API might return.
- **The callback route is a plain GET** that hands `state` and `code` to the
  API and redirects with a short notice. No code, state or token is put in the
  address it redirects to. It sends this site's own origin to the API, because a
  top-level return from Spotify carries no `Origin` header and the API's CSRF
  check requires one on a POST (`ALLOWED_ORIGINS` must include the site).

Nothing here can be tried against real Spotify until the operator's app exists
(`docs/connect-spotify.md`). Until then everything is built and tested against
the fake.

## References

- Issue 84; `docs/looks-and-arrangement-design.md` (new sources, item 4).
- Spotify Web API and the authorization guide (developer.spotify.com/documentation/web-api)
  and the platform and developer terms: **re-read before building**.
- ADR-0009, ADR-0013, ADR-0014, ADR-0044, ADR-0045, ADR-0046.
