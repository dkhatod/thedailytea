"""The fixture builders the life tests share: a moment, a derived row, a rendered page.

One owner each, because all three call the real code -- :func:`event` goes through
`life_derive.row`, so a fixture cannot drift from the row contract it stands in for, and
:func:`page_for` renders the real page rather than a stand-in for one. A hand-copied row shape is
how a test stays green while the deriver changes the shape (the same reason `seedutil.py` exists
beside it for the lake's DDL).
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from life import page  # noqa: E402  # pyrefly: ignore[missing-import]
from life_derive import row  # noqa: E402  # pyrefly: ignore[missing-import]
from life_sources import append, read_events  # noqa: E402  # pyrefly: ignore[missing-import]


def moment(days: float = 0, hours: float = 0, *, ago_hours: float = 0) -> datetime:
    """A UTC moment `ago_hours` before now, with an optional offset on top."""
    return datetime.now(UTC) - timedelta(hours=ago_hours) + timedelta(days=days, hours=hours)


def event(kind: str, ts: datetime, **fields: object) -> dict:
    """A row the way the deriver makes one, so a fixture cannot drift from the real shape."""
    return row(kind, ts, **fields)


def page_for(rows: list[dict], *, covered: list[dict] | None = None, tmp_path: Path) -> list[str]:
    """Render the real page over hand-made rows, with the context a live pass would supply."""
    path = tmp_path / "events.jsonl"
    append(path, rows)
    context = {
        "claims": 1,
        "merges": len(covered or []),
        "runs": 0,
        "flips": 0,
        "first_reds": 0,
        "unattributed_merges": 0,
        "covered": covered or [],
        "wip": [],
        "classes": {"a": "code"},
    }
    return page(read_events(path), context, path)[0]
