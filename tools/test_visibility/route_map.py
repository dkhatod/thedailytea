"""The key neither half of the lake owns: FastAPI path template -> handler module.

`product_spans.route` is a path template and `test_coverage.source_file` is a
repo-relative path; nothing links them, so "which slow route has thin test
coverage?" cannot be asked. The link exists only inside the app the API actually
serves, so it is *derived from the app* (never a hand-kept table) and recorded
once per ingest into `route_owners`, which keeps the reports pure SQL.
Why at ingest, not in a report: a report is a read-only query (single-digit ms)
and `observe sql` interpolates the very same spec text — importing the product
app inside a report would make a read-only query execute product code, and the
join would no longer be reproducible by hand in SQL. Ingest already pays for
folding runs; measured on this tree, cold ``import app.main`` is 0.9 s and the
walk is 42 ms for 101 route/method pairs.
Derivation, not a guess:

- the app is built with a **dead database URL** and a throwaway secrets key —
  the pattern ``backend/app/export_openapi.py`` already proves: routes, never a
  connection;
- FastAPI defers ``include_router`` as ``_IncludedRouter`` placeholders, so the
  walk recurses through anything exposing ``effective_candidates()``. Duck
  typing (not a private import) keeps it working on a starlette-shaped route
  list too;
- a handler resolves to a source file through its module's ``__file__``
  (packages and unusual layouts included), made repo-relative to match
  ``test_coverage.source_file``; a module that resolves into the environment
  (``.venv``, ``site-packages`` — FastAPI's own ``/docs`` routes) is dropped,
  so framework routes never show up as blind spots.
Two failure modes are refused rather than papered over: a derivation that finds
nothing never deletes the last map (a broken import must not turn every route
into "untested"), and a route the current app no longer declares stays absent,
so `route-risk` names it ``unmapped`` instead of inventing coverage for it.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

__all__ = ["REPO_ROOT", "load_app", "owners", "refresh", "refresh_if_observed"]

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Port 1: connection refused. Building the app must never touch the network.
DEAD_URL = "postgresql://user:pass@localhost:1/nodb"


def _leaves(routes: Iterable[Any]) -> Iterator[Any]:
    """Every concrete route, descending through FastAPI's deferred includes."""
    for route in routes:
        candidates = getattr(route, "effective_candidates", None)
        if callable(candidates):
            yield from _leaves(candidates())
        elif getattr(route, "endpoint", None) is not None:
            yield route


def _vendored(relative: str) -> bool:
    """A module that belongs to the environment, not the product.

    Framework routes (``/docs``, ``/openapi.json``) live in ``.venv/...
    /site-packages/fastapi``: inside the checkout, but nothing a test here can
    or should cover, so they must never look like a blind spot.
    """
    return any(
        part.startswith(".") or part in {"site-packages", "node_modules"}
        for part in Path(relative).parts
    )


def _source_of(module: str | None, repo_root: Path) -> str | None:
    """The module's source file as a repo-relative posix path, or ``None``."""
    loaded = sys.modules.get(module or "")
    filename = getattr(loaded, "__file__", None)
    if not filename:
        return None
    try:
        relative = Path(filename).resolve().relative_to(Path(repo_root).resolve())
    except ValueError:  # a venv or a checkout outside the repo
        return None
    posix = relative.as_posix()
    return None if _vendored(posix) else posix


def owners(app: Any, repo_root: Path) -> list[tuple[str, str, str]]:
    """``(route template, method, handler source)`` for every route of ``app``.

    Sorted and deduplicated: one row per (template, method), the same key
    ``product_spans`` groups by. A template declared twice (a mounting bug, or
    two routers) keeps the first declaration, which is the one FastAPI serves,
    so ``route_owners`` can never violate its own primary key.
    """
    found: dict[tuple[str, str], str] = {}
    for route in _leaves(app.router.routes):
        template = getattr(route, "path_format", None) or getattr(route, "path", None)
        source = _source_of(getattr(route.endpoint, "__module__", None), repo_root)
        if not template or source is None:
            continue
        for method in getattr(route, "methods", None) or ():
            found.setdefault((template, method), source)
    return [(template, method, source) for (template, method), source in sorted(found.items())]


@contextmanager
def _without_foreign_env(names: set[str]) -> Iterator[None]:
    """Hide ``names`` from the environment for the duration of the block."""
    saved = {name: os.environ.pop(name) for name in names if name in os.environ}
    try:
        yield
    finally:
        os.environ.update(saved)


def _app_settings() -> Any:
    """The app's settings, built with this tool's own ``TDT_`` names hidden.

    `app.config` refuses an unknown ``TDT_``-prefixed variable as a deployment
    typo guard, but the visibility tool legitimately owns ``TDT_OBSERVER`` and
    the rest of the run namespace, so the app's own field names are read from
    ``Settings`` (never a hardcoded list) and everything else ``TDT_``-prefixed
    is set aside. ``home.HOME_ENV`` needs no hiding: it is outside that namespace.
    """
    from app.config import Settings

    known = {"TDT_" + name.upper() for name in Settings.model_fields}
    foreign = {name for name in os.environ if name.startswith("TDT_") and name not in known}
    with _without_foreign_env(foreign):
        # ``telemetry_dir`` empty on purpose: this app only ever contributes
        # routes, and the operator's telemetry directory must not be touched by
        # a report helper.
        return Settings(
            database_url=DEAD_URL,
            database_direct_url=DEAD_URL,
            secrets_key="k" * 32,
            telemetry_dir="",
        )


def load_app(
    repo_root: Path | None = None, *, app_factory: Callable[[Path], Any] | None = None
) -> Any:
    """Build the product's FastAPI app without a database or any network read."""
    root = Path(repo_root or REPO_ROOT)
    if app_factory is not None:
        return app_factory(root)
    backend = root / "backend"
    if backend.is_dir() and str(backend) not in sys.path:
        sys.path.append(str(backend))
    from app.main import create_app

    return create_app(_app_settings())


def refresh(conn: Any, repo_root: Path | None = None, app: Any = None) -> int:
    """Replace ``route_owners`` with the app's current routes; rows written.

    Wholesale replacement, not an upsert: a route removed from the app must
    leave the map, otherwise a deleted endpoint keeps a stale owner forever.
    An empty derivation keeps the previous rows and reports 0.
    """
    root = Path(repo_root or REPO_ROOT)
    derived = owners(app if app is not None else load_app(root), root)
    if not derived:
        return 0
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute("DELETE FROM route_owners")
        conn.executemany(
            "INSERT INTO route_owners (route, method, source_file) VALUES (?, ?, ?)",
            [tuple(row) for row in derived],
        )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise
    return len(derived)


def refresh_if_observed(conn: Any, repo_root: Path | None = None) -> None:
    """Refresh the map for an ingest that already has product spans to explain.

    Only then: building the app costs about a second, and a telemetry-off lake
    has nothing to explain, so a routine `observe ingest` after a test run never
    imports the product app. Best-effort — `refresh` refuses to wipe a good map
    with an empty derivation, and the ingest must not fail over a map.
    """
    if conn.execute("SELECT 1 FROM product_spans LIMIT 1").fetchone() is None:
        return
    try:
        refresh(conn, repo_root)
    except Exception as exc:  # observer stays fail-soft and honest
        # Type only: a settings/validation error can echo environment values
        # back in its message, and nothing here may log a secret (§13).
        print(f"visibility: route map skipped: {type(exc).__name__}", file=sys.stderr)
