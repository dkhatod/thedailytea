"""The configured edition page ceiling, shared by the API and the curated plan."""

from __future__ import annotations

from functools import lru_cache

# The bound itself is an operator parameter (`Settings.edition_pages_max`, default
# 100): EDITION_PAGES_MAX is the contract's stated default, and
# `edition_pages_max()` resolves the configured value for the running process.
# The import is lazy so this module stays importable without dragging
# configuration into every consumer at import time.
EDITION_PAGES_MAX = 100


@lru_cache(maxsize=1)
def edition_pages_max() -> int:
    """The configured edition page ceiling (default: EDITION_PAGES_MAX).

    Cached: settings are boot-time configuration, and the sheet asks on
    nearly every page turn. Tests that need another ceiling patch the
    consumer module's `edition_pages_max` reference, not the environment.
    """
    try:
        from app.config import load_settings

        return int(load_settings().edition_pages_max)
    except Exception:
        return EDITION_PAGES_MAX


__all__ = ["EDITION_PAGES_MAX", "edition_pages_max"]
