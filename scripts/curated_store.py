"""Two read-only questions about the dev store that a script beside the engine asks.

`nightly_export.py` and `refetch_predating.py` both need to know where the store is (`.env`)
and when each stored version was written — the clock is what makes "this version predates the
field" a fact instead of a guess (`app/curated/facts/predates.py`). One module, two hosts, and
no second copy of the `.env` parse.

Neither function writes, and neither reads item text: an id and a timestamp, nothing else.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]


def database_url(env: Path | None = None) -> str:
    """The dev store's address, as `.env` states it."""
    text = (env or REPO / ".env").read_text(encoding="utf-8")
    match = re.search(r"^DATABASE_URL=(.+)$", text, re.M)
    if match is None:
        raise RuntimeError("DATABASE_URL is absent from .env")
    return match.group(1)


def clocks(
    version_ids: Iterable[str], *, url: str | None = None, connect: Any = None
) -> dict[str, datetime] | None:
    """When the store wrote each version; `None` when the store cannot be asked.

    A version that is not in the answer states no clock (it was pruned), and the caller reads
    it as predating, never as current. A store that is away is `None`, not an empty answer:
    "I could not ask" and "nothing predates" are different facts, and only one is true.
    """
    wanted = [one for one in dict.fromkeys(version_ids) if one]
    if not wanted:
        return {}
    try:
        open_connection = connect or _psycopg_connect()
        with open_connection(url or database_url(), connect_timeout=8) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(
                    "SELECT id::text, fetched_at FROM item_versions WHERE id = ANY(%s::uuid[])",
                    (wanted,),
                )
                rows: Mapping[str, datetime] = {str(row[0]): row[1] for row in cursor.fetchall()}
        return dict(rows)
    except Exception:  # a store that is away states no clock
        return None


def _psycopg_connect() -> Any:
    """psycopg's connect, imported where it is used so a test can inject its own."""
    import psycopg

    return psycopg.connect
