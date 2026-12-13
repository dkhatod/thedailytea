"""Canned SQL reports over the DuckDB visibility lake.

Built against the frozen ``lake`` contract: ``lake.connect(read_only=...)``
returns a DuckDB connection with the schema ensured, and ``lake.lake_path()``
resolves the database file. The lake is imported lazily, at call time, so this
module imports cleanly (and every report degrades to a "no lake data yet"
markdown page) before ``lake.py`` exists or when the database is absent.
Tests may inject either a fake ``lake`` module or monkeypatch this module's
``lake_path``; both seams are honoured at call time.

All report SQL is read-only ``SELECT`` with named ``$param`` placeholders
(``$limit``, ``$runs_window``, ``$threshold_ms``) bound from a validated
params dict — values are never interpolated into SQL text. Outcome matching
is case-insensitive and accepts the pytest vocabulary (``passed`` /
``failed`` / ``skipped``, with xfail carried by ``reason_code``) plus common
aliases (``pass`` / ``fail`` / ``error`` / ``xfailed``).

Heuristics worth knowing:

- Windows ("last 20 runs") order runs by ``started_at``; the lake is assumed
  to store ISO-8601 UTC text or timestamps, which sort chronologically.
- ``order-dependent`` lists co-failing tests in the same suite run as
  polluter candidates because the schema has no per-run execution sequence.
- Ambient-diff attribution (which environmental difference made a test fail
  in-suite but pass alone) needs per-test capture that the schema does not
  carry, so it is folded into ``order-dependent`` rather than invented.
- ``mttr`` measures days until the first later run carrying no test with the
  signature: a resolved *proxy*, not a verified fix.
- ``near-timeout`` assumes the platform per-test cap is 300 s, so the default
  threshold (240000 ms) fires at 80% of cap and the margin is shown to cap.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Collection
from contextlib import suppress
from pathlib import Path
from typing import Any

from .reports_sql import REPORTS, ReportSpec

__all__ = ["REPORTS", "ReportSpec", "has_breach", "list_reports", "run_report", "run_sql"]

MAX_ROWS = 200
DEFAULT_LIMIT = 50
DEFAULT_RUNS_WINDOW = 20
DEFAULT_THRESHOLD_MS = 240_000

_DEFAULT_LIMITS: dict[str, int] = {
    "slow": 50,
    "desk-debt": 200,
    "file-budget": 20,
    "hermeticity": 50,
}

_EMPTY_NOTES: dict[str, str] = {
    "cache-hit": "No cache-stage spans recorded yet — cache telemetry is absent, "
    "not a zero hit rate.",
    "order-dependent": "No order-dependent candidates. This comparison needs "
    "alone/single-stage runs in the lake; without them it cannot be made.",
}

_NO_LAKE = "no lake data yet"

_PARAM_NAMES = ("limit", "runs_window", "threshold_ms")


def lake_path() -> Any:
    """Resolve the lake DB path via ``lake.lake_path()`` at call time.

    Dynamic on purpose: monkeypatching ``lake.lake_path`` (or replacing this
    function on the reports module) is honoured. Raises ``ImportError`` when
    the lake module is unavailable.
    """
    lake = _lake_module()
    if lake is None:
        raise ImportError("visibility lake module is not available")
    return lake.lake_path()


def _lake_module() -> Any | None:
    try:
        return importlib.import_module(f"{__package__}.lake")
    except Exception:
        return None


def _duck_connect(path: Any) -> Any:
    import duckdb

    return duckdb.connect(str(path), read_only=True)


# Additive columns the lake schema adds to pre-existing lakes (see
# lake.SCHEMA's ALTER ... ADD COLUMN IF NOT EXISTS statements). This probe
# is metadata-only (LIMIT 0, no rows read): on a current lake it costs one
# binder pass per report open and nothing else — no writable open, no DDL.
_SCHEMA_PROBE_SQL = "SELECT total_us, skip_reason, name_fingerprint FROM test_results LIMIT 0"


def _is_missing_column_error(exc: BaseException) -> bool:
    """True when DuckDB rejected a reference to a column the lake lacks."""
    if "binder" in type(exc).__name__.lower():
        return True
    message = str(exc).lower()
    return "binder error" in message or "referenced column" in message


def _try_upgrade_lake() -> None:
    """Best-effort writable ``ensure_schema`` pass on the resolved lake.

    Never raises: any failure (write lock held by a concurrent ingest, a
    fake lake without a writable connect or ``ensure_schema``, a missing
    lake module) leaves the lake exactly as it was, and the caller falls
    back to the pre-existing read-only behaviour.
    """
    try:
        lake = _lake_module()
        try:
            mine = lake_path()
        except Exception:
            mine = None
        theirs: Any = None
        if lake is not None:
            try:
                theirs = lake.lake_path()
            except Exception:
                theirs = None
        aligned = (
            lake is not None and theirs is not None and (mine is None or Path(mine) == Path(theirs))
        )
        if aligned:
            # lake.connect(writable) runs ensure_schema itself.
            writable: Any = None
            for args, kwargs in (((), {"read_only": False}), ((False,), {})):
                try:
                    writable = lake.connect(*args, **kwargs)
                    break
                except TypeError:
                    continue
            if writable is not None:
                with suppress(Exception):
                    writable.close()
            return
        target = mine if mine is not None else theirs
        ensure = getattr(lake, "ensure_schema", None) if lake is not None else None
        if target is None or not callable(ensure) or not Path(target).is_file():
            return
        import duckdb

        writable = duckdb.connect(str(target))
        try:
            ensure(writable)
        finally:
            with suppress(Exception):
                writable.close()
    except Exception:
        return


def _connect() -> tuple[Any | None, bool]:
    """Open a read-only lake connection; return ``(conn, owned)``.

    Never raises: ``(None, False)`` means no lake is available. Prefers
    ``lake.connect(...)``; falls back to opening ``lake_path()`` directly
    with DuckDB when the reports-level path was redirected (tests) or the
    lake module is absent but the file exists.

    Migration-on-read: a lake created before the additive columns existed
    passes the read-only open but fails every duration query with a binder
    error, which used to render as a misleading "no lake data yet". So
    after opening read-only, one metadata-only probe checks for the
    additive columns; only when the probe proves one missing does this
    make a single brief writable pass (``_try_upgrade_lake`` runs the
    lake's idempotent ``ensure_schema``) and reopen read-only. If the
    writable pass cannot open — e.g. a concurrent ingest holds the write
    lock — the original read-only connection is returned unchanged and
    each report degrades exactly as it did before: queries needing the
    column render the graceful no-lake markdown naming the binder error,
    queries that do not still render. A missing lake file is untouched:
    it still resolves to ``(None, False)`` before any probe.
    """
    conn, owned = _connect_read_only()
    if conn is None or not owned:
        return conn, owned
    try:
        conn.execute(_SCHEMA_PROBE_SQL).fetchall()
        return conn, True
    except Exception as exc:
        if not _is_missing_column_error(exc):
            return conn, True
    with suppress(Exception):
        conn.close()
    _try_upgrade_lake()
    reopened, reopened_owned = _connect_read_only()
    if reopened is not None:
        return reopened, reopened_owned
    return None, False


def _connect_read_only() -> tuple[Any | None, bool]:
    """Open the lake read-only (no schema work); see ``_connect``."""
    lake = _lake_module()
    try:
        mine = lake_path()
    except Exception:
        mine = None
    chosen = mine
    if lake is not None and chosen is None:
        try:
            chosen = lake.lake_path()
        except Exception:
            chosen = None
    if chosen is not None and str(chosen) not in ("", ":memory:") and not Path(chosen).exists():
        return None, False  # missing lake file -> "no lake data yet"
    if lake is not None:
        theirs: Any = None
        try:
            theirs = lake.lake_path()
        except Exception:
            theirs = None
        if mine is not None and theirs is not None and Path(mine) != Path(theirs):
            try:
                return _duck_connect(mine), True
            except Exception:
                return None, False
        for args, kwargs in (
            ((), {"read_only": True}),
            ((True,), {}),
            ((), {}),
        ):
            try:
                return lake.connect(*args, **kwargs), True
            except TypeError:
                continue
            except Exception:
                return None, False
        return None, False
    if mine is not None and Path(mine).exists():
        try:
            return _duck_connect(mine), True
        except Exception:
            return None, False
    return None, False


def _as_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _coerce_params(name: str, params: dict | None) -> dict[str, int]:
    raw = params or {}
    limit = _as_int(raw.get("limit"), _DEFAULT_LIMITS.get(name, DEFAULT_LIMIT))
    window = _as_int(raw.get("runs_window"), DEFAULT_RUNS_WINDOW)
    threshold = _as_int(raw.get("threshold_ms"), DEFAULT_THRESHOLD_MS)
    return {
        "limit": max(1, min(MAX_ROWS, limit)),
        "runs_window": max(1, min(10_000, window)),
        "threshold_ms": max(0, threshold),
    }


def _bind_params(sql: str, values: dict[str, int]) -> dict[str, int]:
    wanted = set(re.findall(r"\$([a-z_][a-z0-9_]*)", sql)) & set(_PARAM_NAMES)
    return {key: values[key] for key in wanted}


def _fmt_cell(value: Any) -> str:
    if value is None:
        text = ""
    elif isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, float):
        text = str(int(value)) if value.is_integer() else f"{value:.2f}".rstrip("0").rstrip(".")
    else:
        text = str(value)
    return text.replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def _error_budget_takeaway(headers: list[str] | tuple[str, ...], rows: list[tuple]) -> str:
    verdict_idx = list(headers).index("verdict") if "verdict" in headers else 3
    breaches = [
        str(row[0]) for row in rows if len(row) > verdict_idx and str(row[verdict_idx]) == "BREACH"
    ]
    if breaches:
        return f"**Takeaway:** BUDGET BREACH: {', '.join(breaches)}."
    return "**Takeaway:** within budget (or insufficient history)."


# Per-report takeaway overrides: severity belongs in the one line skimmers
# read, not buried in a verdict column. Keyed by report name.
_TAKEAWAY_OVERRIDES = {"error-budget": _error_budget_takeaway}


def _render(
    title: str,
    description: str,
    headers: list[str] | tuple[str, ...],
    rows: list[tuple],
    *,
    empty_note: str | None = None,
    truncated: bool = False,
    report_name: str | None = None,
) -> str:
    lines = [f"# {title}", ""]
    if description:
        lines += [description, ""]
    if rows:
        first = ""
        if headers:
            first = f" — first row: {_fmt_cell(headers[0])} = {_fmt_cell(rows[0][0])}"
        override = _TAKEAWAY_OVERRIDES.get(report_name or "")
        lines.append(
            override(headers, rows)
            if override is not None
            else f"**Takeaway:** {len(rows)} row(s) matched{first}."
        )
        lines.append("")
        lines.append("| " + " | ".join(_fmt_cell(h) for h in headers) + " |")
        lines.append("| " + " | ".join("---" for _ in headers) + " |")
        for row in rows:
            cells = [_fmt_cell(row[i]) if i < len(row) else "" for i in range(len(headers))]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("**Takeaway:** 0 rows matched.")
        lines.append("")
        if empty_note:
            lines.append(f"_{empty_note}_")
            lines.append("")
    footer = "_Source: DuckDB visibility lake (read-only). At most 200 rows shown."
    if truncated:
        footer += " Result truncated at 200 rows."
    footer += "_"
    lines.append("")
    lines.append(footer)
    return "\n".join(lines) + "\n"


def _no_lake_md(title: str, detail: str = "") -> str:
    # A bare "lake unavailable" (no file yet) is routine; a named failure is
    # not — it takes over the takeaway so it can never read as an empty lake.
    if detail and detail != "lake unavailable":
        return (
            f"# {title}\n\n"
            f"**Takeaway:** {_NO_LAKE} — query failed: {_fmt_cell(detail)}.\n\n"
            "The visibility lake answered with an error instead of rows. "
            "Fix the lake (or the report SQL) and retry.\n"
        )
    suffix = f" ({_fmt_cell(detail)})" if detail else ""
    return (
        f"# {title}\n\n"
        f"**Takeaway:** {_NO_LAKE}.\n\n"
        f"The visibility lake is unavailable or has no matching tables yet{suffix}. "
        "Run the suite with the observer enabled, then retry.\n"
    )


def _headers_of(cursor: Any, fallback: tuple[str, ...]) -> list[str]:
    description = getattr(cursor, "description", None)
    if description:
        names = [str(d[0]) for d in description]
        if names:
            return names
    return list(fallback)


def run_report(name: str, conn: Any = None, params: dict | None = None) -> str:
    """Render one canned report as markdown; never raises for missing data."""
    spec = REPORTS.get(name)
    if spec is None:
        listing = ", ".join(sorted(REPORTS))
        return (
            f"# Unknown report: {_fmt_cell(name)}\n\n"
            f"**Takeaway:** no such report. Available reports: {listing}.\n"
        )
    owned = False
    active = conn
    try:
        if active is None:
            active, owned = _connect()
            if active is None:
                return _no_lake_md(spec.title, "lake unavailable")
        bound = _bind_params(spec.sql_template, _coerce_params(name, params))
        cursor = active.execute(spec.sql_template, bound)
        rows = [tuple(row) for row in cursor.fetchall()][:MAX_ROWS]
        headers = _headers_of(cursor, spec.columns)
        return _render(
            spec.title,
            spec.description,
            headers,
            rows,
            empty_note=_EMPTY_NOTES.get(name),
            report_name=name,
        )
    except Exception as exc:  # missing tables, unavailable lake, bad conn
        return _no_lake_md(spec.title, f"{type(exc).__name__}: {exc}"[:200])
    finally:
        if owned and active is not None:
            with suppress(Exception):
                active.close()


def has_breach(markdown: str, metrics: Collection[str] | None = None) -> bool:
    """True when a rendered table row's verdict cell is exactly ``BREACH``.

    Header-aware: the verdict column index comes from the header row
    (case-insensitive), so prose (e.g. the error-budget takeaway line)
    and BREACH-looking text in other cells never count, and a table with
    no verdict column never breaches. Only error-budget emits BREACH
    verdicts today, so a strict check on other reports is a no-op.
    Escaped pipes (``\\|``, as ``_fmt_cell`` emits) do not split cells,
    and 'insufficient history' verdicts are not ``BREACH``.

    Scoped form: when ``metrics`` is given, only rows whose first cell
    (the metric column, as ``_error_budget_takeaway`` reads ``row[0]``)
    is exactly in ``metrics`` count; ``None`` is the unscoped any-BREACH
    check and an empty collection never breaches.
    """
    wanted: set[str] | None = None if metrics is None else set(metrics)
    verdict_idx: int | None = None
    at_table_start = True
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            verdict_idx = None
            at_table_start = True
            continue
        # Leading pipe makes the first split piece empty; a trailing pipe
        # makes the last piece empty. Drop only those artifacts.
        cells = re.split(r"(?<!\\)\|", stripped)[1:]
        if stripped.endswith("|") and cells and cells[-1] == "":
            cells = cells[:-1]
        cells = [cell.strip() for cell in cells]
        lowered = [cell.lower() for cell in cells]
        if at_table_start:
            # Only the first row of a table is its header; a data cell that
            # merely says 'verdict' must not move the column.
            at_table_start = False
            if "verdict" in lowered:
                verdict_idx = lowered.index("verdict")
            continue
        if verdict_idx is None or not cells:
            continue
        if all(cell and set(cell) <= {"-"} for cell in cells):
            continue  # separator row (---)
        if (
            len(cells) > verdict_idx
            and cells[verdict_idx] == "BREACH"
            and (wanted is None or cells[0] in wanted)
        ):
            return True
    return False


def list_reports() -> str:
    """Markdown index of every canned report plus the CLI shapes."""
    lines = [
        "# Visibility lake reports",
        "",
        "| name | title | description |",
        "| --- | --- | --- |",
    ]
    for name in sorted(REPORTS):
        spec = REPORTS[name]
        lines.append(
            f"| {_fmt_cell(name)} | {_fmt_cell(spec.title)} | {_fmt_cell(spec.description)} |"
        )
    lines += [
        "",
        "Usage:",
        "",
        "- `observe report <name>` — render one report",
        "- `observe report --list` — this index",
        '- `observe sql "<query>"` — run a guarded read-only SELECT/WITH',
        "",
    ]
    return "\n".join(lines)


_FORBIDDEN_KEYWORDS = {
    "attach",
    "detach",
    "copy",
    "install",
    "load",
    "pragma",
    "create",
    "alter",
    "drop",
    "truncate",
    "insert",
    "update",
    "delete",
    "merge",
    "call",
    "set",
    "use",
    "grant",
    "revoke",
    "vacuum",
    "export",
    "import",
}


def _scan_sql(query: str) -> tuple[str | None, str]:
    """Return ``(reason, cleaned)``; ``reason`` is None when the SQL is one
    statement whose first keyword is SELECT/WITH and which contains no
    mutating keyword outside string literals and comments."""
    cleaned: list[str] = []
    semicolons: list[int] = []
    i = 0
    n = len(query)
    state = ""  # '', 'single', 'double', 'line', 'block'
    while i < n:
        ch = query[i]
        nxt = query[i + 1] if i + 1 < n else ""
        if state == "line":
            if ch == "\n":
                state = ""
                cleaned.append("\n")
            else:
                cleaned.append(" ")
        elif state == "block":
            if ch == "*" and nxt == "/":
                cleaned.append("  ")
                i += 2
                state = ""
                continue
            cleaned.append(" ")
        elif state in ("single", "double"):
            quote = "'" if state == "single" else '"'
            cleaned.append(" ")
            if ch == quote:
                if nxt == quote:  # escaped quote
                    cleaned.append(" ")
                    i += 2
                    continue
                state = ""
        else:
            if ch == "'":
                state = "single"
                cleaned.append(" ")
            elif ch == '"':
                state = "double"
                cleaned.append(" ")
            elif ch == "-" and nxt == "-":
                state = "line"
                cleaned.append("  ")
                i += 2
                continue
            elif ch == "/" and nxt == "*":
                state = "block"
                cleaned.append("  ")
                i += 2
                continue
            elif ch == ";":
                semicolons.append(len(cleaned))
                cleaned.append(";")
            else:
                cleaned.append(ch)
        i += 1
    if state in ("single", "double"):
        return "unterminated string literal", ""
    text = "".join(cleaned)
    if len(semicolons) > 1:
        return "multiple statements are not allowed", ""
    statement = query
    if semicolons:
        pos = semicolons[0]
        if text[pos + 1 :].strip():
            return "multiple statements are not allowed", ""
        # cleaned[] maps 1:1 onto query indices; execute the original text
        # (literals intact) up to the trailing semicolon.
        statement = query[:pos].rstrip()
        text = text[:pos].rstrip()
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text.lower())
    if not tokens:
        return "empty query", ""
    if tokens[0] not in ("select", "with"):
        return f"only SELECT/WITH queries are allowed (starts with {tokens[0]!r})", ""
    bad = next((tok for tok in tokens if tok in _FORBIDDEN_KEYWORDS), None)
    if bad is not None:
        return f"keyword {bad.upper()} is not allowed in read-only SQL", ""
    return None, statement


def run_sql(query: str) -> str:
    """Run a guarded read-only query against the lake; render markdown.

    Rejects non-SELECT/WITH statements, multiple statements and mutating
    keywords (ATTACH/COPY/INSERT/...). Never raises for missing data.
    """
    if not query or not query.strip():
        return "# SQL rejected\n\n**Takeaway:** empty query.\n"
    reason, cleaned = _scan_sql(query)
    if reason is not None:
        return (
            "# SQL rejected\n\n"
            f"**Takeaway:** rejected — {_fmt_cell(reason)}.\n\n"
            "Only a single read-only SELECT/WITH statement is allowed.\n"
        )
    conn, owned = _connect()
    if conn is None:
        return _no_lake_md("SQL result", "lake unavailable")
    try:
        cursor = conn.execute(cleaned)
        fetched = cursor.fetchmany(MAX_ROWS + 1)
        truncated = len(fetched) > MAX_ROWS
        rows = [tuple(row) for row in fetched[:MAX_ROWS]]
        headers = _headers_of(cursor, ())
        if not headers and rows:
            headers = [f"col_{i + 1}" for i in range(len(rows[0]))]
        return _render(
            "SQL result",
            "Read-only SELECT/WITH against the visibility lake.",
            headers,
            rows,
            truncated=truncated,
        )
    except Exception as exc:
        return (
            "# SQL error\n\n"
            f"**Takeaway:** {_fmt_cell(type(exc).__name__)}: {_fmt_cell(str(exc))[:300]}.\n"
        )
    finally:
        if owned:
            with suppress(Exception):
                conn.close()
