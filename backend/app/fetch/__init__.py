"""The shared fetch layer: the only route to the network (docs/plugins.md §5).

Plugins receive the client built here as `ctx.http`. It enforces:

- **Timeouts** on connect, read, write and pool acquisition.
- **A response size cap** on the decoded body, applied while it streams, so a
  huge, endless or gzip-bombed response cannot exhaust memory.
- **SSRF blocking.** Before every request — including every redirect hop,
  because httpx sends each hop through the transport — the host is resolved
  and every address must be public. Each new connection resolves again and
  connects only to those validated addresses, never the hostname. Private,
  loopback, link-local, multicast, reserved and unspecified ranges are rejected.
- **A redirect limit.**
- **A per-host budget** (`app.fetch.budget`, ADR-0091 am. 03): a token bucket and a
  concurrency cap per host, and a deferral window from `Retry-After` (seconds or
  HTTP-date) or `Cache-Control: max-age`. A deferred request answers 429 with
  `Retry-After` and `X-Tea-Host-Budget: deferred` — a return flag, never an exception
  and never a drop.

Not yet here (docs/plugins.md §5): retry with backoff and the shared response
cache. Conditional GETs are a plugin's own `ctx.state` (ETag, If-Modified-Since).

This module imports nothing from the domain layers (import-linter contract
"The fetch layer does not depend on domain layers").
"""

from __future__ import annotations

from app.fetch.address import Resolver, is_public_address, system_resolver
from app.fetch.guard import (
    DEFAULT_MAX_BYTES,
    DEFAULT_TIMEOUT_S,
    MAX_REDIRECTS,
    USER_AGENT,
    BlockedDestinationError,
    GuardedTransport,
    PinnedNetworkBackend,
    ResponseTooLargeError,
    build_client,
    check_destination,
)

__all__ = [
    "DEFAULT_MAX_BYTES",
    "DEFAULT_TIMEOUT_S",
    "MAX_REDIRECTS",
    "USER_AGENT",
    "BlockedDestinationError",
    "GuardedTransport",
    "PinnedNetworkBackend",
    "Resolver",
    "ResponseTooLargeError",
    "build_client",
    "check_destination",
    "is_public_address",
    "system_resolver",
]
