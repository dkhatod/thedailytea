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
import subprocess
import sys
import time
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


def _parameters(value: Any) -> dict[str, Any]:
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
            lines.append(f"- `{n}` — +{int(d)}ms (latest {int(cur_t[n])}ms vs {int(prev_t[n])}ms)")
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
    names = ["python", "pillow", "platform", "corpus", "model_files", "parameters", "extra"]
    for i, name in enumerate(names):
        a = cur_env[i] if cur_env else None
        b = prev_env[i] if prev_env else None
        if name == "parameters":
            ka, kb = _parameters(a), _parameters(b)
            diff = sorted(k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k))
            if diff:
                detail = ", ".join(f"{k}: {kb.get(k)!r} → {ka.get(k)!r}" for k in diff)
                changed.append(f"- parameters changed ({detail})")
        elif a != b:
            changed.append(f"- {name}: {b!r} → {a!r}")
    lines += changed or ["- none recorded (no environment change)"]
    return "\n".join(lines)


_SEAM_SCAN_BUDGET_S = 2.0
_SEAM_SCAN_MAX_BYTES = 200_000
_SEAM_CANDIDATES_PER_SEAM = 3


def _sha_for_run(conn, run_id: Any) -> str | None:
    rows = _fetch(conn, "SELECT sha FROM git_snapshots WHERE run_id = ?", (run_id,))
    if not rows:
        return None
    sha = str(rows[0][0] or "").strip()
    return sha if sha and not sha.startswith("-") else None


def _changed_files(ctx: _DiffContext) -> list[str]:
    """Paths changed between the previous and latest run snapshots.

    Fail-soft by contract: no previous run, a missing/unresolvable snapshot
    sha, a git failure, or a timeout all mean "no receipt", never a broken
    PR comment. The diff is read-only and the argv is fixed (shas are data
    from the lake, rejected early if they look like options).
    """
    if not ctx.previous:
        return []
    try:
        latest_sha = _sha_for_run(ctx.conn, ctx.latest[0])
        previous_sha = _sha_for_run(ctx.conn, ctx.previous[0])
        if not latest_sha or not previous_sha:
            return []
        # Fixed git argv, no shell; shas were validated by _sha_for_run.
        proc = subprocess.run(
            ["git", "diff", "--name-only", previous_sha, latest_sha],
            cwd=_root(),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception:
        return []
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _touched_seams(paths: list[str]):
    """Typed seam classification for `paths` against this checkout's config.

    `seams` lives beside this package in harness/bin (not inside it), so its
    directory joins sys.path the way scripts/seam_impact.py arranges it.
    Passing root= loads that checkout's harness.toml for the call and
    restores the caller's env afterwards (seams.touched_seams owns that).
    """
    bin_dir = _root() / "harness" / "bin"
    if str(bin_dir) not in sys.path:
        sys.path.insert(0, str(bin_dir))
    import seams

    return seams.touched_seams(paths, root=_root())


def _dotted_module(rel: str) -> str | None:
    """Dotted module for a Python path (`__init__` -> its package)."""
    if not rel.endswith(".py"):
        return None
    stem = rel[len("backend/") :] if rel.startswith("backend/") else rel
    dotted = stem[: -len(".py")].replace("/", ".")
    if dotted.endswith(".__init__"):
        dotted = dotted[: -len(".__init__")]
    return dotted or None


def _candidate_tests(paths: list[str]) -> tuple[dict[str, list[str]], bool]:
    """Seam path -> backend test files naming its dotted module.

    A deliberately light version of scripts/seam_impact.py's matching: no
    AST, no frontend scan -- just a whole-text substring search for the
    dotted module in backend/tests/*.py, capped per seam. Oversized files
    are skipped unread (stat first), and the whole scan stops at a 2s
    budget, reporting degraded=True so the caller can say the candidate
    list is incomplete instead of silently short. Candidates are grep
    references, not test runs and not verdicts.
    """
    needles = {rel: dotted for rel in paths if (dotted := _dotted_module(rel))}
    if not needles:
        return {}, False
    found: dict[str, list[str]] = {rel: [] for rel in needles}
    root = _root()
    try:
        files = sorted((root / "backend" / "tests").glob("*.py"))
    except OSError:
        return {}, True
    deadline = time.monotonic() + _SEAM_SCAN_BUDGET_S
    degraded = False
    for test_path in files:
        if all(len(v) >= _SEAM_CANDIDATES_PER_SEAM for v in found.values()):
            break
        if time.monotonic() >= deadline:
            degraded = True
            break
        try:
            if test_path.stat().st_size > _SEAM_SCAN_MAX_BYTES:
                continue
            text = test_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel_test = test_path.relative_to(root).as_posix()
        for rel, dotted in needles.items():
            if len(found[rel]) < _SEAM_CANDIDATES_PER_SEAM and dotted in text:
                found[rel].append(rel_test)
    return {rel: hits for rel, hits in found.items() if hits}, degraded


def _section_seams(ctx: _DiffContext) -> str:
    """Seams touched between the two run snapshots, with candidate tests.

    Advisory receipt only: which changed files land on a seam (warn path or
    doc tier), what domain/tier/checks the seam config assigns them, and
    which backend tests grep-reference the module. Empty when nothing
    seam-shaped changed (or the receipt cannot be built) so the section
    disappears from the PR comment instead of crashing it.
    """
    try:
        changed = _changed_files(ctx)
        if not changed:
            return ""
        touches = [
            touch
            for touch in _touched_seams(changed)
            if getattr(touch, "seam_warn", False)
            or getattr(touch, "tiers", ())
            or getattr(touch, "tier", None)
        ]
        seams_with_path = [(str(getattr(touch, "path", "") or ""), touch) for touch in touches]
        seams_with_path = [(path, touch) for path, touch in seams_with_path if path]
        if not seams_with_path:
            return ""
        raw = _candidate_tests([path for path, _touch in seams_with_path])
        if isinstance(raw, tuple):
            candidates = raw[0] if raw else {}
            degraded = bool(raw[1]) if len(raw) > 1 else False
        else:  # a plain mapping is the whole answer (stub-friendly)
            candidates, degraded = raw or {}, False
        if not isinstance(candidates, dict):
            candidates, degraded = {}, True
        lines = ["### Touched seams", ""]
        for path, touch in seams_with_path:
            tiers = tuple(getattr(touch, "tiers", ()) or ())
            if not tiers and getattr(touch, "tier", None):
                tiers = (str(touch.tier),)
            tier_text = "/".join(str(t) for t in tiers) or "none"
            domain = getattr(touch, "domain", None) or "unmapped"
            checks = [str(c) for c in (getattr(touch, "checks", None) or [])]
            checks_text = "none"
            if checks:
                checks_text = _one_line(checks[0], 140)
                if len(checks) > 1:
                    checks_text += f" (+{len(checks) - 1} more)"
            lines.append(f"- `{path}` — {domain}, {tier_text}, checks: {checks_text}")
            hits = candidates.get(path) or []
            if hits:
                rendered = ", ".join(f"`{hit}`" for hit in hits)
                lines.append(f"  - candidate tests: {rendered}")
        if degraded:
            lines.append(
                "- candidate test scan incomplete (time budget) "
                "— grep references only, not test runs"
            )
        return "\n".join(lines)
    except Exception:
        return ""


# Phase-4 routes (budgets, selective-CI advice) append one builder here;
# pr_comment_body below never needs restructuring to gain a section.


SECTION_BUILDERS: list[Callable[[_DiffContext], str]] = [
    _section_counts,
    _section_signatures,
    _section_regressions,
    _section_env_delta,
    _section_seams,
]
