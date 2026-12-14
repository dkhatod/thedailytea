"""Per-request HTTP spans for the optional performance recorder.

Opt-in and free when off: nothing here is imported, no middleware is
installed and no SQLAlchemy listener is attached unless
`Settings.performance_dir` (``TDT_PERFORMANCE_DIR``) names a private
directory. When it does, every request appends one ``product_spans`` row to
the same local store the worker writes job spans to, and the lake picks it up
on the next `observe ingest` — so "which route got slower, and how many
queries did it need?" is a canned report instead of a guess.

What a reader of the store can feel, per row:

- ``route`` — the *template* (``/v1/editions/{edition_id}/cuts``), never the
  raw path. An id in a group-by is a different row per request and answers
  nothing; a template is the shape code owns. Unmatched requests (404, probes)
  share ``/{unmatched}``, so a broken link shows as a count, not a flood.
- ``duration_ms`` — wall time from entry to the last body chunk, in
  milliseconds with fraction. Whole milliseconds would collapse every fast
  route to ``0`` and hide exactly the drift the report exists to find.
- ``query_count`` / ``rows_returned`` — statements this request executed and
  rows they produced. A route whose query count climbs while rows stay flat is
  an N+1: one round trip per row an earlier query should have returned.
- ``status`` — the response status the route produced; ``0`` means no response
  (a crashed handler or a client that went away), which is not a success.

The span is installed inside the request-id middleware, so its numbers are the
handler's own time, not the few microseconds the outer stack adds.
"""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from sqlalchemy import event

UNMATCHED_ROUTE = "/{unmatched}"


class QueryTally:
    """What one request's statements did; mutated from the SQLAlchemy listener.

    A mutable holder on purpose: ``@app.middleware`` and SQLAlchemy's greenlet
    both run in a *copy* of the context, so a rebind (`counter = 0`) is
    invisible to them while mutating this object is visible to all three.
    """

    __slots__ = ("queries", "rows")

    def __init__(self) -> None:
        self.queries = 0
        self.rows = 0


_TALLY: ContextVar[QueryTally | None] = ContextVar("http_query_tally", default=None)


def _tally_queries(
    conn: Any,
    cursor: Any,
    _statement: str,
    _parameters: Any,
    _context: Any,
    _executemany: bool,
) -> None:
    tally = _TALLY.get()
    if tally is not None:
        tally.queries += 1


def _tally_rows(
    conn: Any,
    cursor: Any,
    _statement: str,
    _parameters: Any,
    _context: Any,
    _executemany: bool,
) -> None:
    tally = _TALLY.get()
    if tally is not None:
        # Driver-dependent: -1/None when the count is unknown, so only add
        # what a driver actually reported.
        rows = getattr(cursor, "rowcount", None)
        if isinstance(rows, int) and rows > 0:
            tally.rows += rows


def count_queries(engine: Any) -> None:
    """Count this engine's statements into the request currently in flight.

    Outside a request the ContextVar is empty and the listeners do nothing, so
    worker or startup traffic on the same engine is not counted for anybody.
    """
    event.listen(engine.sync_engine, "before_cursor_execute", _tally_queries)
    event.listen(engine.sync_engine, "after_cursor_execute", _tally_rows)


def _route_template(scope: dict) -> str:
    """The route the request matched, as a template; never the raw path."""
    route = scope.get("route")
    path = getattr(route, "path_format", None) or getattr(route, "path", None)
    return path if isinstance(path, str) and path.startswith("/") else UNMATCHED_ROUTE


class HttpSpanMiddleware:
    """One span per request: route, status, duration, queries, bytes.

    A pure ASGI middleware rather than ``@app.middleware("http")``: it runs in
    the request's own context (so the query tally is shared with the handler)
    and it sees the last body chunk, so a streamed response is timed and
    measured rather than timed to its first byte.
    """

    def __init__(self, app: Any, recorder: Any) -> None:
        self.app = app
        self.recorder = recorder

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        tally = QueryTally()
        token = _TALLY.set(tally)
        started = time.perf_counter()
        status = 0
        body_bytes = 0

        async def counting_send(message: dict) -> None:
            nonlocal status, body_bytes
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                body_bytes += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, counting_send)
        finally:
            _TALLY.reset(token)
            self.recorder.http_span(
                method=str(scope.get("method", "")),
                route=_route_template(scope),
                status=status,
                duration_ms=(time.perf_counter() - started) * 1000.0,
                query_count=tally.queries,
                rows_returned=tally.rows,
                response_bytes=body_bytes,
            )


def _own_lifespan(app: Any, recorder: Any) -> None:
    """Start the recorder with the app and flush it on shutdown."""
    previous = app.router.lifespan_context

    @asynccontextmanager
    async def with_recorder(app_: Any):
        recorder.start()
        try:
            if previous is None:
                yield
            else:
                async with previous(app_):
                    yield
        finally:
            recorder.close()

    app.router.lifespan_context = with_recorder


def enable_if_configured(app: Any, engine: Any, settings: Any) -> Any | None:
    """Attach the request instrumentation when the operator asked for it.

    Returns the recorder it created (``None`` when disabled or unavailable);
    the app owns its lifetime from here. A recorder that cannot start — an
    unwritable or shared directory — degrades to no spans and a log line; it
    never fails a request.
    """
    directory = getattr(settings, "performance_dir", "")
    if not directory:
        return None
    from app.telemetry import PerformanceRecorder

    try:
        recorder = PerformanceRecorder(Path(directory), worker_id=f"api:{os.getpid()}")
    except Exception:  # telemetry must never stop the API from booting
        return None
    app.add_middleware(HttpSpanMiddleware, recorder=recorder)
    count_queries(engine)
    _own_lifespan(app, recorder)
    return recorder
