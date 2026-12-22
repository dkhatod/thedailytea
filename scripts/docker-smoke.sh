#!/usr/bin/env bash
set -euo pipefail

# Exercise form CSRF validation through the actual browser-facing server.
origin="${PUBLIC_ORIGIN:-http://127.0.0.1:${WEB_PORT:-3000}}"
# Compose starts web after the API becomes healthy, but does not wait for web.
ready=false
for _ in $(seq 1 60); do
  if curl -sS -o /dev/null "$origin/register" 2>/dev/null; then
    ready=true
    break
  fi
  sleep 1
done
if [ "$ready" != true ]; then
  echo "web did not become reachable at $origin" >&2
  exit 1
fi
post() {
  curl -sS -o /dev/null -w '%{http_code}' -X POST \
    -H "Origin: $1" -H 'Content-Type: application/x-www-form-urlencoded' \
    --data 'username=&password=' "$origin/register"
}
status=$(post "$origin")
if [ "$status" != 422 ]; then
  echo "same-origin invalid signup did not reach validation (HTTP $status)" >&2
  exit 1
fi
status=$(post 'https://cross-site.invalid')
if [ "$status" != 403 ]; then
  echo "cross-origin signup was not rejected (HTTP $status)" >&2
  exit 1
fi
# A client cannot select the server's trusted origin through proxy headers.
status=$(curl -sS -o /dev/null -w '%{http_code}' -X POST \
  -H 'Origin: https://cross-site.invalid' \
  -H 'X-Dailytea-Protocol: https' -H 'X-Dailytea-Host: cross-site.invalid' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'username=&password=' "$origin/register")
if [ "$status" != 403 ]; then
  echo "spoofed origin headers bypassed the form check (HTTP $status)" >&2
  exit 1
fi
worker=$(docker compose --profile app ps -q worker)
health=$(docker inspect --format '{{if .Config.Healthcheck}}{{index .Config.Healthcheck.Test 0}}{{end}}' "$worker")
if [ "$health" != NONE ]; then
  echo "worker inherits an HTTP health check: $health" >&2
  exit 1
fi
# Long-running services come back when Docker restarts; migrations stay one-shot.
for service in postgres api worker web; do
  container=$(docker compose --profile app ps -q "$service")
  policy=$(docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' "$container")
  if [ "$policy" != unless-stopped ]; then
    echo "$service has unexpected restart policy: $policy" >&2
    exit 1
  fi
done
# Exercise the actual derived-picture store as the worker's unprivileged user.
docker compose --profile app exec -T worker python -c \
  'from app.services.picture_facts_store import PictureFactsStore; PictureFactsStore.at()'
docker compose --profile app exec -T api python -c \
  'import tempfile; tempfile.TemporaryFile(dir="/var/lib/dailytea/avatars").close()'
docker compose --profile app exec -T api python -c \
  'from httpcore2._ssl import default_ssl_context; assert default_ssl_context().cert_store_stats()["x509_ca"] > 0, "API image has no trusted CA certificates"'
echo 'Docker signup origin, worker health, writable storage and CA trust passed'
