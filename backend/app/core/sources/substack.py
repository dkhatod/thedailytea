"""Substack link normalization lives in `substack_links`.

These names stay importable here: services, feed normalization and the rules
tests all use this address.
"""

from app.core.sources.substack_links import (
    HOST_RE,
    NOT_A_PUBLICATION,
    PROFILE_PREFIX,
    SubstackSource,
    alias_from,
    normalize_substack,
)

__all__ = [
    "HOST_RE",
    "NOT_A_PUBLICATION",
    "PROFILE_PREFIX",
    "SubstackSource",
    "alias_from",
    "normalize_substack",
]
