"""The band's structured reasons: the form chosen or skipped, and the band not placed.

Split out of `flow/page_end_band.py` (which sat at its recorded budget); `band.py` imports
`form_reason` back so `page_end` and the band read one owner.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.edition_shape import EditionShape


def form_reason(
    story: str, page: int, share: float, form: str, cause: str, shape: EditionShape
) -> Reason:
    """Why a form was chosen or skipped: the measured facts, never prose (D182/D183)."""
    row = next((one for one in shape.band_forms if one.name == form), None)
    return Reason(
        kind="editor",
        code="page_end.band_form",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "form": form,
            "cause": cause,
            "family": ",".join(one.name for one in shape.band_forms),
            "band_max": shape.band_max,
            **(
                {"min_share": row.min_share, "max_share": row.max_share, "rows": row.rows}
                if row is not None
                else {}
            ),
        },
    )


def _unplaced(story: str, page: int, share: float, form: str, cause: str, height: int) -> Reason:
    """Why a band that won its page still did not print: the measure that refused it."""
    return Reason(
        kind="layout",
        code="page_end.band_unplaced",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "form": form,
            "cause": cause,
            "band_height_px": height,
        },
    )
