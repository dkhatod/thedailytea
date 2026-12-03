# ADR-0128: The instance's app credentials live in the database, encrypted

- **Status:** proposed
- **Date:** 2026-12-03
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0118 (connected accounts), ADR-0014 (source secrets at rest),
  TASK-DK0537, `docs/connect-spotify.md`, `docs/auth-and-api.md` §1

## Context

ADR-0118 gave the instance's outside-account app one home: the environment
(`PUBLIC_BASE_URL`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`). It works, and
it is wrong in three ways that cost more as the product grows.

1. **A password on the host file system.** The only way to set a credential is
   to edit `.env` on the machine that runs the deployment. A container
   deployment then has to carry that value into the container, where any
   `docker inspect`, image layer or support bundle can expose it.
2. **Rotation is a redeploy.** Changing the secret means editing a file and
   restarting the API and the worker, so operators rotate creditentials seldom
   or not at all.
3. **It does not survive its own deployment.** Restoring a database does not
   restore the app: the credentials live nowhere near the data they unlock. In
   Docker the API container did not even receive the three variables, so Connect
   was silently unavailable no matter what `.env` said.

Meanwhile the product already stores far more sensitive material — per-source
secrets and every OAuth token — encrypted in Postgres with `SECRETS_KEY`
through `app.core.source_secrets` (ADR-0014). The instance's own client secret
is the *same kind of value* and had the weaker home.

## Decision

We will keep the instance's app credentials in the database, encrypted with the
same key and the same helpers as source secrets.

- **One table.** `instance_secrets(name, payload, updated_at, updated_by)` holds
  one encrypted JSON object per name. It has no `user_id`: like
  `instance_settings`, the row belongs to the instance.
- **`SECRETS_KEY` stays in the environment.** It is the key, not a value the key
  protects; putting it in the same database it protects would be theatre. It is
  one variable, and it already protects every source secret and token.
- **The stored row wins; the environment is the fallback.** A deployment that
  injects secrets at boot (a platform secret store) keeps working unchanged, and
  a provider with no row behaves exactly as it does today.
- **A row that will not decrypt is an error, never a fallback.** A changed
  `SECRETS_KEY` must be seen, not silently downgraded to weaker configuration.
- **The writer is the app, for an admin.** `PUT /v1/instance/connected-app`
  stores the app and `DELETE` forgets it; both require an enabled admin (403
  otherwise) and both call the same service the command uses. `GET` is open to
  any signed-in reader and returns only what a reader needs: whether Connect is
  offered, a masked client id, and the redirect URI to register — never the
  secret. The card in **My Sources** is the form.
- **A command remains, for a deployment with no admin yet or no browser.**
  `python -m app.ops spotify-app set|show|clear` asks for the secret on the
  terminal and never takes it as an argument, and `admin grant <username>` is how
  an instance gets its first admin. Neither is a second storage path: both write
  through `app.services.instance_app`.
- **No cache.** The API and the worker read the row when they need it (the
  worker once per work tick), so a rotation is in force on the next request or
  job instead of at the next restart.

The address a provider returns the browser to is stored with the credential
because the two only make sense together: the redirect URI is a function of the
app's public address, and its rule is one function (`config_connections.origin_only`)
shared by both homes.

## Consequences

### Positive

- A deployment holds no app credential on disk: nothing in `.env`, the image, or
  `docker inspect`.
- Rotation is one command, no restart, no rebuild.
- The credentials travel with the database: a restore restores what unlocks it.
- One rule for every Connect route and the worker (`InstanceApp.configured`), so
  the provider list and the token step cannot disagree.
- Docker needs no credential variables at all; it works because the data does.

### Negative

- The ops command needs shell access to the deployment, which a hosted operator
  may not have. That is the point of the environment fallback, and it is why the
  fallback is kept rather than removed.
- Rotating `SECRETS_KEY` now also breaks the instance app, not only source
  secrets and tokens. One more object to re-enter after a key rotation.
- A `bytea` blob is not queryable: "which app is configured" is answered by
  decrypting, not by a column. Accepted: there is exactly one row today.

### Neutral

- `docker compose exec api python -m app.ops spotify-app set` becomes the
  documented path; the three environment variables remain supported.
- The stored shape is versionless JSON. A future shape change is a new `name` or
  a field defaulted on read, not a schema migration.

## Alternatives considered

- **Docker secret / mounted file** (`SPOTIFY_CLIENT_SECRET_FILE`): keeps the
  value out of the environment, but it is still on the host's file system and
  still needs a restart to rotate. Rejected as the primary answer; it remains a
  reasonable *environment* injection mechanism, which the fallback already
  allows.
- **An HTTP route at the start, with no command:** rejected only because an
  instance whose readers all sign up as `user` would have no way to get its first
  admin. The route arrived once the role gate did; the command stayed for that
  bootstrap and for headless deployments.
- **A KMS / external secret manager:** the durable answer for a hosted product
  with more than one instance app. Rejected here because it adds a dependency
  and a network round-trip to read a value we already have a key for.

## References

- `backend/app/services/instance_app.py` — the one resolution rule
- `backend/app/ops.py` — the writer
- `backend/migrations/versions/20261203_0900_0032_instance_secrets.py`
- `docs/connect-spotify.md` §3, §4
- `docs/data-model.md` §2
