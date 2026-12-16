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
from contextlib import suppress
from pathlib import Path
from typing import Any

from .reports_sql import REPORTS, ReportSpec
from .reports_sql._catalogue import DEFAULT_LIMITS, EMPTY_NOTES

# Reading a rendered page back lives in tablemd (one walk, two readers) and the
# terminal scrubber in terminal (one ANSI pattern, the repo's). Re-exported
# here because `reports` is where readers and the CLI already look for them.
from .tablemd import has_breach, has_refusal, measured_rows
from .terminal import scrub_control

__all__ = [
    "REPORTS",
    "ReportSpec",
    "has_breach",
    "has_refusal",
    "list_reports",
    "measured_rows",
    "run_report",
    "run_sql",
    "scrub_control",
    "sql_result",
]

MAX_ROWS = 200
DEFAULT_LIMIT = 50
DEFAULT_RUNS_WINDOW = 20
DEFAULT_THRESHOLD_MS = 240_000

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


def _connect() -> tuple[Any | None, bool, str | None]:
    """Open a read-only lake connection; return ``(conn, owned, path)``.

    Never raises: ``(None, False, path)`` means no lake is available, with
    ``path`` the file that was looked for (so the page can name it). The path
    is a return value, not a module global: a reader must never have to guess
    which file answered. Prefers
    ``lake.connect(...)``; falls back to opening ``lake_path()`` directly
    with DuckDB when the reports-level path was redirected (tests) or the
    lake module is absent but the file exists.

    No migration on read: schema is ensured only on writable connects
    (the ingest path), so a pre-column lake is left untouched and its
    failing queries render the graceful no-lake markdown naming the
    binder error.
    """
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
        return None, False, str(chosen)  # missing lake file -> "no lake data yet"
    if lake is not None:
        theirs: Any = None
        try:
            theirs = lake.lake_path()
        except Exception:
            theirs = None
        named = str(mine or theirs or ":memory:")
        if mine is not None and theirs is not None and Path(mine) != Path(theirs):
            try:
                return _duck_connect(mine), True, str(mine)
            except Exception:
                return None, False, str(mine)
        for args, kwargs in (
            ((), {"read_only": True}),
            ((True,), {}),
            ((), {}),
        ):
            try:
                return lake.connect(*args, **kwargs), True, named
            except TypeError:
                continue
            except Exception:
                return None, False, named
        return None, False, named
    if mine is not None and Path(mine).exists():
        try:
            return _duck_connect(mine), True, str(mine)
        except Exception:
            return None, False, str(mine)
    return None, False, None if mine is None else str(mine)


def _as_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _coerce_params(name: str, params: dict | None) -> dict[str, int]:
    raw = params or {}
    limit = _as_int(raw.get("limit"), DEFAULT_LIMITS.get(name, DEFAULT_LIMIT))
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
    # One cell is one table row: flatten line breaks, then scrub (colour and
    # hyperlinks stripped, other controls visible). Every rendered cell --
    # header, data, takeaway, error detail -- passes through here, so no other
    # call site has to remember to.
    flat = text.replace("\r", " ").replace("\n", " ")
    return scrub_control(flat).replace("|", "\\|")


def _error_budget_takeaway(headers: list[str] | tuple[str, ...], rows: list[tuple]) -> str:
    verdict_idx = list(headers).index("verdict") if "verdict" in headers else 3
    breaches = [
        _fmt_cell(row[0])
        for row in rows
        if len(row) > verdict_idx and str(row[verdict_idx]) == "BREACH"
    ]
    if breaches:
        return f"**Takeaway:** BUDGET BREACH: {', '.join(breaches)}."
    return "**Takeaway:** within budget (or insufficient history)."


def _mttc_takeaway(headers: list[str] | tuple[str, ...], rows: list[tuple]) -> str:
    """MTTC's verdict, owned by ``mttc.py``: a deferred import (it renders through this
    module) keeps one owner of the sentence instead of a copy that drifts."""
    from .mttc import verdict_line

    return verdict_line(list(headers), rows)


# Per-report takeaway overrides: severity belongs in the one line skimmers
# read, not buried in a verdict column. Keyed by report name.
_TAKEAWAY_OVERRIDES = {"error-budget": _error_budget_takeaway, "mttc": _mttc_takeaway}


def _render(
    title: str,
    description: str,
    headers: list[str] | tuple[str, ...],
    rows: list[tuple],
    *,
    empty_note: str | None = None,
    truncated: bool = False,
    report_name: str | None = None,
    source: str | None = None,
    footer_note: str | None = None,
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
    footer = f"_Source: {source or 'DuckDB visibility lake'} (read-only)."
    footer += " At most 200 rows shown."
    if truncated:
        footer += " Result truncated at 200 rows."
    footer += "_"
    lines.append("")
    if footer_note:  # a caveat the numbers need (a wall clock, a pace, a missing table)
        lines.append(f"_{_fmt_cell(footer_note)}_")
    lines.append(footer)
    return "\n".join(lines) + "\n"


def _no_lake_md(title: str, detail: str = "", path: str | None = None) -> str:
    # A bare "lake unavailable" (no file yet) is routine; a named failure is
    # not — it takes over the takeaway so it can never read as an empty lake.
    # Either way the file that was looked for is named: `VISIBILITY_HOME`
    # names the runs directory and the lake is its sibling, so a wrong home
    # silently reads a different file one level up.
    looked_for = f"\n_Source: no lake file at {path}._\n" if path else ""
    if detail and detail != "lake unavailable":
        return (
            f"# {title}\n\n"
            f"**Takeaway:** {_NO_LAKE} — query failed: {_fmt_cell(detail)}.\n\n"
            "The visibility lake answered with an error instead of rows. "
            "Fix the lake (or the report SQL) and retry.\n" + looked_for
        )
    suffix = f" ({_fmt_cell(detail)})" if detail else ""
    return (
        f"# {title}\n\n"
        f"**Takeaway:** {_NO_LAKE}.\n\n"
        f"The visibility lake is unavailable or has no matching tables yet{suffix}. "
        "Run the suite with the observer enabled, then retry.\n" + looked_for
    )


def _headers_of(cursor: Any, fallback: tuple[str, ...]) -> list[str]:
    description = getattr(cursor, "description", None)
    if description:
        names = [str(d[0]) for d in description]
        if names:
            return names
    return list(fallback)


def _lake_label(path: str | None) -> str:
    """The `_Source:` leader: which file answered, in the reader's words."""
    if path is None:
        return "DuckDB visibility lake (in-memory)"
    if path == ":memory:":
        return "DuckDB visibility lake (in-memory; no lake file)"
    return f"DuckDB visibility lake {path}"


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
    path: str | None = None
    if active is None:
        active, owned, path = _connect()
        if active is None:
            if spec.refuses_without_lake:
                return _render(
                    spec.title,
                    spec.description,
                    ("trusted", "why"),
                    [
                        (
                            f"REFUSED: no lake file at {path or 'the default path'}",
                            "nothing has been ingested here; `make visibility-ingest` creates it",
                        )
                    ],
                    report_name=name,
                    source=_lake_label(path),
                )
            return _no_lake_md(spec.title, "lake unavailable", path=path)
    source = (
        "DuckDB visibility lake (caller-supplied connection)"
        if conn is not None
        else _lake_label(path)
    )
    try:
        bound = _bind_params(spec.sql_template, _coerce_params(name, params))
        cursor = active.execute(spec.sql_template, bound)
        rows = [tuple(row) for row in cursor.fetchall()][:MAX_ROWS]
        headers = _headers_of(cursor, spec.columns)
        return _render(
            spec.title,
            spec.description,
            headers,
            rows,
            empty_note=EMPTY_NOTES.get(name),
            report_name=name,
            source=source,
        )
    except Exception as exc:  # missing tables, unavailable lake, bad conn
        return _no_lake_md(spec.title, f"{type(exc).__name__}: {exc}"[:200], path=path)
    finally:
        if owned and active is not None:
            with suppress(Exception):
                active.close()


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


def sql_result(query: str) -> tuple[str, int]:
    """Run a guarded read-only query; return ``(markdown, exit code)``.

    The code is decided here, where the lake's answer is known, never read
    back off the page: *no lake to read* (2) is not the same fact as *a lake
    that answered nothing* (0), and `observe sql ... || fail` must fire on the
    first. Codes and the reason: docs/testing-visibility.md §1.3/§5b. Rejects
    non-SELECT/WITH, multiple statements and mutating keywords. Never raises.
    """
    if not query or not query.strip():
        return "# SQL rejected\n\n**Takeaway:** empty query.\n", 2
    reason, cleaned = _scan_sql(query)
    if reason is not None:
        return (
            "# SQL rejected\n\n"
            f"**Takeaway:** rejected — {_fmt_cell(reason)}.\n\n"
            "Only a single read-only SELECT/WITH statement is allowed.\n"
        ), 2
    conn, owned, path = _connect()
    if conn is None:
        return _no_lake_md("SQL result", "lake unavailable", path=path), 2
    try:
        cursor = conn.execute(cleaned)
        fetched = cursor.fetchmany(MAX_ROWS + 1)
        truncated = len(fetched) > MAX_ROWS
        rows = [tuple(row) for row in fetched[:MAX_ROWS]]
        headers = _headers_of(cursor, ())
        if not headers and rows:
            headers = [f"col_{i + 1}" for i in range(len(rows[0]))]
        return (
            _render(
                "SQL result",
                "Read-only SELECT/WITH against the visibility lake.",
                headers,
                rows,
                truncated=truncated,
                source=_lake_label(path),
            ),
            0,
        )
    except Exception as exc:
        return (
            "# SQL error\n\n"
            f"**Takeaway:** {_fmt_cell(type(exc).__name__)}: {_fmt_cell(str(exc))[:300]}.\n"
        ), 2
    finally:
        if owned:
            with suppress(Exception):
                conn.close()


def run_sql(query: str) -> str:
    """The SQL page alone, for a reader; :func:`sql_result` owns the code."""
    return sql_result(query)[0]
