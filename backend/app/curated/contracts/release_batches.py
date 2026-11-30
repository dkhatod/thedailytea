"""The style's release-batch thresholds.

A batch is a band of aired episodes of one franchise. The editor may call a batch a
binge drop only when the style says how many episodes and how tight the window is.
The numbers live in `styles/magazine/rules.json`; this module only states their shape.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel


class ReleaseRules(CuratedModel):
    """The two style-owned thresholds for a dropped-together release."""

    min_count: int = Field(
        ge=2,
        description="How many aired episodes one band must hold before a binge drop is possible.",
    )
    max_hours: int = Field(
        ge=0,
        description="The longest aired window, in hours, that still counts as dropped together.",
    )
