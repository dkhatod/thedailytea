from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass

from . import lake_freshness


@dataclass
class CatchUp:
    runs: list[str]
    receipts: int
    spans: int
    pruned: int
    stale: str
    errors: list[str]
    health: lake_freshness.Freshness | None = None


def catch_up(full: bool = True) -> CatchUp:
    from . import lake, lake_receipts

    errors: list[str] = []
    runs: list[str] = []
    try:
        runs = lake.ingest_all_pending()
    except Exception as exc:
        errors.append(f"runs: {type(exc).__name__}: {exc}")
    receipts = spans = pruned = 0
    stale = ""
    try:
        conn = lake.connect()
    except Exception as exc:
        errors.append(f"lake: {type(exc).__name__}: {exc}")
    else:
        try:
            try:
                receipts = lake_receipts.ingest_receipts(conn)
            except Exception as exc:
                errors.append(f"receipts: {type(exc).__name__}: {exc}")
            if full:
                try:
                    spans = lake.sync_spans(conn)
                except Exception as exc:
                    errors.append(f"spans: {type(exc).__name__}: {exc}")
                try:
                    pruned = lake.prune_lake(conn)
                except Exception as exc:
                    errors.append(f"prune: {type(exc).__name__}: {exc}")
                try:
                    from .run_completion import stale_ok_line

                    stale = stale_ok_line(conn)
                except Exception:
                    stale = ""
        finally:
            conn.close()
    error_text = "; ".join(errors) if errors else None
    with suppress(Exception):
        lake_freshness.record_attempt(not errors, error_text)
    health = None
    if full:
        try:
            health = lake_freshness.measure()
        except Exception:
            health = None
    return CatchUp(runs, receipts, spans, pruned, stale, errors, health)
