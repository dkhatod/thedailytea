"""The typed enlargement record: how a picture's stated pixels were made when a plate wrote them."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CuratedModel, Px


class PictureEnlargement(CuratedModel):
    """The enlargement that made this picture's stated pixels, when a plate was written.

    Additive and optional, so no `SCHEMA_VERSION` bump: a stored fact from before the record
    keeps its capacity fields and states no derivation identity. The digests and transform are
    what the serving route matches before it sends the enlarged plate instead of the original.
    """

    transform: Literal["enlarge-v3"] | None = None
    model: str | None = None
    from_px: tuple[Px, Px]
    px: tuple[Px, Px]
    sharpness: float | None = Field(default=None, ge=0.0, le=1.0)
    source_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    artifact_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


__all__ = ["PictureEnlargement"]
