"""The labels: how a reason reads, and which control would change it (page kit §4).

`style.py` is the top-level style contract; this module is its reason text,
so the colophon can explain the paper in the words it prints.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel


class ReasonText(CuratedModel):
    """How a reason reads, and which control would change it (page kit §4)."""

    says: str = Field(min_length=1, description="The sentence, with `{param}` placeholders.")
    control: str = Field(min_length=1, description="The reader choice that would change it.")
