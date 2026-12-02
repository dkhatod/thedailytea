# Connect Spotify: setting up an instance

| | |
|---|---|
| **Status** | **Partly built.** Done: the connected-accounts foundation (the tables, the sign-in and callback API, encrypted tokens, refresh) and the three settings below. **Not built yet:** the `spotify` plugin and the Connect Spotify button on the page, so there is nothing to click yet. The design is ADR-0118 (proposed). |
| **Audience** | Whoever runs an instance (the operator), and developers working on the feature. |
| **Source of truth for** | Registering the Spotify app, the settings it needs, running it locally, and fixing the usual sign-in problems. |

Not the source of truth for how it works. That is
[ADR-0118](adr/0118-connected-accounts-and-the-spotify-plugin.md).

Things marked **(to confirm)** come from Spotify's documentation as understood on
2026-11-10. Spotify changes these rules. Check them in the dashboard and in
Spotify's docs when you set this up, and fix this file if they differ.

## Who does what

- **The operator** registers one Spotify app for the whole instance and puts
  its client ID and secret in `.env`. This is done once.
- **Users** do none of that. They press **Connect Spotify**, sign in on
  Spotify's own page, and come back connected.

With the settings unset, Connect Spotify is simply not offered, and the rest of
the app is unaffected. You can skip this whole file if you do not want Spotify.

## 1. Register the Spotify app (once)

You need a Spotify account (a free one is enough to create an app; a Premium
requirement for the app owner has been reported **(to confirm)**).

1. Go to <https://developer.spotify.com/dashboard> and sign in.
2. **Create app.** Give it a name (for example "The Daily Tea (dev)") and a
   short description. Choose the **Web API**.
3. **Redirect URIs.** Add every address Spotify may send users back to. They
   must match **exactly**, character for character, including the port and the
   path:

   | Where | Redirect URI |
   |---|---|
   | Local development | `http://127.0.0.1:5173/connect/spotify/callback` |
   | A real deployment | `https://<your domain>/connect/spotify/callback` |

   **Do not use `localhost`.** See "Local development" below for why.
   **(to confirm)** Spotify accepts `https://` addresses, and `http://` only for
   a loopback IP literal like `127.0.0.1` or `[::1]`.
4. Save, then open the app's **Settings** and copy the **Client ID**. Reveal
   and copy the **Client secret**. **The secret is a password**: do not paste it
   into chat, a ticket, a commit or a screenshot.

## 2. Say who may sign in (development mode)

A new Spotify app starts in **development mode** **(to confirm)**. In that mode
only Spotify accounts you list can sign in, and the list has a small cap.

1. In the dashboard open the app's **User Management**.
2. Add each person's **name and the email address of their Spotify account**
   (one entry per person who will press Connect).

Anyone not listed will be sent to Spotify, sign in, and then be refused. The
app shows "This Spotify account has not been added to this app yet. Ask whoever
runs this instance." Opening Connect to everyone needs Spotify's **extended
quota** approval, which you apply for in the dashboard. Approval is Spotify's
decision and can take time or be refused.

## 3. Put the settings in `.env`

`.env` is gitignored. **Never commit real credentials.**

```bash
# Optional. With all three set, Connect Spotify is offered; unset, it is not.
SPOTIFY_CLIENT_ID=<the client ID from the dashboard>
SPOTIFY_CLIENT_SECRET=<the client secret from the dashboard>
# The address users reach the app on. The redirect URI is this plus
# /connect/spotify/callback. Locally this MUST be the 127.0.0.1 form.
PUBLIC_BASE_URL=http://127.0.0.1:5173
```

Restart the API after changing `.env`. The `SECRETS_KEY` that already protects
source secrets also encrypts the stored Spotify tokens, so **do not lose or
change it**: connections encrypted with the old key become unreadable and every
user would have to reconnect.

## 4. Local development: use `127.0.0.1`, not `localhost`

This is the step people trip on.

**Why.** Two rules meet:

1. Spotify only sends users back to an `https://` address or a loopback IP
   literal. The name `localhost` is not accepted **(to confirm)**.
2. Your sign-in is a cookie, and a cookie belongs to **one host name**.
   `localhost` and `127.0.0.1` are the same machine but different hosts, so the
   browser does not send a cookie set on one to the other.

If you browse the app at `http://localhost:5173` and Spotify sends you back to
`http://127.0.0.1:5173/connect/spotify/callback`, the callback arrives with no
sign-in cookie. The app cannot tell who you are, and you land on the sign-in
page instead of "Connected as …".

**What to do.** Open the app as **`http://127.0.0.1:5173`** and sign in there,
for the whole session:

```bash
make dev-api      # the API, as usual
make dev-worker   # the worker, as usual
make dev-web      # the web app, as usual
# then browse to:  http://127.0.0.1:5173
```

Sign in **on that address** (a session started on `localhost` does not carry
over). Everything else behaves the same.

Notes:

- If the web app only answers on `localhost`, start it listening on the
  loopback IP: `cd frontend && npm run dev -- --host 127.0.0.1`.
- Playwright's base URL is `http://localhost:4173` and is unaffected. The tests
  fake Spotify and never leave the machine.
- In production none of this applies: a normal `https://` domain works.

The connected-accounts migration ends at revision `000000000022`. Use a fresh
database or one at head `0022`; a database at a later revision must be reset or
migrated deliberately before you test the sign-in flow.

## 5. Try it

1. Sign in at `http://127.0.0.1:5173` with an account whose Spotify email you
   added in step 2.
2. Open **My Sources → Add a source → Spotify → Connect Spotify**.
3. Sign in on Spotify and approve. You return to My Sources as
   "Connected as <your Spotify name>".
4. Add a source from that account (new releases from artists you follow, new
   episodes of podcasts you follow). **Fetch now** runs it once.
5. **Disconnect** deletes the stored tokens. Your sources stay and read
   "Reconnect Spotify".

You can also remove the app's access at <https://www.spotify.com/account/apps>
**(to confirm)**. The next fetch then shows "Reconnect Spotify".

## Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| Spotify says **INVALID_CLIENT: Invalid redirect URI** | The address Spotify was sent from does not match a Redirect URI on the app, exactly | Add `http://127.0.0.1:5173/connect/spotify/callback` (no trailing slash, same port) in step 1.3, and check `PUBLIC_BASE_URL` |
| You come back to the **sign-in page**, not "Connected" | You browsed at `localhost`, or signed in on another host | Browse and sign in at `http://127.0.0.1:5173` (step 4) |
| "This Spotify account has not been added to this app yet" | The account is not in the app's User Management (development mode) | Add its email in step 2 |
| **Connect Spotify** is missing, the tile says it is not set up | `SPOTIFY_CLIENT_ID` or `SPOTIFY_CLIENT_SECRET` is unset | Set both and restart the API |
| "Reconnect Spotify" on a source | The user disconnected, revoked access at spotify.com, or the refresh token was rejected | Press Reconnect |
| Every source shows "Reconnect" after a deploy | `SECRETS_KEY` changed, so stored tokens cannot be decrypted | Restore the old key, or have users reconnect |
| "Asked us to slow down" | Spotify's rate limit (HTTP 429) | It retries after the time Spotify asks for; nothing to do |
| Spotify shows an error page, or the app says it was refused | The user pressed Cancel, or the `state` expired (10 minutes) | Press Connect Spotify again |

## Security notes

- The client secret and every token are **secrets**. They are stored encrypted,
  and never put in a URL, a log line, an API response or an item.
- Tokens are read-only scopes only (followed artists, saved shows). No write
  access is ever requested.
- Connections belong to one user. Another user's connection is a 404, not a 403
  (the same rule as every other user-owned record).
- Rotating the client secret in the dashboard breaks token refresh for every
  user until it is updated in `.env`; existing connections then work again
  without a reconnect.

## Spotify's terms (for the operator)

Registering an app means accepting Spotify's Developer Terms and Platform
Rules **(to confirm the current text)**. The ones that shape this feature:

- Content from Spotify is shown with a link back to Spotify. Every item this
  plugin prints links to its `open.spotify.com` page.
- Content may not be used to train machine-learning models.
- Spotify may change or remove API endpoints. Some that were used by
  recommendation features are closed to new apps; the ones used here are not
  known to be.

## Fallbacks if Spotify's limits block this

ADR-0118 keeps two, built from the same pieces:

1. A source per artist or show from a **pasted link**, using only the instance's
   client credentials (no user sign-in).
2. **Keyless** artist and podcast data from Apple or Deezer, matched by name.

Neither gives "the artists I follow".
