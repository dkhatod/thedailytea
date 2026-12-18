"""The store readers behind `eval_sources`: DuckDB, product spans, probe samples and web spans.

Read-only and tolerant: a missing dir, a foreign schema or a locked segment is empty, never a crash,
so an absent measurement is NOT MEASURED with a reason rather than a zero. This module knows where
the spans live; `eval_sources.py` knows what a row means.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PROBE_SAMPLES = (
    ROOT
    / "harness-local"
    / "agent-workflow"
    / "records"
    / "studies"
    / "data"
    / "open-edition-eval-1"
    / "samples.json"
)


def read_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every `spans` row in every `*.duckdb` segment under `perf_dir` (a missing dir is empty)."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    try:
        import duckdb
    except Exception:  # an absent reader is NOT MEASURED, never a crash
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.duckdb")):
        try:
            con = duckdb.connect(str(path), read_only=True)
        except Exception:  # noqa: S112 - a locked/foreign segment is skipped like the lake
            continue
        try:
            cur = con.execute(
                "select job_id, stage, duration_ms, outcome, source_id, ended_unix_ms from spans"
            )
            for job, stage, ms, outcome, source, ended in cur.fetchall():
                rows.append(
                    {
                        "job_id": str(job),
                        "segment": path.name,
                        "stage": str(stage),
                        "duration_ms": float(ms or 0.0),
                        "outcome": str(outcome or ""),
                        "source_id": str(source) if source is not None else None,
                        "ended_unix_ms": int(ended or 0),
                    }
                )
        except Exception:  # noqa: S110 - an old/foreign schema yields no spans
            pass
        finally:
            con.close()
    return rows


def read_product_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every `product_spans` row under `perf_dir`; missing table/dir is empty."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    try:
        import duckdb
    except Exception:
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.duckdb")):
        try:
            con = duckdb.connect(str(path), read_only=True)
        except Exception:  # noqa: S112 - a locked/foreign segment is skipped
            continue
        try:
            cur = con.execute("select method, route, status, duration_ms from product_spans")
            for method, route, status, ms in cur.fetchall():
                rows.append(
                    {
                        "method": str(method or ""),
                        "route": str(route or ""),
                        "status": int(status or 0),
                        "duration_ms": float(ms or 0.0),
                    }
                )
        except Exception:  # noqa: S110 - an old/foreign schema yields no spans
            pass
        finally:
            con.close()
    return rows


def read_browser_journeys(path: Path) -> list[dict[str, Any]]:
    """The probe JSON's raw samples; a missing or malformed probe file is empty."""
    doc = load_json(path)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("samples"), list):
        return []
    return [dict(sample) for sample in doc["samples"] if isinstance(sample, Mapping)]


def read_web_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every SvelteKit web span line under perf_dir; a missing dir is empty."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("web_spans*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                raw = json.loads(line)
            except ValueError:
                continue
            if not isinstance(raw, Mapping):
                continue
            rows.append(
                {
                    "route": str(raw.get("route", "")),
                    "duration_ms": float(raw.get("duration_ms") or 0.0),
                    "outcome": str(raw.get("outcome", "")),
                }
            )
    return rows


def load_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
