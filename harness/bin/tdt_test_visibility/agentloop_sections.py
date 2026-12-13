"""PR-comment section builders for the agent-loop routes.

Split out of agentloop.py at the 700-line module budget: each section is a
pure (ctx) -> str builder over the lake snapshot in _DiffContext, and
SECTION_BUILDERS is the ordered registry pr_comment_body composes. A new
section = one builder + one SECTION_BUILDERS entry.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_FAIL_WORDS = ("failed", "fail", "error")
_PASS_WORDS = ("passed", "pass")


def _root() -> Path:
    return Path(__file__).resolve().parents[3]


@contextmanager
def _connection(conn):
    """Yield the caller's connection, or open (and close) a lake connection."""
    if conn is not None:
        yield conn
        return
    opened = None
    try:
        try:
            from . import lake as lake_mod
        except Exception:
            try:
                import lake as lake_mod  # type: ignore[no-redef]
            except Exception:
                lake_mod = None
        if lake_mod is not None:
            opened = lake_mod.connect()
        else:
            import duckdb

            env_path = os.environ.get("TDT_VISIBILITY_LAKE")
            default = _root() / ".cache" / "tdt-visibility" / "visibility.duckdb"
            candidate = Path(env_path) if env_path else default
            opened = duckdb.connect(str(candidate) if candidate.exists() else ":memory:")
        yield opened
    finally:
        if opened is not None:
            with suppress(Exception):
                opened.close()


def _fetch(conn, sql: str, params: tuple = ()) -> list[tuple]:
    try:
        if isinstance(params, dict):
            cur = conn.execute(sql, params)
        elif params:
            cur = conn.execute(sql, list(params))
        else:
            cur = conn.execute(sql)
        return [tuple(row) for row in cur.fetchall()]
    except Exception:
        return []


def _reports_run(name: str, conn) -> str | None:
    try:
        try:
            from . import reports as reports_mod
        except Exception:
            import reports as reports_mod  # type: ignore[no-redef]
        text = reports_mod.run_report(name, conn)
        return text if isinstance(text, str) and text.strip() else None
    except Exception:
        return None


def _one_line(text: Any, limit: int = 160) -> str:
    flat = re.sub(r"\s+", " ", str(text or "")).strip()
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _is_fail(outcome: Any) -> bool:
    word = str(outcome or "").strip().lower()
    return word in _FAIL_WORDS or "fail" in word


def _is_pass(outcome: Any) -> bool:
    word = str(outcome or "").strip().lower()
    return word in _PASS_WORDS


def _delta(latest: Any, previous: Any) -> str:
    try:
        return f"{int(latest) - int(previous):+d}"
    except (TypeError, ValueError):
        return "?"


def _knobs(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {"value": value}
        except ValueError:
            return {"value": value}
    return {"value": value}


def _env_row(conn, run_id: Any) -> tuple | None:
    rows = _fetch(
        conn,
        "SELECT python_version, pillow_version, platform, corpus_present,"
        " model_files_present, knobs, extra FROM env_snapshots WHERE run_id = ?",
        (run_id,),
    )
    return rows[0] if rows else None


@dataclass
class _DiffContext:
    """Everything a report section builder may need about the two runs."""

    conn: Any
    latest: tuple
    previous: tuple | None
    history: list[tuple]


def _section_counts(ctx: _DiffContext) -> str:
    lines = ["### Counts (latest - previous)", ""]
    labels = (("passed", 6), ("failed", 7), ("skipped", 8), ("xfail", 9))
    if ctx.previous:
        for label, idx in labels:
            delta = _delta(ctx.latest[idx], ctx.previous[idx])
            lines.append(f"- {label}: {ctx.latest[idx]} ({delta})")
    else:
        for label, idx in labels:
            lines.append(f"- {label}: {ctx.latest[idx]}")
    return "\n".join(lines)


def _section_signatures(ctx: _DiffContext) -> str:
    def fail_sigs(run_id: Any) -> set[str]:
        return {str(r[4]) for r in ctx.history if r[0] == run_id and r[4] and _is_fail(r[3])}

    lines = ["### New / removed failure signatures", ""]
    if ctx.previous:
        new = sorted(fail_sigs(ctx.latest[0]) - fail_sigs(ctx.previous[0]))
        removed = sorted(fail_sigs(ctx.previous[0]) - fail_sigs(ctx.latest[0]))
        lines.append(f"- new: {', '.join(f'`{s}`' for s in new) if new else 'none'}")
        lines.append(f"- removed: {', '.join(f'`{s}`' for s in removed) if removed else 'none'}")
    else:
        cur = sorted(fail_sigs(ctx.latest[0]))
        lines.append(f"- current: {', '.join(f'`{s}`' for s in cur) if cur else 'none'}")
    return "\n".join(lines)


def _section_regressions(ctx: _DiffContext) -> str:
    lines = ["### Top regressions", ""]
    report = _reports_run("regressions", ctx.conn)
    if report:
        text = report if len(report) <= 2000 else report[:2000] + "\n… (truncated)"
        lines.append(text.rstrip())
        return "\n".join(lines)
    if not ctx.previous:
        lines.append("- none recorded")
        return "\n".join(lines)

    def totals(run_id: Any) -> dict[str, float]:
        out: dict[str, float] = {}
        for r in ctx.history:
            if r[0] == run_id and isinstance(r[5], (int, float)):
                out[str(r[1])] = max(out.get(str(r[1]), 0), float(r[5]))
        return out

    cur_t, prev_t = totals(ctx.latest[0]), totals(ctx.previous[0])
    deltas = sorted(((cur_t[n] - prev_t[n], n) for n in cur_t.keys() & prev_t.keys()), reverse=True)
    shown = [(d, n) for d, n in deltas if d > 0][:5]
    if shown:
        for d, n in shown:
            lines.append(
                f"- `{n}` — +{int(d)}ms (latest {int(cur_t[n])}ms vs {int(prev_t[n])}ms)"
            )
    else:
        lines.append("- none recorded")
    return "\n".join(lines)


def _section_env_delta(ctx: _DiffContext) -> str:
    lines = ["### Environment delta", ""]
    cur_env = _env_row(ctx.conn, ctx.latest[0])
    prev_env = _env_row(ctx.conn, ctx.previous[0]) if ctx.previous else None
    if cur_env is None and prev_env is None:
        lines.append("- none recorded")
        return "\n".join(lines)
    changed: list[str] = []
    names = ["python", "pillow", "platform", "corpus", "model_files", "knobs", "extra"]
    for i, name in enumerate(names):
        a = cur_env[i] if cur_env else None
        b = prev_env[i] if prev_env else None
        if name == "knobs":
            ka, kb = _knobs(a), _knobs(b)
            diff = sorted(k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k))
            if diff:
                detail = ", ".join(f"{k}: {kb.get(k)!r} → {ka.get(k)!r}" for k in diff)
                changed.append(f"- knobs changed ({detail})")
        elif a != b:
            changed.append(f"- {name}: {b!r} → {a!r}")
    lines += changed or ["- none recorded (no environment change)"]
    return "\n".join(lines)


# Phase-4 routes (budgets, selective-CI advice) append one builder here;
# pr_comment_body below never needs restructuring to gain a section.


SECTION_BUILDERS: list[Callable[[_DiffContext], str]] = [
    _section_counts,
    _section_signatures,
    _section_regressions,
    _section_env_delta,
]
