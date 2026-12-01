"""A block the flow cannot place, and why. Never a silent skip: a lost block is a lost word."""

from __future__ import annotations

from app.curated.errors import Refusal


class FlowError(Refusal):
    """The flow cannot compose this input: it says which, and refuses."""


class ExhibitPlateTooTall(FlowError):
    """A keyed exhibit cannot fit together on a fresh page."""

    code = "exhibit_plate_too_tall"


class PageUnsettable(FlowError):
    """A page carries one block taller than itself: words no rung and no fit can print."""

    code = "page_unsettable"
