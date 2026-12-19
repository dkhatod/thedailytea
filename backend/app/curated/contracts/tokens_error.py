"""The token sheet's one refusal type, in its own module so the sheet and its parts share it."""

from __future__ import annotations


class TokenError(ValueError):
    """A sheet or a fragment that cannot be read as one source of truth."""
