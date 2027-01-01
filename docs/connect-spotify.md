# Connect Spotify: setting up an instance

Operators register one Spotify app for the instance; readers press **Connect Spotify** and sign in on Spotify's page. With no credentials, Connect is simply not offered and the rest of the app is unaffected. Plugin mechanics: [plugins](plugins.md); credentials and roles: [auth and API](auth-and-api.md).

## 1. Register the Spotify app (once)

1. Sign in at <https://developer.spotify.com/dashboard> and **Create app** (choose **Web API**).
2. Add every **Redirect URI** users may return to, matching exactly including port and path:
   - Local development: `http://127.0.0.1:5173/connect/spotify/callback`
   - Deployment: `https://<your domain>/connect/spotify/callback`

   Spotify accepts `https://` addresses and `http://` only for a loopback IP literal such as `127.0.0.1`; do not use `localhost` (see below). Some Spotify rules change; check the dashboard and Spotify's docs and fix this file if they differ.
3. In the app's **Settings**, copy the **Client ID** and reveal the **Client secret**. The secret is a password: never paste it into chat, a ticket, a commit or a screenshot.

## 2. Say who may sign in (development mode)

A new Spotify app starts in development mode: only accounts you list may sign in, up to a small cap. In **User Management**, add each person's name and Spotify account email. Anyone else is refused after Spotify sign-in. Opening Connect to everyone needs Spotify's extended-quota approval, which Spotify may refuse or delay.

## 3. Store the app's credentials (once)

Credentials are stored encrypted in `instance_secrets` or supplied by environment variables. **A stored row wins; environment is the fallback** for deployments whose platform injects secrets at boot. Both forms work; a row that cannot decrypt is an error, never a silent fallback.

Database row (preferred, written from inside the app):

1. Grant an account admin once from the deployment:

   ```bash
   uv run python -m app.ops admin grant <username>
   # docker compose exec api python -m app.ops admin grant <username>
   ```

   The account signs in again. The role is not self-grantable over HTTP, and the last enabled admin cannot be demoted.

2. That admin opens **My Sources → Add a source → Spotify** and uses **Set up Spotify for this instance**: client id, client secret and the address readers reach the site on. The card shows the exact redirect URI to register and refuses a non-origin address. The card then shows **Connect Spotify** for everyone.

Headless alternative:

```bash
uv run python -m app.ops spotify-app set     # asks for the secret, never echoes it
uv run python -m app.ops spotify-app show    # what is in force; never the secret
uv run python -m app.ops spotify-app clear   # forget the stored row
# docker compose exec api python -m app.ops spotify-app set
```

No restart is needed: the API reads the stored row per request that needs it and the worker reads it before each job. To rotate, update the stored row or env value; the old value stops being used immediately.

Environment form:

```bash
SPOTIFY_CLIENT_ID=<client ID>
SPOTIFY_CLIENT_SECRET=<client secret>
PUBLIC_BASE_URL=http://127.0.0.1:5173   # address readers reach the app on
```

All three are required and `PUBLIC_BASE_URL` must match the registered redirect origin. `SECRETS_KEY` stays in the environment only; it encrypts source secrets, stored tokens and the app credential, so losing or changing it makes those rows unreadable and readers must reconnect.

## 4. Local development: use `127.0.0.1`, not `localhost`

Spotify only returns to `https://` or a loopback IP literal, and the session cookie belongs to one host name: a session on `localhost` is not sent to `127.0.0.1`. Open the app at `http://127.0.0.1:5173` and sign in there (`make dev-api`, `make dev-worker`, `make dev-web`). If the web app only listens on `localhost`, run `cd frontend && npm run dev -- --host 127.0.0.1`; if port 5173 is taken, use that port everywhere (Spotify Redirect URI and `PUBLIC_BASE_URL`, plus `INTERNAL_API_URL` if the API is not on 8000). In production a normal `https://` domain works.

Do not reset or recreate the database to test this flow; apply migrations from [migrations](migrations.md) and keep existing data.

## 5. Try it and troubleshoot

After setup, open the app on the `PUBLIC_BASE_URL` origin, sign in and press **Connect Spotify** in **My Sources → Add a source → Spotify**. The callback returns to `/connect/spotify/callback`. Failures name the cause: unlisted account → Spotify development-mode refusal; missing cookie → host mismatch (`localhost` vs `127.0.0.1`); redirect mismatch → register the exact URI; credentials unreadable → `SECRETS_KEY` changed or lost.

## Security and terms

Tokens and app credentials are encrypted under `SECRETS_KEY`; plugins receive only a per-call access token and never the refresh token or app secret. Spotify's developer terms and rate limits apply; a refused token fails the source as `auth_required` without calling the plugin. From one artist or saved show that cannot be read, the rest of the fetch proceeds.
