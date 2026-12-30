"""PR-comment composition for the agent-loop routes.

SECTION_BUILDERS is the ordered registry of actionable note builders over the
lake snapshot in _DiffContext; compose_pr_comment renders the marked comment
the PR writer updates in place. A new section = one builder + one
SECTION_BUILDERS entry.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from typing import Any

START_MARKER = "<!-- tdt-visibility:start -->"
END_MARKER = "<!-- tdt-visibility:end -->"

_FAIL_WORDS = ("failed", "fail", "error")
_PASS_WORDS = ("passed", "pass")
_XFAIL_WORDS = ("xfail", "xfailed", "xpass", "xpassed")
_SHOWN_FAILURES = 8
_SHOWN_FIXED = 5


@contextmanager
def _connection(conn):
    """Yield the caller's connection, or open (and close) a lake connection."""
    if conn is not None:
        yield conn
        return
    from . import lake as lake_mod

    opened = lake_mod.connect()
    try:
        yield opened
    finally:
        with suppress(Exception):
            opened.close()


def _fetch(conn, sql: str, params: tuple | dict[str, Any] = ()) -> list[tuple]:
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
        from . import reports as reports_mod

        text = reports_mod.run_report(name, conn)
        return text if isinstance(text, str) and text.strip() else None
    except Exception:
        return None


def _one_line(text: Any, limit: int = 160) -> str:
    flat = re.sub(r"\s+", " ", str(text or "")).strip()
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _code(text: Any, limit: int = 80) -> str:
    return "`" + _one_line(str(text or "").replace("`", "'"), limit) + "`"


def _is_fail(outcome: Any) -> bool:
    word = str(outcome or "").strip().lower()
    return word not in _XFAIL_WORDS and (word in _FAIL_WORDS or "fail" in word)


def _is_pass(outcome: Any) -> bool:
    word = str(outcome or "").strip().lower()
    return word in _PASS_WORDS


def _env_row(conn, run_id: Any) -> tuple | None:
    rows = _fetch(
        conn,
        "SELECT python_version, pillow_version, platform, corpus_present,"
        " model_files_present, parameters, extra FROM env_snapshots WHERE run_id = ?",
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


def _short_nodeid(nodeid: Any) -> str:
    text = str(nodeid or "").strip()
    if text.startswith("backend/tests/"):
        text = text[len("backend/tests/") :]
    text = text.replace("`", "'")
    return text if len(text) <= 90 else text[:55] + "…" + text[-30:]


def _reason(row: tuple) -> str:
    code = str(row[7] if len(row) > 7 and row[7] else "").strip().lower()
    if code and code != "ok":
        return _one_line(code.replace("_", " "), 40)
    return "failed"


def _failure_key(row: tuple) -> str:
    return str(row[4] or row[1] or "")


def _section_failures(ctx: _DiffContext) -> str:
    latest_rows = [r for r in ctx.history if r[0] == ctx.latest[0]]
    current = [r for r in latest_rows if _is_fail(r[3])]
    baseline = (
        [r for r in ctx.history if r[0] == ctx.previous[0] and _is_fail(r[3])]
        if ctx.previous
        else []
    )
    if not current and not baseline:
        return ""
    current_keys = {_failure_key(r) for r in current}
    current_nodes = {str(r[1]) for r in current}
    baseline_keys = {_failure_key(r) for r in baseline}
    latest_by_node = {str(r[1]): r for r in latest_rows}
    fixed: set[str] = set()
    unverified: dict[str, str] = {}
    for row in baseline:
        if _failure_key(row) in current_keys:
            continue
        node = str(row[1])
        if node in current_nodes:
            continue
        name = _short_nodeid(node)
        latest_row = latest_by_node.get(node)
        if latest_row is not None and _is_pass(latest_row[3]):
            fixed.add(name)
        else:
            state = (
                "not in latest run"
                if latest_row is None
                else f"{_one_line(latest_row[3], 20).lower()} in latest run"
            )
            unverified.setdefault(name, state)
    fixed_names = sorted(fixed)
    unverified_names = sorted(unverified)
    more_fixed = len(fixed_names) - _SHOWN_FIXED
    fixed_text = ", ".join(_code(name, 90) for name in fixed_names[:_SHOWN_FIXED])
    if more_fixed > 0:
        fixed_text += f" (+{more_fixed} more)"
    lines: list[str] = []
    if current:
        lines += ["### Failures", ""]
        for row in current[:_SHOWN_FAILURES]:
            marker = " (new)" if ctx.previous and _failure_key(row) not in baseline_keys else ""
            lines.append(f"- {_code(_short_nodeid(row[1]), 90)} — {_reason(row)}{marker}")
        if len(current) > _SHOWN_FAILURES:
            lines.append(f"- +{len(current) - _SHOWN_FAILURES} more failing test(s) not shown")
        if fixed_names:
            lines += ["", f"Fixed since the previous same-stage run: {fixed_text}"]
    elif fixed_names:
        lines += ["### Fixed", ""]
        for name in fixed_names[:_SHOWN_FIXED]:
            lines.append(f"- {_code(name, 90)} — now passing")
        if more_fixed > 0:
            lines.append(f"- +{more_fixed} more fixed test(s) not shown")
    if unverified_names:
        if lines:
            lines.append("")
        lines += ["### Baseline failures without a passing result", ""]
        for name in unverified_names[:_SHOWN_FIXED]:
            lines.append(f"- {_code(name, 90)} — {unverified[name]}")
        more_unverified = len(unverified_names) - _SHOWN_FIXED
        if more_unverified > 0:
            lines.append(f"- +{more_unverified} more baseline failure(s) not shown")
    return "\n".join(lines)


def _duration(ms: Any) -> str:
    try:
        value = float(ms)
    except (TypeError, ValueError):
        return "?"
    if abs(value) >= 1000:
        return f"{value / 1000:.1f}s".replace(".0s", "s")
    return f"{value:.0f}ms"


def _regression_rows(conn) -> list[tuple]:
    try:
        from .reports_sql import REPORTS

        spec = REPORTS.get("regressions")
        if spec is None:
            return []
        return _fetch(conn, spec.sql, {"limit": 3, "runs_window": 20})
    except Exception:
        return []


def _section_regressions(ctx: _DiffContext) -> str:
    rows = _regression_rows(ctx.conn)
    if not rows:
        return ""
    lines = ["### Slow regressions in this run", ""]
    for row in rows[:3]:
        nodeid = _short_nodeid(row[0])
        current_ms, prior_ms, delta_ms = row[1], row[2], row[3]
        pct = row[4]
        pct_text = f", +{float(pct):.0f}%" if isinstance(pct, (int, float)) else ""
        lines.append(
            f"- {_code(nodeid, 90)} — {_duration(current_ms)} vs {_duration(prior_ms)}"
            f" (+{_duration(delta_ms)}{pct_text})"
        )
    return "\n".join(lines)


def _env_text(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _section_environment(ctx: _DiffContext) -> str:
    if not ctx.previous:
        return ""
    cur_env = _env_row(ctx.conn, ctx.latest[0])
    prev_env = _env_row(ctx.conn, ctx.previous[0])
    if cur_env is None or prev_env is None:
        return ""
    changes: list[str] = []
    for index, label in ((0, "Python"), (1, "Pillow"), (2, "Platform")):
        before = _env_text(prev_env[index])
        after = _env_text(cur_env[index])
        if before and after and before != after:
            changes.append(f"- {label}: {_code(before, 80)} → {_code(after, 80)}")
    if not changes:
        return ""
    return "### Environment changes\n\n" + "\n".join(changes)


def _git_snapshot(conn, run_id: Any) -> tuple[str | None, bool]:
    rows = _fetch(conn, "SELECT sha, dirty FROM git_snapshots WHERE run_id = ?", (run_id,))
    if not rows:
        return None, False
    sha = str(rows[0][0] or "").strip()
    if not sha or sha.startswith("-"):
        sha = None
    return sha, bool(rows[0][1])


def _selection_row(conn, run_id: Any, head_sha: str | None) -> tuple[tuple | None, str]:
    joined = _fetch(
        conn,
        "SELECT run_id, base_sha, head_sha, selected_nodeids, changed_files, mode,"
        " created_at FROM selection_runs WHERE run_id = ?"
        " ORDER BY created_at DESC, run_id DESC LIMIT 1",
        (run_id,),
    )
    if joined:
        return joined[0], "run"
    if not head_sha:
        return None, "none"
    matched = _fetch(
        conn,
        "SELECT run_id, base_sha, head_sha, selected_nodeids, changed_files, mode,"
        " created_at FROM selection_runs WHERE head_sha = ?"
        " ORDER BY CASE WHEN mode LIKE 'verify-changed:%' THEN 0 ELSE 1 END,"
        " created_at DESC, run_id DESC LIMIT 1",
        (head_sha,),
    )
    return (matched[0], "pr") if matched else (None, "none")


def _selection_text(row: tuple | None, source: str) -> str:
    if row is None:
        return "selection not recorded for this run"
    mode = str(row[5] or "")
    selected = list(row[3] or [])
    changed = list(row[4] or [])
    paths = f"{len(changed)} changed path{'s' if len(changed) != 1 else ''}"
    if mode.endswith(":fallback") or mode == "fallback":
        text = f"full suite (selection fell back; {paths})"
    elif mode == "all":
        text = f"full suite (safety valve; {paths})"
    elif mode == "verify-changed:selected":
        count = len(selected)
        text = f"impact-selected: {count} test file{'s' if count != 1 else ''} from {paths}"
    elif mode == "coverage":
        count = len(selected)
        text = f"impact-selected: {count} test{'s' if count != 1 else ''} from {paths}"
    elif not mode:
        text = f"selection recorded (unclassified; {paths})"
    else:
        text = f"selection {_code(mode, 40)}: {len(selected)} selected from {paths}"
    return f"PR selection: {text}" if source == "pr" else text


def _repo_link_base() -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip("/")
    if not repo:
        return None
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    return f"{server}/{repo}"


def _commit_label(sha: Any) -> str | None:
    text = str(sha or "").strip()
    if not text:
        return None
    short = text[:12]
    base = _repo_link_base()
    if base and len(text) >= 7:
        return f"[`{short}`]({base}/commit/{text})"
    return f"`{short}`"


def _workflow_link() -> str | None:
    base = _repo_link_base()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not base or not run_id:
        return None
    return f"[workflow run]({base}/actions/runs/{run_id})"


def _scope_line(ctx: _DiffContext) -> str:
    results = [r for r in ctx.history if r[0] == ctx.latest[0]]
    stage = str(ctx.latest[3] or "unknown")
    parts: list[str] = []
    if results:
        files = {str(r[2]) for r in results if r[2]}
        noun = "test" if len(results) == 1 else "tests"
        files_note = f" across {len(files)} file{'s' if len(files) != 1 else ''}" if files else ""
        parts.append(f"{len(results)} {noun}{files_note} in {_code(stage, 40)}")
    else:
        parts.append(f"run {_code(stage, 40)} (test results not recorded)")
    head_sha, dirty = _git_snapshot(ctx.conn, ctx.latest[0])
    selection, selection_source = _selection_row(ctx.conn, ctx.latest[0], head_sha)
    parts.append(_selection_text(selection, selection_source))
    base_sha = str(selection[1] or "").strip() if selection else ""
    selected_head = str(selection[2] or "").strip() if selection else ""
    if selected_head and not selected_head.startswith("-"):
        head_sha = head_sha or selected_head
    base_label = _commit_label(base_sha)
    head_label = _commit_label(head_sha)
    if base_label and head_label:
        parts.append(f"base {base_label} → head {head_label}")
    elif head_label:
        parts.append(f"head {head_label} (base not recorded)")
    else:
        parts.append("commit not recorded")
    if dirty:
        parts.append("uncommitted worktree snapshot")
    link = _workflow_link()
    if link:
        parts.append(link)
    return "**Scope:** " + " · ".join(parts)


def compose_pr_comment(conn, runs: list[tuple], history: list[tuple]) -> str:
    lines = [START_MARKER, "## Test visibility", ""]
    if not runs:
        lines += ["No test runs recorded in the visibility lake yet.", "", END_MARKER, ""]
        return "\n".join(lines)
    latest = runs[0]
    same_stage = next(
        (r for r in runs[1:] if str(r[3] or "") == str(latest[3] or "") and r[0] != latest[0]),
        None,
    )
    ctx = _DiffContext(conn=conn, latest=latest, previous=same_stage, history=history)
    lines.append(_scope_line(ctx))
    if same_stage is None:
        if len(runs) > 1:
            lines += ["", "No earlier same-stage run found, so there is no baseline to compare."]
        else:
            lines += ["", "First recorded run for this stage, so there is no baseline to compare."]
    sections = [section for build in SECTION_BUILDERS if (section := build(ctx))]
    for section in sections:
        lines += ["", section]
    if not sections:
        lines += ["", "No notable changes."]
    lines += ["", END_MARKER, ""]
    return "\n".join(lines)


SECTION_BUILDERS: list[Callable[[_DiffContext], str]] = [
    _section_failures,
    _section_regressions,
    _section_environment,
]
