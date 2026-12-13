"""Agent-loop automation over the DuckDB test-visibility lake.

Scaffolding, not five bespoke functions: ``ROUTES`` maps each route name to a
:class:`RouteSpec`, writes go only through ``file_friction_entry`` /
``upsert_pr_comment`` (dry-run lives in the writers), and the PR-comment body
is assembled from ``SECTION_BUILDERS``. Lake/reports imports are lazy and
fail-soft. Friction filing is write-only -- never read the inbox here, and
only mark a signature filed after the friction command succeeded.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any

from .agentloop_sections import (
    SECTION_BUILDERS,
    _connection,
    _DiffContext,
    _fetch,
    _is_fail,
    _is_pass,
    _one_line,
    _reports_run,
    _root,
)

START_MARKER = "<!-- tdt-visibility:start -->"
END_MARKER = "<!-- tdt-visibility:end -->"
NEAR_TIMEOUT_MS = 5000
MAX_COMMENT_CHARS = 60000
MAX_FRICTION_BYTES = 280

WRITE_MODES = frozenset({"read", "suggest", "write"})


@dataclass(frozen=True)
class RouteSpec:
    """One agent-loop route. Adding a route = one handler + one ROUTES entry."""

    title: str
    handler: Callable[..., Any]
    write_mode: str

    def __post_init__(self) -> None:
        if self.write_mode not in WRITE_MODES:
            raise ValueError(
                f"unknown write_mode {self.write_mode!r}; expected {sorted(WRITE_MODES)}"
            )


def _matches(text: Any, files: list[str] | None) -> bool:
    if not files:
        return True
    haystack = str(text or "").lower()
    return any(str(f).lower() in haystack for f in files)


def _runs(conn) -> list[tuple]:
    return _fetch(
        conn,
        "SELECT run_id, started_at, finished_at, stage, exit_code, verdict,"
        " passed, failed, skipped, xfail, host FROM runs"
        " ORDER BY started_at DESC, run_id DESC",
    )


def _history(conn, files: list[str] | None = None) -> list[tuple]:
    """(run_id, nodeid, file, outcome, signature, total_ms) in run order."""
    joined = _fetch(
        conn,
        "SELECT tr.run_id, tr.nodeid, tr.file, tr.outcome, tr.signature, tr.total_ms,"
        " r.started_at FROM test_results tr LEFT JOIN runs r ON r.run_id = tr.run_id"
        " ORDER BY r.started_at, tr.run_id, tr.nodeid, tr.attempt",
    )
    if joined:
        rows = joined
    else:
        rows = _fetch(
            conn,
            "SELECT run_id, nodeid, file, outcome, signature, total_ms, NULL"
            " FROM test_results ORDER BY run_id, nodeid, attempt",
        )
    return [row for row in rows if not files or _matches(row[2], files) or _matches(row[1], files)]


def _flips(outcomes: list[Any]) -> tuple[int, int, int]:
    """(flips, failures, passes) counting pass/fail category transitions."""
    seq = ["fail" if _is_fail(o) else "pass" if _is_pass(o) else "" for o in outcomes]
    seq = [s for s in seq if s]
    flips = sum(1 for a, b in pairwise(seq) if a != b)
    return flips, seq.count("fail"), seq.count("pass")


# --- route 20: pre-task brief -------------------------------------------------


def brief(files: list[str] | None = None, conn=None) -> str:
    with _connection(conn) as c:
        files = [f for f in (files or []) if f] or None
        lines = ["# Test visibility brief", ""]
        lines.append(f"Scope: {', '.join(files) if files else 'all recorded files'}")
        lines += ["", "## Active signatures", ""]
        sig_rows = _fetch(
            c, "SELECT signature, normalized, sample, seen_count, last_run FROM signatures"
        )
        sig_rows = [r for r in sig_rows if _matches(r[2], files) or _matches(r[1], files)]
        sig_rows.sort(key=lambda r: (r[3] or 0, str(r[4] or "")), reverse=True)
        if sig_rows:
            for sig, _norm, sample, seen, _last in sig_rows[:20]:
                lines.append(f"- `{sig}` — seen {seen} runs: {_one_line(sample)}")
        else:
            lines.append("- none recorded")

        lines += ["", "## Flaky tests in scope", ""]
        by_node: dict[str, list[tuple]] = {}
        for row in _history(c, files):
            by_node.setdefault(str(row[1]), []).append(row)
        flaky = []
        for nodeid, rows in by_node.items():
            flips, fails, passes = _flips([r[3] for r in rows])
            if flips >= 1 and fails and passes:
                flaky.append((fails, flips, nodeid, rows[0][2], passes))
        flaky.sort(reverse=True)
        if flaky:
            for fails, flips, nodeid, file_, passes in flaky[:20]:
                lines.append(
                    f"- `{nodeid}` ({file_}) — {flips} flips, {fails} failed / {passes} passed"
                )
        else:
            lines.append("- none recorded")

        lines += ["", "## Last verdict per stage", ""]
        seen_stages: set[str] = set()
        stage_lines = []
        for r in _runs(c):
            stage = str(r[3] or "")
            if stage in seen_stages:
                continue
            seen_stages.add(stage)
            stage_lines.append(
                f"- {stage}: {r[5]} (run `{r[0]}`, passed={r[6]} failed={r[7]}"
                f" skipped={r[8]} xfail={r[9]}, started {r[1]})"
            )
        lines += stage_lines or ["- none recorded"]

        lines += ["", f"## Near-timeout tests (slowest ≥{NEAR_TIMEOUT_MS}ms)", ""]
        slow = [
            r
            for r in _history(c, files)
            if isinstance(r[5], (int, float)) and r[5] >= NEAR_TIMEOUT_MS
        ]
        slow.sort(key=lambda r: r[5], reverse=True)
        if slow:
            for r in slow[:10]:
                lines.append(f"- `{r[1]}` ({r[2]}) — {int(r[5])}ms in run `{r[0]}`")
        else:
            lines.append("- none recorded")
        lines.append("")
        return "\n".join(lines)


# --- route 22: friction filing ------------------------------------------------


def _friction_summary(signature: str, seen: int, sample: Any, top_nodeid: str) -> str:
    prefix = f"test-visibility: signature {signature} failed {seen} runs ("
    suffix = f") → smallest fix: investigate {top_nodeid}"
    budget = MAX_FRICTION_BYTES - len(prefix.encode()) - len(suffix.encode())
    flat = re.sub(r"\s+", " ", str(sample or "")).strip()
    if len(flat.encode()) > budget and budget > 1:
        raw = flat.encode()
        flat = raw[: budget - 1].decode("utf-8", errors="ignore") + "…"
    return prefix + flat + suffix


def _top_nodeid(conn, signature: str) -> str:
    rows = _fetch(
        conn,
        "SELECT nodeid, COUNT(*) AS n FROM test_results WHERE signature = ?"
        " GROUP BY nodeid ORDER BY n DESC LIMIT 1",
        (signature,),
    )
    if rows and rows[0][0]:
        return str(rows[0][0])
    rows = [
        r
        for r in _fetch(conn, "SELECT nodeid, outcome, signature FROM test_results")
        if r[2] == signature and _is_fail(r[1])
    ]
    return str(rows[0][0]) if rows else "unknown"


def file_friction_entry(text: str, *, dry_run: bool = False) -> bool:
    """The single friction writer seam. True = filed (or would file, dry-run).

    The exact CLI is `harness.py friction <summary>`: friction.py itself has
    no ``__main__`` and would exit 0 filing nothing. Write-only and
    fail-closed outside git (see friction.py); the summary is never echoed
    on success, and never read back anywhere in this module.
    """
    flat = re.sub(r"\s+", " ", str(text or "")).strip()
    if not flat:
        print("[error] friction entry must be non-empty", file=sys.stderr)
        return False
    if len(flat.encode()) > MAX_FRICTION_BYTES:
        flat = flat.encode()[:MAX_FRICTION_BYTES].decode("utf-8", errors="ignore").rstrip()
    if dry_run:
        print(f"would file: {flat}")
        return True
    harness = _root() / "harness" / "bin" / "harness.py"
    try:
        proc = subprocess.run(
            [sys.executable, str(harness), "friction", flat],
            capture_output=True,
            text=True,
            cwd=str(_root()),
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as err:
        print(f"[error] friction filing failed: {err}", file=sys.stderr)
        return False
    if proc.returncode != 0:
        print(f"[error] friction filing failed (rc={proc.returncode})", file=sys.stderr)
        return False
    return True


def file_friction(conn=None, min_seen: int = 3, dry_run: bool = False) -> list[str]:
    """File one friction entry per unfiled signature seen >= min_seen runs."""
    with _connection(conn) as c:
        filed = {str(r[0]) for r in _fetch(c, "SELECT signature FROM friction_filed")}
        candidates = [
            r
            for r in _fetch(c, "SELECT signature, normalized, sample, seen_count FROM signatures")
            if isinstance(r[3], (int, float)) and r[3] >= min_seen and str(r[0]) not in filed
        ]
        candidates.sort(key=lambda r: (-int(r[3]), str(r[0])))
        result: list[str] = []
        for signature, _norm, sample, seen in candidates:
            signature = str(signature)
            summary = _friction_summary(signature, int(seen), sample, _top_nodeid(c, signature))
            if not file_friction_entry(summary, dry_run=dry_run):
                continue
            if not dry_run:
                try:
                    c.execute(
                        "INSERT INTO friction_filed (signature, filed_at, note) VALUES (?, ?, ?)",
                        [signature, datetime.now(UTC).isoformat(), summary[:280]],
                    )
                except Exception as err:  # filed; marking failed must not hide that
                    print(
                        f"[error] filed {signature} but could not record it: {err}",
                        file=sys.stderr,
                    )
            result.append(signature)
        return result


# --- route 21: PR comment -------------------------------------------------------


def pr_comment_body(conn=None) -> str:
    with _connection(conn) as c:
        lines = [START_MARKER, "## Test visibility — run diff", ""]
        runs = _runs(c)
        if not runs:
            lines += ["- none recorded", "", END_MARKER, ""]
            return "\n".join(lines)
        latest = runs[0]
        # Pair same-stage runs only: stages run different populations
        # (ci-backend-slow is the slow subset of ci-backend), so a
        # cross-stage delta mostly reflects stage composition, not change.
        same_stage = next(
            (r for r in runs[1:] if str(r[3] or "") == str(latest[3] or "") and r[0] != latest[0]),
            None,
        )
        previous = same_stage or (runs[1] if len(runs) > 1 else None)
        header = (
            f"Latest `{latest[0]}` ({latest[3]}: {latest[5]}) vs previous"
            f" `{previous[0] if previous else 'none'}`"
            + (f" ({previous[3]}: {previous[5]})" if previous else "")
        )
        if previous and same_stage is None:
            header += " — no prior same-stage run; compared across stages"
        lines.append(header)
        ctx = _DiffContext(conn=c, latest=latest, previous=previous, history=_history(c))
        for build in SECTION_BUILDERS:
            section = build(ctx)
            if section:
                lines += ["", section]
        lines += ["", END_MARKER, ""]
        return "\n".join(lines)


def _gh_json(args: list[str], *, input_text: str | None = None):
    proc = subprocess.run(
        args, capture_output=True, text=True, input=input_text, timeout=60, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[:500] or f"gh exited {proc.returncode}")
    text = proc.stdout.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        values, rest = [], text
        while rest:
            value, end = json.JSONDecoder().raw_decode(rest)
            values.append(value)
            rest = rest[end:].lstrip()
        merged: list = []
        for v in values:
            merged.extend(v if isinstance(v, list) else [v])
        return merged


def _resolve_pr(pr: int | None) -> int | None:
    if pr is not None:
        return int(pr)
    for ref in (os.environ.get("GITHUB_REF_NAME", ""), os.environ.get("GITHUB_REF", "")):
        m = re.search(r"refs/pull/(\d+)", ref or "") or re.fullmatch(r"(\d+)(?:/.*)?", ref or "")
        if m:
            return int(m.group(1))
    try:
        data = _gh_json(["gh", "pr", "view", "--json", "number"])
        return int(data["number"]) if isinstance(data, dict) else None
    except Exception:
        return None


def _resolve_repo() -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        return repo
    try:
        data = _gh_json(["gh", "repo", "view", "--json", "nameWithOwner"])
        return data.get("nameWithOwner") if isinstance(data, dict) else None
    except Exception:
        return None


def upsert_pr_comment(
    pr: int | None, body: str, *, dry_run: bool = False, repo: str | None = None
) -> int:
    """The single PR-comment writer seam. 0 = posted/printed, 2 = failed.

    PATCHes the existing marked comment if one exists, else POSTs a new
    one. Dry-run (and no gh/token) prints the body and writes nothing;
    every future write route inherits this by calling this writer.
    Fail-soft: never raises.
    """
    try:
        body = str(body)[:MAX_COMMENT_CHARS]
        has_token = bool(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
        if dry_run or not has_token or shutil.which("gh") is None:
            sys.stdout.write(body if body.endswith("\n") else body + "\n")
            return 0
        number = _resolve_pr(pr)
        repo = repo or _resolve_repo()
        if number is None or not repo:
            print("[error] pr-comment: could not resolve PR or repository", file=sys.stderr)
            return 2
        comments = _gh_json(["gh", "api", f"repos/{repo}/issues/{number}/comments", "--paginate"])
        existing = None
        for comment in comments or []:
            if isinstance(comment, dict) and START_MARKER in str(comment.get("body") or ""):
                existing = comment
        if existing is not None:
            _gh_json(
                [
                    "gh",
                    "api",
                    "-X",
                    "PATCH",
                    f"repos/{repo}/issues/comments/{existing.get('id')}",
                    "-F",
                    "body=@-",
                ],
                input_text=body,
            )
        else:
            _gh_json(
                ["gh", "api", f"repos/{repo}/issues/{number}/comments", "-F", "body=@-"],
                input_text=body,
            )
        return 0
    except Exception as err:
        print(f"[error] pr-comment failed: {err}", file=sys.stderr)
        return 2


def post_pr_comment(pr: int | None = None, dry_run: bool = True, conn=None) -> int:
    """Compose the diff body and hand it to the single writer seam."""
    return upsert_pr_comment(pr, pr_comment_body(conn), dry_run=dry_run)


# --- route 23: quarantine candidates --------------------------------------------


def digest(conn=None) -> str:
    """Owner-facing failure digest: signature clusters, fix-first order.

    The anti-dump: instead of raw CI output, group recent failures by
    signature (root cause), rank by failing results, and name the top
    nodeids + first-seen run per cluster. Read-only; prints via ROUTES.
    """
    with _connection(conn) as c:
        recent_rows = _fetch(c, "SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 20")
        recent_ids = [r[0] for r in recent_rows]
        clusters = _fetch(
            c,
            "SELECT signature, count(*) AS n, count(DISTINCT run_id) AS runs,"
            " min(run_id) AS first_run FROM test_results"
            " WHERE run_id = ANY($recent) AND signature IS NOT NULL"
            " AND lower(coalesce(outcome,'')) IN ('failed','fail','error')"
            " GROUP BY signature ORDER BY n DESC, first_run ASC, signature ASC LIMIT 50",
            {"recent": recent_ids},
        )
        totals = _fetch(
            c,
            "SELECT count(DISTINCT signature) FROM test_results"
            " WHERE run_id = ANY($recent) AND signature IS NOT NULL"
            " AND lower(coalesce(outcome,'')) IN ('failed','fail','error')",
            {"recent": recent_ids},
        )
        lines = ["# Failure digest", ""]
        if not clusters:
            lines.append("No failing signatures recorded in the lake.")
            lines.append("")
            return "\n".join(lines)
        for signature, count, run_count, first_run in clusters:
            top = _fetch(
                c,
                "SELECT nodeid, count(*) FROM test_results"
                " WHERE signature = ? AND lower(coalesce(outcome,''))"
                " IN ('failed','fail','error') GROUP BY nodeid ORDER BY 2 DESC LIMIT 3",
                (signature,),
            )
            names = ", ".join(f"`{n}` ({k})" for n, k in top) or "no nodeids"
            lines.append(
                f"- `{signature}` — {count} failing result(s) in {run_count} run(s),"
                f" first seen run `{first_run}`: {names}"
            )
        total_clusters = totals[0][0] if totals else len(clusters)
        if total_clusters > len(clusters):
            lines.append(f"_+{total_clusters - len(clusters)} more signature(s) not shown._")
        lines.append("")
        return "\n".join(lines)


def quarantine_candidates(conn=None) -> str:
    with _connection(conn) as c:
        lines = [
            "# Quarantine candidates",
            "",
            "candidates only — no test is skipped by this",
            "",
        ]
        history = _history(c)
        by_node: dict[str, list[tuple]] = {}
        for row in history:
            by_node.setdefault(str(row[1]), []).append(row)
        failed_runs: dict[str, set] = {
            n: {str(r[0]) for r in rows if _is_fail(r[3])} for n, rows in by_node.items()
        }
        candidates = []
        for nodeid, rows in by_node.items():
            flips, fails, passes = _flips([r[3] for r in rows])
            order_dependent = bool(passes and fails >= 2)
            if flips >= 2 or order_dependent:
                candidates.append((fails, flips, nodeid, rows[0][2]))
        candidates.sort(reverse=True)
        if not candidates:
            lines.append("- none recorded")
            lines.append("")
            return "\n".join(lines)
        for fails, flips, nodeid, file_ in candidates:
            my_runs = failed_runs[nodeid]
            co: dict[str, int] = {}
            for r in history:
                if str(r[0]) in my_runs and str(r[1]) != nodeid and _is_fail(r[3]):
                    co[str(r[1])] = co.get(str(r[1]), 0) + 1
            hints = ", ".join(
                f"`{n}` ({n_runs} runs)"
                for n, n_runs in sorted(co.items(), key=lambda kv: -kv[1])[:3]
            )
            lines.append(
                f"- `{nodeid}` ({file_}) — {fails} failures, {flips} flips"
                + (f"; often fails alongside: {hints}" if hints else "")
            )
        for name in ("flakes", "order-dependent"):
            report = _reports_run(name, c)
            if report:
                text = report if len(report) <= 2000 else report[:2000] + "\n… (truncated)"
                lines += ["", f"## {name} (reports)", "", text.rstrip()]
        lines.append("")
        return "\n".join(lines)


# --- route 24: run health --------------------------------------------------------


def run_health(conn=None) -> str:
    """Flagged runs only: unknown/untrustworthy verdicts, missing finishes,
    exit mismatches. Zero rows means every recorded run is trustworthy —
    the positive path is proven by absence here, not by a green row."""
    with _connection(conn) as c:
        report = _reports_run("run-health", c)
        if report:
            return report if report.endswith("\n") else report + "\n"
        runs = _runs(c)
        lines = ["# Run health", "", "## Last verdict per stage", ""]
        seen: set[str] = set()
        for r in runs:
            stage = str(r[3] or "")
            if stage in seen:
                continue
            seen.add(stage)
            lines.append(
                f"- {stage}: {r[5]} (run `{r[0]}`, passed={r[6]} failed={r[7]}"
                f" skipped={r[8]} xfail={r[9]})"
            )
        if not seen:
            lines.append("- none recorded")
        lines.append(f"\nTotal runs recorded: {len(runs)}")
        lines.append("")
        return "\n".join(lines)


# Route registry: every handler accepts the same keyword surface
# (conn/files/pr/min_seen/dry_run/post) so cli.py dispatches generically.
# Adding a route = one handler + one ROUTES entry below.


def _brief_route(conn=None, files=None, **_kw: Any) -> str:
    return brief(files=files, conn=conn)


def _pr_comment_route(conn=None, pr=None, dry_run=True, post=False, **_kw: Any) -> int:
    return post_pr_comment(pr=pr, dry_run=bool(dry_run) and not post, conn=conn)


def _friction_route(conn=None, min_seen: int = 3, dry_run: bool = False, **_kw: Any) -> list[str]:
    return file_friction(conn=conn, min_seen=min_seen, dry_run=dry_run)


def _quarantine_route(conn=None, **_kw: Any) -> str:
    return quarantine_candidates(conn=conn)


def _run_health_route(conn=None, **_kw: Any) -> str:
    return run_health(conn=conn)


def _digest_route(conn=None, **_kw: Any) -> str:
    return digest(conn=conn)


ROUTES: dict[str, RouteSpec] = {
    "brief": RouteSpec("Pre-task brief for the files you are about to touch", _brief_route, "read"),
    "pr-comment": RouteSpec("Upsert marked visibility PR comment", _pr_comment_route, "write"),
    "friction": RouteSpec("File friction for frequent signatures", _friction_route, "write"),
    "quarantine": RouteSpec("Rank flip-flopping tests", _quarantine_route, "read"),
    "run-health": RouteSpec(
        "Flagged runs needing attention (0 rows = all trustworthy)", _run_health_route, "read"
    ),
    "digest": RouteSpec("Failure clusters by signature, fix-first", _digest_route, "read"),
}
