"""A block the flow cannot place, and why. Never a silent skip: a lost block is a lost word."""

from __future__ import annotations

from collections.abc import Iterable

from app.curated.contracts.page_plan import Page
from app.curated.errors import Refusal


class FlowError(Refusal):
    """The flow cannot compose this input: it says which, and refuses."""


class ExhibitPlateTooTall(FlowError):
    """A keyed exhibit cannot fit together on a fresh page."""

    code = "exhibit_plate_too_tall"


class PageUnsettable(FlowError):
    """A page carries one block taller than itself: words no rung and no fit can print."""

    code = "page_unsettable"


def unsettable_block(pages: Iterable[Page], foot_px: int) -> tuple[Page, str, float] | None:
    """The first text block taller than the page it stands on, with that page and role.

    The one case no rung and no fit can print: a smaller step still needs more than a page's
    height for these words. Everything else that stands below the foot is a layout for the
    fit law and is reported, not refused (`critic/art/off_page.py`).
    """
    for page in pages:
        for part in page.primitives:
            if part.type == "text" and part.h_px > foot_px:
                return page, str(part.role), part.h_px
    return None


__all__ = ["ExhibitPlateTooTall", "FlowError", "PageUnsettable", "unsettable_block"]
