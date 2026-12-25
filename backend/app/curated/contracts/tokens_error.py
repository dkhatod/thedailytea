"""The token sheet's one refusal type, in its own module so the sheet and its parts share it."""

from __future__ import annotations


class TokenError(ValueError):
    """A sheet or a fragment that cannot be read as one source of truth."""

    def __init__(self, message: str, *, code: str = "token_invalid", fix: str = "") -> None:
        self.code = code
        self.fix = fix
        super().__init__(message)
