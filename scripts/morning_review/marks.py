"""Append-only marks and the printable-morning counter.

Every submission gets a new file. History is never edited, and no item text is
logged or stored — only the morning, engine sha, spread marks and one word.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

MORNING = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA = re.compile(r"^[0-9a-f]{40}$|^unknown$")


@dataclass(frozen=True)
class Marks:
    morning: str
    engine_sha: str
    spreads: tuple[dict[str, Any], ...]
    marked_at: str


def validate(payload: dict[str, Any], spread_count: int) -> Marks:
    """Refuse anything outside one morning; a spread may arrive one click at a time."""
    morning = str(payload.get("morning", ""))
    sha = str(payload.get("engine_sha", ""))
    marked_at = str(
        payload.get("marked_at") or datetime.now(UTC).isoformat(timespec="microseconds")
    )
    if not MORNING.match(morning) or not SHA.match(sha):
        raise ValueError("morning or engine sha is invalid")
    datetime.fromisoformat(marked_at.replace("Z", "+00:00"))
    rows = payload.get("spreads")
    if not isinstance(rows, list) or not rows or len(rows) > spread_count:
        raise ValueError(f"expected one to {spread_count} spread marks")
    spreads: list[dict[str, Any]] = []
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("a spread mark is not an object")
        index = int(row.get("index", -1))
        mark = row.get("mark")
        word = row.get("word")
        if index < 1 or index > spread_count or index in seen or mark not in {"print", "not"}:
            raise ValueError("a spread mark is invalid")
        if word is not None and (not isinstance(word, str) or len(word) > 80):
            raise ValueError("a spread word is too long")
        seen.add(index)
        entry: dict[str, Any] = {"index": index, "pages": row.get("pages", []), "mark": mark}
        if isinstance(word, str) and word.strip():
            entry["word"] = word.strip()
        spreads.append(entry)
    return Marks(morning, sha, tuple(spreads), marked_at)


def append(root: Path, marks: Marks) -> Path:
    directory = root / "marks"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(marks.marked_at.replace("Z", "+00:00"))
    stamp = stamp.astimezone(UTC).strftime("%Y-%m-%dT%H-%M-%S-%fZ")
    target = directory / f"{marks.morning}.{stamp}.json"
    suffix = 1
    while target.exists():
        target = directory / f"{marks.morning}.{stamp}-{suffix}.json"
        suffix += 1
    document = {
        "morning": marks.morning,
        "engine_sha": marks.engine_sha,
        "spreads": list(marks.spreads),
        "marked_at": marks.marked_at,
    }
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n")
    temporary.replace(target)
    return target


def latest(root: Path, morning: str) -> Marks | None:
    directory = root / "marks"
    if not directory.is_dir():
        return None
    files = sorted(directory.glob(f"{morning}.*.json"))
    if not files:
        return None
    document = json.loads(files[-1].read_text())
    return Marks(
        morning,
        str(document["engine_sha"]),
        tuple(document["spreads"]),
        str(document["marked_at"]),
    )


def counter(
    root: Path, mornings: list[date], spread_counts: dict[str, int] | None = None
) -> tuple[int, tuple[str, ...]]:
    """Trailing printable mornings and one status word per morning in the strip."""
    statuses: list[str] = []
    for day in mornings:
        name = day.isoformat()
        marks = latest(root, name)
        expected = (spread_counts or {}).get(name)
        if marks is None:
            statuses.append("unmarked")
        elif expected is not None and len(marks.spreads) != expected:
            statuses.append("not printable")
        elif all(str(row.get("mark")) == "print" for row in marks.spreads):
            statuses.append("printable")
        else:
            statuses.append("not printable")
    run = 0
    for status in reversed(statuses):
        if status != "printable":
            break
        run += 1
    return run, tuple(statuses)
