"""How small a picture may print: the floor, the ceiling, and the box between them.

A picture is content, so the question is not whether it prints but how small it may get. The
owner's report: *"we should be careful about image scaling when it's getting smaller — there
should be a max on scaling down."* The rule existed; the number was a thumbnail. Three numbers
decide it, and they live here so no call site invents its own (TASK-DK0339).

`PICTURE_FLOOR_MIN_PX` — 200px is about 53mm at 96dpi. Below roughly 50mm a halftone stops
resolving a face or a product label: the reader sees a coloured rectangle. The 140px (37mm) this
replaced was a small print's bar; on a page it is a thumbnail — the drawn plates were 142.5px on
the phone and 193.7px on A4, both inside the old floor and both too small to read a face in.

`PICTURE_FLOOR_COLUMN_SHARE` — a reduced picture must not become a strip. The plan draws a
picture across the measure (`content_w * h / w`), so the share is of the measure: 0.32 of 657.6px
on A4 is 210.4px, and a full-measure picture at that height is 3.1:1. The numbers are measured,
not preferred. 0.5 (328.8px on A4) loses a picture outright: `long-read` A4 prints nine and would
print eight, the ninth never finding a page with room. 0.35 (230.2px) keeps all nine but re-lays
the measured `long-read` fixture until a section mark ends a page. 0.32 refuses exactly the
plates that were too small — the A4 picture that drew 193.7px and the phone's 142.5px one now
print whole on the next page — and leaves every other box where it was. On the phone the 200px
minimum binds (179.4px of measure); on A4 the share does.

`PICTURE_MAX_SHARE_OF_PAGE` — one picture is one gesture, not the page. At 55% of the content box
the paragraph that starts a page always has room, and a picture never becomes the page's only
decision.

The floor bounds **reduction**, never size. A picture's largest legal height is `content_w * h /
w`: aspect preserved, never cropped, never wider than the measure. One already shorter than the
floor cannot be raised by any legal operation, so it prints whole at its own height and the plan
says so (`picture.short-at-full-width`). One whose room is below the floor is **deferred with its
numbers** — the room it was offered and the floor it could not reach — never printed small and
called a picture.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.composition.intent.geometry import PageBox

__all__ = [
    "PICTURE_FLOOR_COLUMN_SHARE",
    "PICTURE_FLOOR_MIN_PX",
    "PICTURE_MAX_SHARE_OF_PAGE",
    "PictureBox",
    "box_for",
    "floor_px",
    "max_px",
]

PICTURE_FLOOR_MIN_PX: Final[float] = 200.0
PICTURE_FLOOR_COLUMN_SHARE: Final[float] = 0.32
PICTURE_MAX_SHARE_OF_PAGE: Final[float] = 0.55


@dataclass(frozen=True)
class PictureBox:
    """The height one picture prints at, or the reason it cannot print on this page.

    `height_px` is None only when the picture defers. `code` is the reason, structured:
    the renderer applies `height_px` and the gate compares the drawn box with it.
    """

    height_px: float | None
    code: str

    @property
    def defers(self) -> bool:
        return self.height_px is None


def floor_px(box: PageBox) -> float:
    """The smallest height a picture may be reduced to and still be a picture.

    Two rules and the paper picks: a height a reader can see (200px, about 53mm) and a share of
    the measure the picture is drawn across. The minimum protects a narrow page, where a share
    would permit a thumbnail; the share protects a wide one, where the minimum would permit a
    band. On A4 the share binds, on the phone the minimum does.
    """
    return max(PICTURE_FLOOR_MIN_PX, box.content_w * PICTURE_FLOOR_COLUMN_SHARE)


def max_px(box: PageBox) -> float:
    """The most of the page one picture may take."""
    return box.content_h * PICTURE_MAX_SHARE_OF_PAGE


def box_for(box: PageBox, natural_px: float, room_px: float) -> PictureBox:
    """How tall this picture prints in `room_px` of space: the one home for the rule.

    The order is deliberate. A picture prints whole at the largest height the measure allows
    (`ceiling`), shrinks to the room when the room is still at or above the floor, and defers
    when it is not. It never prints shorter than the floor, and it is never cropped to make a
    smaller box look complete.
    """
    ceiling = min(natural_px, max_px(box))
    floor = min(floor_px(box), ceiling)
    # Naturally shorter than the floor at the full column width? No legal operation raises it,
    # so it prints whole; the caller records the numbers. Otherwise it fits.
    code = "picture.short-at-full-width" if ceiling < floor_px(box) else "picture.fits"
    if room_px >= ceiling:
        return PictureBox(ceiling, code)
    if room_px >= floor:
        return PictureBox(room_px, "picture.shrunk-to-room")
    return PictureBox(None, "picture.deferred")
