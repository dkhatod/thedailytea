"""The perf gate's row rules: known metric keys, the raise door, and pinned byte rows.

Split from `scripts/check_perf.py` so the gate's own flow stays about the four outcomes
(green, red, NOT MEASURED, NOT COMPARABLE); these functions answer only *what a row may be*.
Byte pins live in the baseline/snapshot `bytes` map with the same tolerance and only-falls door.
"""

from __future__ import annotations

from datetime import date
from typing import Any


def known_metrics(pin: dict[str, Any] | None, measured: dict[str, Any] | None) -> set[str]:
    keys: set[str] = {"pool_sha"}
    for doc in (pin, measured):
        if not doc:
            continue
        keys |= set(doc.get("journeys") or {})
        keys |= set(doc.get("bytes") or {})
        keys |= set(doc.get("family_share_pct") or {})
        keys |= set(doc.get("p95") or {})
        keys |= set(doc.get("rss_mb") or {})
    return keys


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def map_problems(doc: dict[str, Any], section: str, keys: list[str], label: str) -> list[str]:
    """Missing or null p95/RSS fields are NOT MEASURED, never zero or green."""
    table = doc.get(section)
    if not isinstance(table, dict):
        return [f"{label} has no {section} section"]
    problems: list[str] = []
    for key in keys:
        if not _number(table.get(key)):
            problems.append(f"{label} {section}.{key} is NOT MEASURED")
    return problems


def map_compare(
    pin: dict[str, Any],
    measured: dict[str, Any],
    section: str,
    keys: list[str],
    tolerance: float,
    *,
    unit: str,
    target: float | None = None,
) -> list[str]:
    """Gate p95/RSS maps against pin x tolerance and an optional absolute target."""
    reds: list[str] = []
    pin_map = pin.get(section) or {}
    cur_map = measured.get(section) or {}
    for key in sorted(set(keys) | set(pin_map)):
        pinned = pin_map.get(key)
        current = cur_map.get(key)
        if not isinstance(pinned, (int, float)) or not isinstance(current, (int, float)):
            continue
        if target is not None and float(current) > float(target) + 1e-9:
            reds.append(
                f"{section}.{key}: {float(current):.1f} {unit} > target {float(target):.1f} {unit}"
            )
        limit = float(pinned) * tolerance
        if float(current) > limit + 1e-9:
            reds.append(
                f"{section}.{key}: {float(current):.1f} {unit} > pin {float(pinned):.1f} {unit}"
                f" x tolerance {tolerance:.2f} = {limit:.1f} {unit}"
            )
    return reds


def map_merge(
    pin: dict[str, Any], measured: dict[str, Any], section: str, raises: dict[str, Any]
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Only-falls merge for the p95/RSS maps with the same raise-reason door."""
    new_map: dict[str, Any] = dict(pin.get(section) or {})
    changed: list[str] = []
    refused: list[str] = []
    for key, value in (measured.get(section) or {}).items():
        if value is None:
            continue
        old = new_map.get(key)
        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:
            if key not in raises:
                refused.append(
                    f"{section}.{key}: pin {old} -> measured {value} (raise has no reason row)"
                )
            else:
                changed.append(
                    f"{section}.{key}: {old} -> {value}"
                    f" (raised, reason: {raises[key]['reason'][:60]})"
                )
        elif old != value:
            changed.append(f"{section}.{key}: {old} -> {value}")
        new_map[key] = value
    return new_map, changed, refused


def raise_problems(raises: dict[str, Any], known: set[str], today: date) -> list[str]:
    """Malformed, stale-key or expired rows in the raise door — every one is a red."""
    problems: list[str] = []
    for metric, row in sorted(raises.items()):
        if metric not in known:
            problems.append(f"raise reason names unknown metric {metric!r}")
            continue
        if not isinstance(row, dict):
            problems.append(f"raise reason for {metric} is not a reason row")
            continue
        for field in ("reason", "owner", "expiry"):
            if not str(row.get(field, "")).strip():
                problems.append(f"raise reason for {metric} has no {field}")
        raw_expiry = str(row.get("expiry", "")).strip()
        if not raw_expiry:
            continue
        try:
            expiry = date.fromisoformat(raw_expiry)
        except ValueError:
            problems.append(f"raise reason for {metric} has unreadable expiry {raw_expiry!r}")
            continue
        if today > expiry:
            problems.append(
                f"raise reason for {metric} expired on {raw_expiry} (owner {row.get('owner')})"
            )
    return problems


def byte_problems(pin: dict[str, Any], measured: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    bytes_pins = pin.get("bytes") or {}
    snapshot_bytes = measured.get("bytes")
    if bytes_pins and not isinstance(snapshot_bytes, dict):
        problems.append("snapshot has no bytes section for the pinned byte rows")
    elif isinstance(snapshot_bytes, dict):
        for key, pin_value in sorted(bytes_pins.items()):
            if isinstance(pin_value, (int, float)) and not isinstance(
                snapshot_bytes.get(key), (int, float)
            ):
                problems.append(f"bytes {key} is NOT MEASURED in this snapshot")
    return problems


def byte_compare(pin: dict[str, Any], measured: dict[str, Any], tolerance: float) -> list[str]:
    reds: list[str] = []
    pin_bytes = pin.get("bytes") or {}
    cur_bytes = measured.get("bytes") or {}
    for key in sorted(pin_bytes):
        pinned = pin_bytes[key]
        current = cur_bytes.get(key)
        if not isinstance(pinned, (int, float)) or not isinstance(current, (int, float)):
            continue
        limit = float(pinned) * tolerance
        if float(current) > limit + 1e-9:
            reds.append(
                f"{key}: {float(current):,.0f} B > pin {float(pinned):,.0f} B"
                f" x tolerance {tolerance:.2f} = {limit:,.0f} B"
            )
    return reds


def byte_merge(
    pin: dict[str, Any], measured: dict[str, Any], raises: dict[str, Any]
) -> tuple[dict[str, Any], list[str], list[str]]:
    new_bytes: dict[str, Any] = dict(pin.get("bytes") or {})
    changed: list[str] = []
    refused: list[str] = []
    for key, value in (measured.get("bytes") or {}).items():
        if value is None:
            continue
        old = new_bytes.get(key)
        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:
            if key not in raises:
                refused.append(
                    f"bytes {key}: pin {old} -> measured {value} (raise has no reason row)"
                )
            else:
                changed.append(
                    f"bytes {key}: {old} -> {value} (raised, reason: {raises[key]['reason'][:60]})"
                )
        elif old != value:
            changed.append(f"bytes {key}: {old} -> {value}")
        new_bytes[key] = value
    return new_bytes, changed, refused
