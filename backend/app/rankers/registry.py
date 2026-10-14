"""Ranker registry (re-export).

The registry lives in `app.rankers` next to the ranker classes; this module
exists so `from app.rankers.registry import RANKERS` reads naturally.
"""

from __future__ import annotations

from app.rankers import RANKERS, get_ranker

__all__ = ["RANKERS", "get_ranker"]
