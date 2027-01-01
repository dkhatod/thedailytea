from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .common import write_json
from .home import run_root
from .lake_index import run_seen
from .lake_ingest import _parse_ts
from .lake_receipt_fields import receipt_run_id
from .receipt_sources import parse

LAG_WARN_SECONDS = 600


@dataclass(frozen=True)
class Freshness:
    lake_max_ts: str | None
    receipts_max_ts: str | None
    lag_seconds: int
    pending_receipts: int
    pending_runs: int
    unparsed_lines: int
    last_error: str | None

    @property
    def warnings(self) -> tuple[str, ...]:
        items: list[str] = []
        if self.pending_receipts:
            items.append(f"{self.pending_receipts} receipt(s) un-ingested")
        if self.pending_runs:
            items.append(f"{self.pending_runs} run(s) un-ingested")
        if self.lag_seconds >= LAG_WARN_SECONDS:
            items.append(f"lag {self.lag_seconds}s >= {LAG_WARN_SECONDS}s")
        if self.unparsed_lines:
            items.append(f"{self.unparsed_lines} unparsed receipts line(s) skipped")
        if self.last_error:
            items.append(f"last ingest error: {self.last_error}")
        return tuple(items)

    @property
    def lagging(self) -> bool:
        return bool(self.warnings)

    def warning(self) -> str:
        if not self.warnings:
            return ""
        detail = "; ".join(self.warnings)
        return (
            f"observer warning: lake ingest lag: {detail}; "
            "run observe ingest (or make visibility-ingest)"
        )

    def field_line(self) -> str:
        parts = [
            f"lag_s={self.lag_seconds}",
            f"pending_receipts={self.pending_receipts}",
            f"pending_runs={self.pending_runs}",
            f"unparsed_lines={self.unparsed_lines}",
        ]
        if self.last_error:
            parts.append(f"last_error={self.last_error}")
        return " ".join(parts)


def _fmt(value: datetime | None) -> str | None:
    if value is None:
        return None
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return aware.strftime("%Y-%m-%dT%H:%M:%SZ")


def _index_path(root: Path) -> Path:
    return root.parent / "visibility.duckdb.ingest-index.json"


def _read_index(root: Path) -> dict[str, Any]:
    try:
        value = json.loads(_index_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def record_attempt(ok: bool, error: str | None = None, root: Path | None = None) -> None:
    base = Path(root) if root is not None else run_root()
    path = _index_path(base)
    index = _read_index(base)
    index["_auto_ingest_ok"] = bool(ok)
    index["_auto_ingest_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if ok:
        index.pop("_auto_ingest_error", None)
    else:
        index["_auto_ingest_error"] = error or "unknown"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, index)
    except OSError:
        pass


def _run_start(run_dir: Path) -> datetime | None:
    for name in ("manifest.json", "summary.json"):
        try:
            value = json.loads((run_dir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(value, dict):
            continue
        for key in ("started_utc", "started_at"):
            parsed = _parse_ts(value.get(key))
            if parsed is not None:
                return parsed
    return None


def measure(
    conn: Any = None,
    root: Path | None = None,
    now: datetime | None = None,
) -> Freshness:
    from . import lake as lake_mod

    base = Path(root) if root is not None else run_root()
    own = conn is None
    if conn is None:
        conn = lake_mod.connect(read_only=True)
    try:
        try:
            rows = conn.execute("SELECT run_id, started_at FROM runs").fetchall()
        except Exception:
            rows = []
    finally:
        if own:
            conn.close()
    existing = {str(row[0]) for row in rows if row and row[0] is not None}
    lake_stamps = [_parse_ts(row[1]) for row in rows if len(row) > 1]
    lake_points = [stamp for stamp in lake_stamps if stamp is not None]
    lake_max = max(lake_points, default=None)

    parsed, unparsed = parse(base / "receipts.jsonl")
    receipt_ids = {receipt_run_id(row) for row in parsed}
    pending_receipts = len(receipt_ids - existing)
    receipt_points = [
        stamp for stamp in (_parse_ts(row.get("ts")) for row in parsed) if stamp is not None
    ]
    receipt_max = max(receipt_points, default=None)

    index = _read_index(base)
    pending_runs = 0
    run_points: list[datetime] = []
    if base.is_dir():
        for entry in base.iterdir():
            if not entry.is_dir() or entry.is_symlink():
                continue
            if not lake_mod._has_run_sources(entry):
                continue
            peeked = lake_mod._peek_run_id(entry)
            digest = lake_mod._fingerprint_run(entry)
            if run_seen(peeked, digest, existing, index):
                continue
            pending_runs += 1
            started = _run_start(entry)
            if started is not None:
                run_points.append(started)
    newest_candidates = [stamp for stamp in (receipt_max, *run_points) if stamp is not None]
    newest = max(newest_candidates, default=None)
    lag_seconds = 0
    if newest is not None and lake_max is not None:
        lag_seconds = max(0, int((newest - lake_max).total_seconds()))
    last_error = index.get("_auto_ingest_error")
    last_text = last_error if isinstance(last_error, str) and last_error else None
    return Freshness(
        lake_max_ts=_fmt(lake_max),
        receipts_max_ts=_fmt(receipt_max),
        lag_seconds=lag_seconds,
        pending_receipts=pending_receipts,
        pending_runs=pending_runs,
        unparsed_lines=unparsed,
        last_error=last_text,
    )
