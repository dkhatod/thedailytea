"""Place a foot-anchored page-end band in the visible gap above the folio.

The band offers parts placed at the page's content top; the foot anchor asks where the reader
sees the air. Centring in the room below the band left half the hole at the foot, so a short
band on a tall page stranded the sheet's bottom quarter (blind-461-9 F-006/F-007). The band
centres between the deepest ink on the page and the folio that ends the sheet, still inside
the content foot and above the foot air. When no room is left between the ink and the foot
air, the band is refused rather than slid past the content foot.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style

from ..page_end_band import FOOT_AIR_PX, KICKER_AIR_PX


def foot_anchored(
    parts: Sequence[Primitive],
    primitives: Sequence[Primitive],
    frame: Frame,
    style: Style,
    top: int,
    foot: int,
) -> list[Primitive]:
    """Slide a band's parts to the optical centre of the visible foot gap."""
    deepest_page = max(
        (one.y_px + one.h_px for one in primitives if one.role not in ("folio", "masthead")),
        default=top,
    )
    band_top = min(part.y_px for part in parts)
    band_bottom = max(part.y_px + part.h_px for part in parts)
    band_height = band_bottom - band_top
    folio_top = frame.height_px - frame.folio_bottom_px - float(style.types["folio"].line_px or 0)
    lower = deepest_page + KICKER_AIR_PX
    ceiling = foot - FOOT_AIR_PX - band_height
    if lower > ceiling:
        return []
    upper = folio_top
    if upper - lower > band_height:
        wanted_top = lower + int((upper - lower - band_height) // 2)
    else:
        wanted_top = max(lower, upper - band_height)
    wanted_top = min(wanted_top, ceiling)
    slide = int(wanted_top - band_top)
    return [part.model_copy(update={"y_px": part.y_px + slide}) for part in parts]
